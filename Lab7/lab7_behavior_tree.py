"""
LAB 7 - Implementing Behavior Trees with Python for Autonomous Agents
Scenario: CAMPUS DELIVERY ROBOT. The robot picks up a parcel at the campus office, drives to
staff room 204, delivers it and returns to its charging dock. It recharges first when the
battery is low, and it waits or takes another route when an obstacle blocks the path.

Student: Aditya Ram | Reg. no. 24215202 | 6BDA | BDA403-6N Agentic AI
Library: py_trees (pip install py_trees). No API key, no internet needed.

Where each lab task is in this file
    Task 1  the behaviour classes + create_tree()   (Selector root, Sequence for the delivery)
    Task 2  RobotBehaviour + BLACKBOARD KEYS         (every value lives on the py_trees blackboard)
    Task 3  create_tree(): Inverter, Retry, Timeout  (each one explained where it is used)
    Task 4  run_scenario(): tree.tick() loop + unicode_tree(show_status=True); save_tree_images()
    Task 5  SCENARIOS a, b, c (+ extra d, e, f), results table, logs in outputs/

How to run
    python lab7_behavior_tree.py                 the three lab scenarios a, b, c (0.5 s per tick)
    python lab7_behavior_tree.py all             a, b, c and the extra scenarios d, e, f
    python lab7_behavior_tree.py c               only one scenario
    python lab7_behavior_tree.py all --fast      0.1 s per tick
    python lab7_behavior_tree.py --image         only save the tree diagrams (needs Graphviz + pydot)
"""

import argparse
import getpass
import json
import socket
import sys
import time
from datetime import datetime
from pathlib import Path

import py_trees
from py_trees.common import Access, Status

HERE = Path(__file__).resolve().parent
OUTPUTS = HERE / "outputs"
SCREENSHOTS = HERE / "screenshots"

# ---------------------------------------------------------------------------
# The campus (a simple 1-D map: distance in steps from the charging dock)
#   dock = 0, office = 1, then the route to staff room 204 (A is the shortest)
# ---------------------------------------------------------------------------
LOW_BATTERY = 20          # below this the robot must recharge (lab: "below 20%")
MOVE_COST = 5             # battery % used per step while carrying the parcel
TRAVEL_COST = 1           # battery % used per tick when driving empty to the office or dock
CHARGE_PER_TICK = 30      # battery % gained per tick at the dock
WAIT_TICKS = 3            # how long the robot waits for an obstacle before re-routing
ROUTES = {"A": 4, "B": 6, "C": 8}   # route name -> number of steps from the office to room 204
DESTINATION = "Staff room 204"

# ---------------------------------------------------------------------------
# TASK 2 - The blackboard: shared memory of the tree. No global variables are used.
# ---------------------------------------------------------------------------
BLACKBOARD_KEYS = {
    "battery": "battery level in %",
    "parcel": "parcel status: waiting | carried | delivered | undeliverable",
    "obstacle": "True when something blocks the robot's current route (written by the sensor)",
    "position": "where the robot is, e.g. 'Dock', 'Office', 'Route A (2/4)', 'Staff room 204'",
    "distance": "steps from the dock (used to move the robot)",
    "route": "the route the robot is using (A, B or C)",
    "tried_routes": "routes already tried for this delivery",
    "blocked_routes": "routes where an obstacle is (the 'world', changed by the scenario)",
    "charging": "True while the robot is charging (so it charges to 100%, not just to 20%)",
}


def describe_position(distance: int, route: str) -> str:
    """Turn the distance into a readable place name."""
    if distance <= 0:
        return "Dock"
    if distance == 1:
        return "Office"
    length = ROUTES[route]
    if distance >= 1 + length:
        return DESTINATION
    return f"Route {route} ({distance - 1}/{length})"


class RobotBehaviour(py_trees.behaviour.Behaviour):
    """Base class for all robot behaviours: connects to the blackboard and registers the keys
    the behaviour READS or WRITES, so py_trees can check and record every access."""

    reads: tuple[str, ...] = ()
    writes: tuple[str, ...] = ()

    def __init__(self, name: str):
        super().__init__(name)
        self.bb = self.attach_blackboard_client(name=name)
        for key in self.reads:
            self.bb.register_key(key=key, access=Access.READ)
        for key in self.writes:
            self.bb.register_key(key=key, access=Access.WRITE)

    def move_to(self, distance: int) -> None:
        """Update both position keys together."""
        self.bb.distance = max(distance, 0)
        self.bb.position = describe_position(self.bb.distance, self.bb.route)


