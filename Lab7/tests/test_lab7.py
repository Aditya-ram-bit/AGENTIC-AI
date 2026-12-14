"""
Tests for Lab 7 (python -m pytest -v). They build the real tree and tick it.
1. Tree structure (Task 1 + 3)   2. Blackboard use (Task 2)
3. Tick loop and display (Task 4)   4. Scenario outcomes (Task 5)
"""
import shutil

import py_trees
import pytest
from py_trees.common import Status

import lab7_behavior_tree as L

PERIOD = 0.05  # fast ticks for the tests (the Timeout is computed from the period)


def run(key):
    lines = []
    result = L.run_scenario(key, PERIOD, 40, True, lines.append)
    return result, "\n".join(lines)


# ---------------------------------------------------------------- 1. structure
def test_root_is_a_selector_without_memory_with_recharge_first():
    root = L.create_tree(0.5)
    assert isinstance(root, py_trees.composites.Selector) and root.memory is False
    assert [c.name for c in root.children] == ["Recharge if battery low", "Deliver parcel", "Idle at dock"]


def test_delivery_is_a_sequence_with_the_five_steps():
    deliver = L.create_tree(0.5).children[1]
    assert isinstance(deliver, py_trees.composites.Sequence)
    assert [c.name for c in deliver.children] == ["ParcelAvailable", "PickParcel", "Try up to 3 routes",
                                                  "DeliverParcel", "ReturnToDock"]


def test_all_required_behaviour_classes_exist_and_extend_behaviour():
    for name in ("BatteryOK", "ParcelAvailable", "PathClear", "GoToDock", "PickParcel",
                 "MoveToDestination", "DeliverParcel", "ReturnToDock"):
        assert issubclass(getattr(L, name), py_trees.behaviour.Behaviour)


def test_three_decorators():
    nodes = {n.name: n for n in L.create_tree(0.5).iterate()}
    assert isinstance(nodes["Battery low?"], py_trees.decorators.Inverter)
    assert isinstance(nodes["Battery low?"].decorated, L.BatteryOK)
    assert isinstance(nodes["Try up to 3 routes"], py_trees.decorators.Retry)
    assert nodes["Try up to 3 routes"].num_failures == 3
    assert isinstance(nodes["Wait max 3 ticks"], py_trees.decorators.Timeout)
    assert nodes["Wait max 3 ticks"].duration == pytest.approx(1.25)  # 2.5 ticks of 0.5 s


# ---------------------------------------------------------------- 2. blackboard
def test_behaviours_declare_their_blackboard_keys():
    L.reset_blackboard(L.SCENARIOS["a"])
    for node in L.create_tree(0.5).iterate():
        if isinstance(node, L.RobotBehaviour):
            keys = set(node.reads) | set(node.writes)
            assert keys and keys <= set(L.BLACKBOARD_KEYS), node.name


def test_conditions_read_only_and_never_run():
    L.reset_blackboard(L.SCENARIOS["a"])
    for cls in (L.BatteryOK, L.ParcelAvailable, L.PathClear):
        assert cls.writes == ()
        node = cls(cls.__name__)
        node.tick_once()
        assert node.status in (Status.SUCCESS, Status.FAILURE)


def test_the_four_lab_values_are_on_the_blackboard_and_written_by_behaviours():
    result, text = run("c")
    writers = result["blackboard_writers"]
    assert "MoveToDestination" in writers["battery"] and "MoveToDestination" in writers["position"]
    assert {"PickParcel", "DeliverParcel"} <= set(writers["parcel"])
    assert "Sensors" in writers["obstacle"] and "TakeAnotherRoute" in writers["route"]
    assert "Blackboard keys written during this run" in text


# ---------------------------------------------------------------- 3. tick loop + display
def test_move_runs_for_several_ticks_and_uses_battery_each_tick():
    result, _ = run("a")
    moving = [t for t in result["ticks"] if t["doing"] == "MoveToDestination"]
    assert len(moving) >= 3 and all(t["root"] == "RUNNING" for t in moving)
    batteries = [t["battery"] for t in moving]
    assert batteries == sorted(batteries, reverse=True) and len(set(batteries)) == len(batteries)


def test_tree_is_printed_after_every_tick():
    result, text = run("a")
    assert text.count("[o] Campus Delivery Robot") == result["ticks_run"]
    assert "[✓]" in text and "[*]" in text  # statuses are shown


def test_tree_images(tmp_path, monkeypatch):
    if shutil.which("dot") is None:
        pytest.skip("Graphviz not installed")
    monkeypatch.setattr(L, "OUTPUTS", tmp_path / "outputs")
    monkeypatch.setattr(L, "SCREENSHOTS", tmp_path / "shots")
    (tmp_path / "outputs").mkdir()
    L.save_tree_images()
    assert (tmp_path / "shots" / "tree_diagram.png").exists()
    assert (tmp_path / "outputs" / "tree_ascii.txt").read_text(encoding="utf-8").startswith("[o] Campus Delivery Robot")


# ---------------------------------------------------------------- 4. scenarios (Task 5)
def test_a_normal_delivery():
    r, _ = run("a")
    assert r["final_parcel"] == "delivered" and r["final_position"] == "Dock"
    assert r["routes_tried"] == ["A"] and not r["recharged"] and r["waited_ticks"] == 0


def test_b_low_battery_recharges_before_anything_else():
    r, _ = run("b")
    first = r["ticks"][:3]
    assert all(t["doing"] == "GoToDock" and t["parcel"] == "waiting" for t in first)
    assert first[-1]["battery"] == 100
    assert r["final_parcel"] == "delivered"


def test_c_obstacle_waits_then_takes_another_route():
    r, text = run("c")
    assert r["waited_ticks"] == 3
    assert r["routes_tried"] == ["A", "B"] and r["final_parcel"] == "delivered"
    assert "1 failure from 3" in text  # the Retry decorator counted the failed drive


def test_d_obstacle_clears_robot_keeps_its_route():
    r, _ = run("d")
    assert r["routes_tried"] == ["A"] and 1 <= r["waited_ticks"] < 3 and r["final_parcel"] == "delivered"


def test_e_recharge_interrupts_the_delivery_and_it_resumes():
    r, _ = run("e")
    doing = [t["doing"] for t in r["ticks"]]
    first_move, first_dock = doing.index("MoveToDestination"), doing.index("GoToDock")
    assert first_move < first_dock
    assert all(t["parcel"] == "carried" for t in r["ticks"] if t["doing"] == "GoToDock")
    assert r["final_parcel"] == "delivered"


def test_f_every_route_blocked_gives_up_safely():
    r, text = run("f")
    assert r["routes_tried"] == ["A", "B", "C"] and r["final_parcel"] == "undeliverable"
    assert r["final_position"] == "Dock"
    assert "final failure [status: 3 failure from 3]" in text


def test_unknown_scenario(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["lab7_behavior_tree.py", "z"])
    assert L.main() == 2
