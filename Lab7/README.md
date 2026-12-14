# Lab 7: Behavior Trees with Python for Autonomous Agents: Campus Delivery Robot

| | |
|---|---|
| **Student** | **Aditya Ram** · Reg. no. **24215202** · 6BDA |
| **Course** | BDA403-6N Agentic AI · CHRIST (Deemed to be University), Delhi NCR |
| **Scenario** | A robot picks up a parcel at the campus office, drives to staff room 204, delivers it and returns to its charging dock. It recharges first when the battery is below 20%, and waits or takes another route when an obstacle blocks the path. |
| **Library** | [py_trees](https://github.com/splintered-reality/py_trees) 2.6 (Python 3.10+, no API key, no internet) |
| **Code** | [`lab7_behavior_tree.py`](lab7_behavior_tree.py) |

## 1. Objective

Design and implement a behavior tree (BT) in Python that controls an autonomous agent, using sequences,
selectors (fallbacks), decorators and a shared blackboard, and test how the agent reacts when conditions change.

## 2. Tree design (Tasks 1 and 3)

![Tree diagram](screenshots/tree_diagram.png)

*py_trees colours: cyan octagon = Selector (fallback), orange box = Sequence (Ⓜ = with memory),
white ellipse = decorator, grey ellipse = condition or action.*

```
[o] Campus Delivery Robot                 Selector, memory=False: re-checks priorities every tick
    [-] Recharge if battery low           Sequence
        -^- Battery low?                  Inverter(BatteryOK)
            --> BatteryOK                 condition
        --> GoToDock                      action: drive to the dock, charge to 100%
    {-} Deliver parcel                    Sequence, memory=True
        --> ParcelAvailable               condition
        --> PickParcel                    action
        -^- Try up to 3 routes            Retry(num_failures=3)
            {-} Drive to room 204         Sequence, memory=True
                [o] Clear path or re-route    Selector
                    --> PathClear             condition
                    -^- Wait max 3 ticks      Timeout
                        --> WaitForObstacleToClear
                    --> TakeAnotherRoute
                --> MoveToDestination     action: RUNNING for several ticks, -5% battery per tick
        --> DeliverParcel                 action
        --> ReturnToDock                  action
    --> Idle at dock                      ReturnToDock: nothing to do, go home and wait
```

**Why this shape.** The root is a **Selector** (fallback): it tries its children in order and the first one that
does not fail wins. Because it has no memory it starts from the first child on **every tick**, so the
**recharge branch has priority** and can interrupt a delivery at any moment. The delivery steps are a
**Sequence**: every step must succeed, in order. Its memory makes it continue where it was (it does not pick the
parcel again on the next tick).

| Behaviour | Type | Returns |
|---|---|---|
| BatteryOK | condition | SUCCESS if battery ≥ 20% and not charging, else FAILURE |
| ParcelAvailable | condition | SUCCESS if the parcel is waiting or carried |
| PathClear | condition | FAILURE if the obstacle flag is set |
| GoToDock | action | RUNNING while driving and charging, SUCCESS at 100% |
| PickParcel | action | RUNNING while driving to the office, SUCCESS when the parcel is on board |
| MoveToDestination | action | RUNNING one step per tick, FAILURE if an obstacle appears, SUCCESS at room 204 |
| DeliverParcel | action | SUCCESS at room 204, else FAILURE |
| ReturnToDock | action | RUNNING while driving back, SUCCESS at the dock |
| WaitForObstacleToClear (extra) | action | RUNNING while blocked, SUCCESS when clear |
| TakeAnotherRoute (extra) | action | SUCCESS with the next route, FAILURE when every route was tried |

**Decorators (Task 3), three used:**

| Decorator | Around | Why |
|---|---|---|
| `Inverter` | BatteryOK | The recharge branch needs "battery **low**?". The Inverter reuses BatteryOK instead of a second condition. |
| `Retry(num_failures=3)` | the drive (path check + MoveToDestination) | When an obstacle stops the robot, the drive is tried again (wait or re-route) instead of giving up the delivery. After 3 failures it fails. |
| `Timeout` | WaitForObstacleToClear | Waiting for people in a corridor is worth a few ticks, not forever. After 3 ticks the wait fails and the Selector moves on to TakeAnotherRoute. |

**Battery hysteresis.** BatteryOK also fails *while charging*. Without that, the robot would leave the dock at
21% and come back a minute later.

## 3. The blackboard (Task 2)

All values live on the py_trees blackboard. Every behaviour registers the keys it reads or writes
(`RobotBehaviour` in the code), so there are no global variables and py_trees records every access.

| Key | Meaning | Written by |
|---|---|---|
| `battery` | battery % | MoveToDestination, PickParcel, GoToDock, ReturnToDock |
| `parcel` | waiting / carried / delivered / undeliverable | PickParcel, DeliverParcel, TakeAnotherRoute |
| `obstacle` | something blocks the current route | Sensors (pre-tick handler), TakeAnotherRoute |
| `position` (+ `distance`) | Dock, Office, Route A (2/4), Staff room 204 | every action that moves the robot |
| `route`, `tried_routes` | the route in use / already tried | TakeAnotherRoute |
| `blocked_routes` | where the obstacles are (the "world") | Sensors |
| `charging` | charging until 100% | GoToDock |

Before every tick a **pre-tick handler** plays the robot's sensors: it applies the scenario's events (for example
"tick 4: block route A") and updates the obstacle flag. After each run the program prints the blackboard and,
from the py_trees **activity stream**, which behaviour wrote which key. The diagram with blackboard variables:

![Tree with blackboard](screenshots/tree_with_blackboard.png)

## 4. Tick loop and visualisation (Task 4)

`run_scenario()` builds a `py_trees.trees.BehaviourTree`, then runs `tree.tick()` in a loop, **0.5 s apart**
(at most 30 ticks; it stops one tick after the job is done). After every tick it prints a status line and
`py_trees.display.unicode_tree(root, show_status=True)`.
Symbols: `[✓]` SUCCESS, `[✕]` FAILURE, `[*]` RUNNING, `[-]` not ticked. The text after `--` is the node's last
feedback message (for nodes not ticked again it is from the last time they ran).

![Tree after tick 6](screenshots/05_tree_after_tick_6_scenario_c.png)

Diagrams: `render_dot_tree` → [`screenshots/tree_diagram.png`](screenshots/tree_diagram.png), text version in
[`outputs/tree_ascii.txt`](outputs/tree_ascii.txt).

## 5. Scenario results (Task 5)

Full output of every tick (tree included): [`outputs/`](outputs/) · numbers: [`outputs/results_table.md`](outputs/results_table.md)

| Scenario | Ticks to finish | Final parcel | Robot at | Battery | Recharged | Waited (ticks) | Routes tried |
|---|---|---|---|---|---|---|---|
| **a) Normal delivery** | 8 | delivered | Dock | 76% | no | 0 | A |
| **b) Low battery at the start** (15%) | 11 | delivered | Dock | 76% | yes | 0 | A |
| **c) Obstacle on the path** (route A blocked at tick 4) | 17 | delivered | Dock | 55% | no | 3 | A, B |
| d) extra: obstacle clears while waiting | 10 | delivered | Dock | 76% | no | 1 | A |
| e) extra: battery runs low during the delivery (start 35%) | 17 | delivered | Dock | 72% | yes | 0 | A |
| f) extra: every route blocked | 14 | undeliverable | Dock | 98% | no | 9 | A, B, C |