# ---------------------------------------------------------------------------
# TASK 1 - Conditions: they only check, return SUCCESS or FAILURE, never RUNNING
# ---------------------------------------------------------------------------
class BatteryOK(RobotBehaviour):
    """SUCCESS if the battery is fine. While charging, the battery is not 'OK' until it is full,
    otherwise the robot would leave the dock at 21% and come back a minute later."""
    reads = ("battery", "charging")

    def update(self) -> Status:
        ok = self.bb.battery >= LOW_BATTERY and not self.bb.charging
        self.feedback_message = f"battery {self.bb.battery}%" + (" (charging)" if self.bb.charging else "")
        return Status.SUCCESS if ok else Status.FAILURE


class ParcelAvailable(RobotBehaviour):
    """SUCCESS if there is a parcel to deliver (waiting at the office or already carried)."""
    reads = ("parcel",)

    def update(self) -> Status:
        self.feedback_message = f"parcel {self.bb.parcel}"
        return Status.SUCCESS if self.bb.parcel in ("waiting", "carried") else Status.FAILURE


class PathClear(RobotBehaviour):
    """SUCCESS if no obstacle blocks the current route."""
    reads = ("obstacle", "route")

    def update(self) -> Status:
        self.feedback_message = f"route {self.bb.route} " + ("BLOCKED" if self.bb.obstacle else "clear")
        return Status.FAILURE if self.bb.obstacle else Status.SUCCESS


# ---------------------------------------------------------------------------
# TASK 1 - Actions: they change the world, and return RUNNING while not finished
# ---------------------------------------------------------------------------
class GoToDock(RobotBehaviour):
    """Drive to the dock (2 steps per tick), then charge until the battery is 100%."""
    reads = ("route",)
    writes = ("battery", "charging", "distance", "position")

    def update(self) -> Status:
        if self.bb.distance > 0:                       # 1. still driving to the dock
            self.bb.battery = max(self.bb.battery - TRAVEL_COST, 0)
            self.move_to(self.bb.distance - 2)
            self.feedback_message = f"driving to the dock, now at {self.bb.position}"
            return Status.RUNNING
        self.bb.charging = True                        # 2. at the dock: charge
        self.bb.battery = min(self.bb.battery + CHARGE_PER_TICK, 100)
        if self.bb.battery < 100:
            self.feedback_message = f"charging {self.bb.battery}%"
            return Status.RUNNING
        self.bb.charging = False                       # 3. full
        self.feedback_message = "battery full (100%)"
        return Status.SUCCESS


class PickParcel(RobotBehaviour):
    """Go to the office (if not there) and pick up the parcel."""
    reads = ("route",)
    writes = ("parcel", "battery", "distance", "position")

    def update(self) -> Status:
        if self.bb.parcel == "carried":
            self.feedback_message = "parcel already on board"
            return Status.SUCCESS
        if self.bb.distance != 1:                      # drive one step towards the office
            self.bb.battery = max(self.bb.battery - TRAVEL_COST, 0)
            self.move_to(self.bb.distance + (1 if self.bb.distance < 1 else -1))
            self.feedback_message = f"driving to the office, now at {self.bb.position}"
            return Status.RUNNING
        self.bb.parcel = "carried"
        self.feedback_message = "picked up the parcel at the office"
        return Status.SUCCESS


class MoveToDestination(RobotBehaviour):
    """One step per tick along the current route: RUNNING for several ticks, 5% battery per step.
    FAILURE if an obstacle appears on the route (the Retry decorator above handles that)."""
    reads = ("obstacle", "route")
    writes = ("battery", "distance", "position")

    def update(self) -> Status:
        if self.bb.obstacle:
            self.feedback_message = f"obstacle on route {self.bb.route}, stopped at {self.bb.position}"
            return Status.FAILURE
        if self.bb.battery <= 0:
            self.feedback_message = "battery empty"
            return Status.FAILURE
        self.bb.battery = max(self.bb.battery - MOVE_COST, 0)
        self.move_to(self.bb.distance + 1)
        if self.bb.position == DESTINATION:
            self.feedback_message = f"arrived at {DESTINATION}"
            return Status.SUCCESS
        self.feedback_message = f"moving, now at {self.bb.position}"
        return Status.RUNNING


class DeliverParcel(RobotBehaviour):
    """Hand the parcel over at the destination."""
    reads = ("position",)
    writes = ("parcel",)

    def update(self) -> Status:
        if self.bb.position != DESTINATION:
            self.feedback_message = "not at the destination"
            return Status.FAILURE
        self.bb.parcel = "delivered"
        self.feedback_message = f"parcel delivered to {DESTINATION}"
        return Status.SUCCESS


class ReturnToDock(RobotBehaviour):
    """Turn around (first tick), then drive back to the dock (2 steps per tick, 1% battery per tick)."""
    reads = ("route",)
    writes = ("battery", "distance", "position")

    def initialise(self) -> None:
        """Called by py_trees each time this behaviour starts again."""
        self.turned_around = False

    def update(self) -> Status:
        if self.bb.distance <= 0:
            self.feedback_message = "at the dock"
            return Status.SUCCESS
        if not self.turned_around:
            self.turned_around = True
            self.feedback_message = f"job done at {self.bb.position}, turning back to the dock"
            return Status.RUNNING
        self.bb.battery = max(self.bb.battery - TRAVEL_COST, 0)
        self.move_to(self.bb.distance - 2)
        self.feedback_message = f"returning, now at {self.bb.position}"
        return Status.SUCCESS if self.bb.distance == 0 else Status.RUNNING


class WaitForObstacleToClear(RobotBehaviour):
    """Stand still while the route is blocked (RUNNING); SUCCESS as soon as it is clear.
    It has no time limit of its own: the Timeout decorator around it decides how long to wait."""
    reads = ("obstacle", "route")

    def update(self) -> Status:
        if self.bb.obstacle:
            self.feedback_message = f"waiting for route {self.bb.route} to clear"
            return Status.RUNNING
        self.feedback_message = "obstacle gone"
        return Status.SUCCESS


class TakeAnotherRoute(RobotBehaviour):
    """Go back to the office junction and switch to the next route not tried yet.
    If every route was tried, mark the parcel undeliverable and fail."""
    reads = ("blocked_routes",)
    writes = ("route", "tried_routes", "parcel", "distance", "position", "obstacle")

    def update(self) -> Status:
        untried = [r for r in ROUTES if r not in self.bb.tried_routes]
        if not untried:
            self.bb.parcel = "undeliverable"
            self.feedback_message = "all routes blocked: parcel undeliverable"
            return Status.FAILURE
        self.bb.route = untried[0]
        self.bb.tried_routes = self.bb.tried_routes + [untried[0]]
        self.move_to(1)  # back at the office junction, start of the new route
        # the robot looks down the new route, so the obstacle flag is right in this same tick
        self.bb.obstacle = self.bb.route in self.bb.blocked_routes
        self.feedback_message = f"switched to route {self.bb.route} ({ROUTES[self.bb.route]} steps)"
        return Status.SUCCESS