| a) Normal delivery | b) Low battery at the start | c) Obstacle on the path |
|---|---|---|
| ![a](screenshots/01_scenario_a_normal_delivery.png) | ![b](screenshots/02_scenario_b_low_battery.png) | ![c](screenshots/03_scenario_c_obstacle.png) |

The extra scenarios show the tree reacting to changes **during** a run: in **d** the obstacle disappears after
2 ticks and the robot simply continues on route A (PathClear succeeds again); in **e** the battery drops to 19%
on the way, the recharge branch interrupts the delivery, and the robot resumes with the parcel still on board;
in **f** Retry gives up after 3 failed routes, the parcel is marked undeliverable and the robot goes home.

### Comparison (188 words)

**How the tree reacted.** a) Normal delivery: Recharge failed at once (battery fine), so the delivery sequence ran
PickParcel, MoveToDestination (RUNNING for 3 ticks, arriving on the 4th, 5% battery per step), DeliverParcel and ReturnToDock; the job
finished at tick 8 with 76% battery. b) Low battery at the start (15%): the inverted BatteryOK made the
highest-priority Recharge branch win, so the robot charged to 100% in 3 ticks before touching the parcel and
finished at tick 11. c) Obstacle on the path: at tick 4 MoveToDestination failed, Retry started a second attempt,
PathClear failed and the robot waited inside the Timeout for 3 ticks; the obstacle stayed, so TakeAnotherRoute
chose route B and the parcel was delivered (tick 17).