# ---------------------------------------------------------------------------
# TASK 1 + 3 - The tree
# ---------------------------------------------------------------------------
def create_tree(tick_period: float) -> py_trees.behaviour.Behaviour:
    """
    Campus Delivery Robot                       Selector (fallback): first child that does not fail wins
    ├── Recharge if battery low                 Sequence
    │   ├── Battery low?                        Inverter(BatteryOK)
    │   └── GoToDock
    ├── Deliver parcel                          Sequence (memory: continues where it was)
    │   ├── ParcelAvailable
    │   ├── PickParcel
    │   ├── Try up to 3 routes                  Retry(num_failures=3)
    │   │   └── Drive to room 204               Sequence
    │   │       ├── Clear path or re-route      Selector
    │   │       │   ├── PathClear
    │   │       │   ├── Wait max 3 ticks        Timeout
    │   │       │   │   └── WaitForObstacleToClear
    │   │       │   └── TakeAnotherRoute
    │   │       └── MoveToDestination
    │   ├── DeliverParcel
    │   └── ReturnToDock
    └── Idle at dock                            ReturnToDock (nothing to do: go home and wait)
    """
    # DECORATOR 1 - Inverter: the recharge branch needs "battery LOW?". Instead of writing a
    # second condition class, the Inverter turns BatteryOK's FAILURE into SUCCESS.
    battery_low = py_trees.decorators.Inverter(name="Battery low?", child=BatteryOK("BatteryOK"))
    recharge = py_trees.composites.Sequence(
        name="Recharge if battery low", memory=False, children=[battery_low, GoToDock("GoToDock")])

    # DECORATOR 2 - Timeout: waiting for an obstacle (e.g. people in the corridor) is worth a
    # few ticks, but not forever. After WAIT_TICKS the wait FAILS and the selector moves on to
    # TakeAnotherRoute. Timeout works in seconds, so it is computed from the tick period
    # (minus half a tick, so the decision always falls on the same tick).
    wait = py_trees.decorators.Timeout(
        name=f"Wait max {WAIT_TICKS} ticks", child=WaitForObstacleToClear("WaitForObstacleToClear"),
        duration=(WAIT_TICKS - 0.5) * tick_period)
    clear_or_reroute = py_trees.composites.Selector(
        name="Clear path or re-route", memory=False,
        children=[PathClear("PathClear"), wait, TakeAnotherRoute("TakeAnotherRoute")])
    drive = py_trees.composites.Sequence(
        name="Drive to room 204", memory=True,
        children=[clear_or_reroute, MoveToDestination("MoveToDestination")])

    # DECORATOR 3 - Retry: when MoveToDestination fails because an obstacle appears on the
    # way, the drive is tried again (wait, or take another route) instead of giving up the
    # whole delivery. After 3 failed attempts the delivery fails.
    retry = py_trees.decorators.Retry(name="Try up to 3 routes", child=drive, num_failures=3)

    # memory=True: after PickParcel succeeds the sequence does not pick again on the next tick,
    # and after DeliverParcel it goes on to ReturnToDock (the parcel is no longer 'available').
    deliver = py_trees.composites.Sequence(
        name="Deliver parcel", memory=True,
        children=[ParcelAvailable("ParcelAvailable"), PickParcel("PickParcel"), retry,
                  DeliverParcel("DeliverParcel"), ReturnToDock("ReturnToDock")])

    # The ROOT is a Selector with memory=False: every tick it starts again from the first child,
    # so "Recharge" (highest priority) can interrupt the delivery as soon as the battery is low.
    return py_trees.composites.Selector(
        name="Campus Delivery Robot", memory=False,
        children=[recharge, deliver, ReturnToDock("Idle at dock")])


# ---------------------------------------------------------------------------
# TASK 5 - Scenarios: the start state and what changes in the world, tick by tick
# ---------------------------------------------------------------------------
SCENARIOS = {
    "a": {"title": "Normal delivery", "battery": 100, "blocked": [], "events": {},
          "expect": "picks up, drives route A, delivers, returns to the dock"},
    "b": {"title": "Low battery at the start", "battery": 15, "blocked": [], "events": {},
          "expect": "recharges to 100% first, then delivers"},
    "c": {"title": "Obstacle on the path", "battery": 100, "blocked": [], "events": {4: ("block", "A")},
          "expect": "stops, waits 3 ticks, takes route B, delivers"},
    "d": {"title": "Extra: obstacle clears while waiting", "battery": 100, "blocked": [],
          "events": {4: ("block", "A"), 6: ("unblock", "A")},
          "expect": "stops, waits, continues on route A when the path is clear"},
    "e": {"title": "Extra: battery runs low during the delivery", "battery": 35, "blocked": [], "events": {},
          "expect": "recharge interrupts the delivery, then it resumes with the parcel"},
    "f": {"title": "Extra: every route blocked", "battery": 100, "blocked": ["A", "B", "C"], "events": {},
          "expect": "tries all routes, gives up after 3 attempts, returns to the dock"},
}
LAB_SCENARIOS = ["a", "b", "c"]


def make_sensor(scenario: dict):
    """The robot's 'sensors': before every tick the world changes (scenario events) and the
    obstacle flag on the blackboard is updated for the robot's current route."""
    sensor = py_trees.blackboard.Client(name="Sensors")
    for key in ("blocked_routes", "obstacle", "route"):
        sensor.register_key(key=key, access=Access.WRITE)
    state = {"tick": 0}

    def pre_tick(tree: py_trees.trees.BehaviourTree) -> None:
        state["tick"] += 1
        event = scenario["events"].get(state["tick"])
        if event:
            kind, route = event
            blocked = set(sensor.blocked_routes)
            blocked = blocked | {route} if kind == "block" else blocked - {route}
            sensor.blocked_routes = sorted(blocked)
        sensor.obstacle = sensor.route in sensor.blocked_routes

    return pre_tick