**Why a BT is easier to extend than an FSM.** In an FSM, "battery low" needs a transition from every state
(picking, moving, waiting, delivering, returning) to Charging and back again. In the tree it is one branch at
the root, checked again on every tick. Waiting, re-routing and the all-routes-blocked case were added as small
subtrees without changing the other nodes, and conditions and decorators are reused.

## 6. How to run it

**Windows:** double-click [`run_lab7.bat`](run_lab7.bat). The first time it creates `.venv` and installs py_trees
(about 1 minute). Menu: 1 = scenarios a, b, c with the tree after every tick · 2 = all six · 3 = one scenario ·
4 = compact (one line per tick) · 5 = tree images · 6 = tests.

**Manual (any OS):**
```bash
cd Lab7
python -m venv .venv
.venv\Scripts\activate              # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python lab7_behavior_tree.py        # scenarios a, b, c, 0.5 s per tick, tree printed after every tick
python lab7_behavior_tree.py all    # + the extra scenarios d, e, f
python lab7_behavior_tree.py c --no-tree    # one scenario, one line per tick
python -m pytest -v                 # 17 tests
```
Tree images need Graphviz (https://graphviz.org/download/) and pydot; without them the program saves the text
tree and carries on. The images are already in `screenshots/`.

## 7. Testing

17 tests ([`tests/test_lab7.py`](tests/test_lab7.py), [`outputs/test_results.txt`](outputs/test_results.txt),
[screenshot](screenshots/06_tests_17_passed.png)) build the real tree and tick it: the structure (Selector root
without memory, the 5-step Sequence, the three decorators), that conditions never return RUNNING and only read
the blackboard, which behaviours write which keys (activity stream), that MoveToDestination runs for several
ticks and uses battery each tick, that the tree is printed after every tick, the tree image, and the result of
all six scenarios.

## 8. Beyond the minimum

- Three decorators (two required), each with a clear reason; a Timeout computed from the tick period.
- Battery hysteresis (charge to 100%, not just to 20%).
- A sensor pre-tick handler and scenario events that change the world **during** a run.
- Three extra scenarios (obstacle clears, battery low on the way, every route blocked).
- Blackboard activity stream: which behaviour wrote which key.
- Two Graphviz diagrams (tree, and tree with blackboard variables), a results table, 17 tests, a one-click launcher.

## 9. Rubric

| Task | Marks | Where |
|---|---|---|
| 1. Behaviours and tree structure (sequence + selector) | 2 | behaviour classes, `create_tree()`, section 2 |
| 2. Blackboard | 2 | `BLACKBOARD_KEYS`, `RobotBehaviour`, section 3 |
| 3. Two decorators | 2 | Inverter, Retry, Timeout in `create_tree()` |
| 4. Tick loop and visualisation | 2 | `run_scenario()`, `save_tree_images()`, section 4 |
| 5. Three scenarios + BT vs FSM | 2 | section 5, `outputs/scenario_*.txt` |

## 10. Files

```
Lab7/
├── lab7_behavior_tree.py   # behaviours, blackboard, tree, tick loop, scenarios, diagrams
├── outputs/                # scenario_a ... scenario_f logs (every tick + tree), results_table.md,
│                           # results.json, tree_ascii.txt, .dot/.svg diagrams, test_results.txt
├── screenshots/            # 3 scenario runs, trees after a tick, tests, tree diagrams
├── tests/                  # 17 tests
├── requirements.txt  pytest.ini  .gitignore
└── run_lab7.bat / run_lab7.sh
```

---
*AI tools were used for help, as the lab allows. I can explain every line of the code.*