def reset_blackboard(scenario: dict) -> py_trees.blackboard.Client:
    """Fresh blackboard with the scenario's start values."""
    py_trees.blackboard.Blackboard.clear()
    setup = py_trees.blackboard.Client(name="Scenario setup")
    for key in BLACKBOARD_KEYS:
        setup.register_key(key=key, access=Access.WRITE)
    setup.battery = scenario["battery"]
    setup.parcel = "waiting"
    setup.route = "A"
    setup.tried_routes = ["A"]
    setup.blocked_routes = list(scenario["blocked"])
    setup.obstacle = "A" in scenario["blocked"]
    setup.distance = 0
    setup.position = "Dock"
    setup.charging = False
    return setup


def status_line(tick: int, root, bb, tip) -> str:
    return (f"tick {tick:>2} | root {root.status.value:<7} | battery {bb.battery:>3}% | "
            f"{bb.position:<16} | parcel {bb.parcel:<13} | route {bb.route} | "
            f"obstacle {'YES' if bb.obstacle else 'no ':<3} | doing: {tip.name if tip else '-'}")


def run_scenario(key: str, period: float = 0.5, max_ticks: int = 30, show_tree: bool = True,
                 write=print) -> dict:
    """TASK 4: build the tree, tick it in a loop and print it after every tick."""
    scenario = SCENARIOS[key]
    bb = reset_blackboard(scenario)
    # record every read/write on the blackboard, to show which behaviour changed which value
    py_trees.blackboard.Blackboard.enable_activity_stream(maximum_size=10000)
    root = create_tree(period)
    tree = py_trees.trees.BehaviourTree(root)
    tree.add_pre_tick_handler(make_sensor(scenario))
    tree.setup(timeout=5)

    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    write("=" * 100)
    write(f" Scenario {key}) {scenario['title']}  |  start battery {scenario['battery']}%  |  "
          f"blocked routes {scenario['blocked'] or 'none'}  |  events {scenario['events'] or 'none'}")
    write(f" Expected: {scenario['expect']}")
    write(f" Run by {getpass.getuser()} on {socket.gethostname()} | {stamp} | {period} s per tick")
    write("=" * 100)

    ticks, done_at = [], None
    for tick in range(1, max_ticks + 1):
        tree.tick()
        tip = tree.tip()
        record = {"tick": tick, "root": root.status.value, "battery": bb.battery, "position": bb.position,
                  "parcel": bb.parcel, "route": bb.route, "obstacle": bb.obstacle, "doing": tip.name if tip else None,
                  "message": tip.feedback_message if tip else ""}
        ticks.append(record)
        write(status_line(tick, root, bb, tip) + (f"  ({tip.feedback_message})" if tip and tip.feedback_message else ""))
        if show_tree:
            write(py_trees.display.unicode_tree(root, show_status=True))
        finished = bb.parcel in ("delivered", "undeliverable") and bb.distance == 0
        if finished and done_at is None:
            done_at = tick
        if done_at is not None and tick >= done_at + 1:  # one more tick to show the idle state
            break
        time.sleep(period)

    tree.shutdown()
    writers: dict[str, set] = {}
    for activity in py_trees.blackboard.Blackboard.activity_stream.data:
        if activity.activity_type == "WRITE" and activity.client_name != "Scenario setup":
            writers.setdefault(activity.key.lstrip("/"), set()).add(activity.client_name)
    py_trees.blackboard.Blackboard.disable_activity_stream()
    result = {"scenario": key, "title": scenario["title"], "expected": scenario["expect"],
              "start_battery": scenario["battery"], "finished_at_tick": done_at, "ticks_run": len(ticks),
              "final_parcel": bb.parcel, "final_position": bb.position, "final_battery": bb.battery,
              "routes_tried": bb.tried_routes, "recharged": any(t["doing"] == "GoToDock" for t in ticks),
              "waited_ticks": sum(t["doing"] == "WaitForObstacleToClear" for t in ticks),
              "blackboard_writers": {k: sorted(v) for k, v in sorted(writers.items())}, "ticks": ticks}
    write("-" * 100)
    write(f" RESULT {key}): parcel {bb.parcel}, robot at {bb.position}, battery {bb.battery}%, "
          f"job finished at tick {done_at}, routes tried {bb.tried_routes}")
    write(py_trees.display.unicode_blackboard())
    write(" Blackboard keys written during this run (from the py_trees activity stream):")
    for key, names in result["blackboard_writers"].items():
        write(f"   {key:<15} <- {', '.join(names)}")
    return result


def save_tree_images() -> list[str]:
    """TASK 4: tree diagrams with Graphviz (render_dot_tree). Falls back to a text tree."""
    SCREENSHOTS.mkdir(exist_ok=True)
    reset_blackboard(SCENARIOS["a"])
    root = create_tree(0.5)
    text = py_trees.display.unicode_tree(root)
    (OUTPUTS / "tree_ascii.txt").write_text(text, encoding="utf-8")
    saved = ["outputs/tree_ascii.txt"]
    try:
        py_trees.display.render_dot_tree(root, name="tree_diagram", target_directory=str(SCREENSHOTS))
        py_trees.display.render_dot_tree(root, name="tree_with_blackboard", target_directory=str(SCREENSHOTS),
                                         with_blackboard_variables=True)
        saved += ["screenshots/tree_diagram.png", "screenshots/tree_with_blackboard.png"]
    except Exception as error:  # Graphviz is optional in the lab
        print(f"Tree image not drawn ({type(error).__name__}: {error}). Install Graphviz + pydot "
              f"for images; the text tree is in outputs/tree_ascii.txt")
    for pattern in ("tree_*.dot", "tree_*.svg"):  # keep only the PNG images in screenshots/
        for extra in SCREENSHOTS.glob(pattern):
            extra.replace(OUTPUTS / extra.name)
    return saved


def results_table(results: list[dict]) -> str:
    rows = ["| Scenario | Ticks to finish | Final parcel | Robot at | Battery | Recharged | Waited (ticks) | Routes tried |",
            "|---|---|---|---|---|---|---|---|"]
    for r in results:
        rows.append(f"| {r['scenario']}) {r['title']} | {r['finished_at_tick']} | {r['final_parcel']} | "
                    f"{r['final_position']} | {r['final_battery']}% | {'yes' if r['recharged'] else 'no'} | "
                    f"{r['waited_ticks']} | {', '.join(r['routes_tried'])} |")
    return "\n".join(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Lab 7 - behavior tree for a campus delivery robot")
    parser.add_argument("scenarios", nargs="*", default=LAB_SCENARIOS,
                        help="a b c d e f or 'all' (default: a b c)")
    parser.add_argument("--fast", action="store_true", help="0.1 s per tick instead of 0.5 s")
    parser.add_argument("--ticks", type=int, default=30, help="maximum ticks per scenario")
    parser.add_argument("--no-tree", action="store_true", help="print only one status line per tick")
    parser.add_argument("--image", action="store_true", help="only save the tree diagrams")
    args = parser.parse_args()

    OUTPUTS.mkdir(exist_ok=True)
    if args.image:
        print("\n".join(save_tree_images()))
        return 0
    keys = list(SCENARIOS) if args.scenarios == ["all"] else [s.lower() for s in args.scenarios]
    unknown = [k for k in keys if k not in SCENARIOS]
    if unknown:
        print(f"Unknown scenario {unknown}. Choose from {', '.join(SCENARIOS)} or 'all'.")
        return 2

    period = 0.1 if args.fast else 0.5
    results = []
    for key in keys:
        lines: list[str] = []

        def write(text: str = "") -> None:
            print(text, flush=True)
            lines.append(text)

        results.append(run_scenario(key, period, args.ticks, not args.no_tree, write))
        name = SCENARIOS[key]["title"].lower().replace("extra: ", "").replace(" ", "_")
        (OUTPUTS / f"scenario_{key}_{name}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    table = results_table(results)
    print("\n" + table)
    (OUTPUTS / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    (OUTPUTS / "results_table.md").write_text(table + "\n", encoding="utf-8")
    print("\nLogs: outputs/scenario_*.txt | table: outputs/results_table.md")
    save_tree_images()
    return 0


if __name__ == "__main__":
    sys.exit(main())
