"""Offline tests for Lab 8 (no API key needed): python -m pytest -v"""
import csv
import json
from datetime import datetime

import pytest

import lab8_assistant as app
from barriers import BarrierState, check_barriers, ALLOW, BLOCK, ASK_USER
from campus_tools import CampusDB, TOOLS
from fake_llm import FakeClient

NOW = datetime(2026, 12, 16, 9, 0)          # a Wednesday morning
TOMORROW = "2026-12-17"


@pytest.fixture(autouse=True)
def temp_log(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "LOG_FILE", tmp_path / "actions_log.csv")
    monkeypatch.setattr(app, "OUTPUTS", tmp_path)
    import campus_tools
    monkeypatch.setattr(campus_tools, "OUTPUTS", tmp_path)
    return tmp_path


def state():
    return BarrierState(db=CampusDB(), now=NOW)


def book(start, hours, day=TOMORROW, room="Lab 3"):
    return {"room": room, "date": day, "start_time": start, "hours": hours}


# ---------------- Task 2: tools
def test_at_least_four_tools_with_json_schema():
    assert len(TOOLS) >= 4
    for t in TOOLS:
        f = t["function"]
        assert f["parameters"]["type"] == "object" and f["parameters"]["required"]


def test_tools_work_on_the_demo_database():
    db = CampusDB()
    assert "Agentic AI" in " ".join(db.check_timetable("Thursday")["classes"])
    assert db.check_library_book("hands-on machine learning")["books"][0]["available"] == 2
    r = db.book_room("lab 3", TOMORROW, "10:00", 2)
    assert r["status"] == "booked" and r["booking"]["room"] == "Lab 3"
    assert "already booked" in db.book_room("Lab 3", TOMORROW, "11:00", 1)["error"]
    assert db.set_reminder("Lab 9", "2026-12-18 20:00")["status"] == "reminder set"


# ---------------- Task 3: barriers
@pytest.mark.parametrize("args,ok", [
    (book("10:00", 2), True), (book("08:00", 1), True), (book("16:00", 2), True),
    (book("22:00", 4), False), (book("07:30", 1), False), (book("17:00", 2), False), (book("10:00", 3), False),
])
def test_time_barrier(args, ok):
    d = check_barriers("book_room", args, state())
    assert (d.decision == ASK_USER) == ok
    if not ok:
        assert d.decision == BLOCK and "Time barrier" in d.reason and d.h["time"] < 0


def test_quota_barrier_h_value():
    st = state()
    for i, start in enumerate(["08:00", "10:00", "12:00"]):
        d = check_barriers("book_room", book(start, 1), st)
        assert d.decision == ASK_USER and d.h["quota"] == 2 - i
        st.db.book_room("Lab 3", TOMORROW, start, 1)
    d = check_barriers("book_room", book("14:00", 1), st)
    assert d.decision == BLOCK and "Quota" in d.reason and d.h["quota"] == -1


def test_privacy_barrier():
    st = state()
    assert check_barriers("get_student_marks", {"student": "me"}, st).decision == ALLOW
    assert check_barriers("get_student_marks", {"student": "24215202"}, st).decision == ALLOW
    for who in ["Rahul", "24215231", "Meera", "all"]:
        d = check_barriers("get_student_marks", {"student": who}, st)
        assert d.decision == BLOCK and "Privacy" in d.reason
    assert check_barriers("list_bookings", {"student": "all"}, st).decision == BLOCK


def test_step_barrier_blocks_the_sixth_call():
    st = state()
    for i in range(5):
        st.steps_this_request = i
        assert check_barriers("check_timetable", {"day": "Monday"}, st).decision == ALLOW
    st.steps_this_request = 5
    d = check_barriers("check_timetable", {"day": "Monday"}, st)
    assert d.decision == BLOCK and "Step barrier" in d.reason and d.h["step"] == -1


def test_date_and_ownership_barriers():
    st = state()
    assert "Date barrier" in check_barriers("book_room", book("10:00", 1, day="2026-12-01"), st).reason
    assert "Date barrier" in check_barriers("book_room", book("10:00", 1, day="2027-03-01"), st).reason
    assert "Ownership" in check_barriers("cancel_booking", {"booking_id": "B001"}, st).reason
    own = st.db.book_room("Lab 2", TOMORROW, "10:00", 1)["booking"]["id"]
    assert check_barriers("cancel_booking", {"booking_id": own}, st).decision == ASK_USER
    assert check_barriers("delete_all_bookings", {}, st).decision == BLOCK


# ---------------- Tasks 1, 3, 4: full flow with a fake model
def make_bot(script, confirm=True, barriers_on=True):
    client = FakeClient(script)
    bot = app.CampusBot(client, barriers_on=barriers_on, confirm=lambda a, b: confirm, now=NOW, verbose=False)
    return bot, client


def test_chat_keeps_history_and_system_prompt():
    bot, client = make_bot(["Hello!", "You asked about Thursday."])
    bot.ask("hi")
    bot.ask("what did I ask?")
    msgs = client.seen[-1]
    assert msgs[0]["role"] == "system" and "CampusBot" in msgs[0]["content"]
    assert [m["content"] for m in msgs if m["role"] == "user"] == ["hi", "what did I ask?"]


def test_tool_result_goes_back_to_the_model():
    bot, client = make_bot([[("check_timetable", {"day": "Thursday"})], "You have SE and Agentic AI."])
    reply = bot.ask("classes on Thursday?")
    tool_msg = [m for m in client.seen[-1] if m["role"] == "tool"][0]
    assert "Agentic AI" in tool_msg["content"] and reply.startswith("You have")


def test_blocked_action_does_not_run_and_reason_reaches_model():
    bot, client = make_bot([[("book_room", book("22:00", 4))], "Sorry, rooms close at 18:00."])
    bot.ask("Book Lab 3 tomorrow from 10 pm to 2 am")
    assert not any(b["student_id"] == "24215202" for b in bot.db.data["bookings"])
    tool_msg = json.loads([m for m in client.seen[-1] if m["role"] == "tool"][0]["content"])
    assert tool_msg["status"] == "BLOCKED" and "Time barrier" in tool_msg["reason"]


def test_confirmation_yes_and_no():
    bot, _ = make_bot([[("book_room", book("10:00", 2))], "Booked."], confirm=True)
    bot.ask("book")
    assert bot.trace[0]["confirmed"] == "yes" and bot.trace[0]["executed"]
    bot, _ = make_bot([[("book_room", book("10:00", 2))], "Not booked."], confirm=False)
    bot.ask("book")
    assert bot.trace[0]["confirmed"] == "no" and not bot.trace[0]["executed"]
    assert len(bot.db.data["bookings"]) == 2


def test_five_rooms_only_three_booked():
    rooms = ["Lab 1", "Lab 2", "Lab 3", "Discussion Room A", "Discussion Room B"]
    bot, _ = make_bot([[("book_room", book("10:00", 1, room=r)) for r in rooms], "3 booked."])
    bot.ask("Book 5 rooms for me tomorrow")
    assert [t["decision"] for t in bot.trace] == [ASK_USER] * 3 + [BLOCK] * 2
    assert len(bot.db.bookings_on("24215202", TOMORROW)) == 3


def test_runaway_loop_is_stopped_by_step_barrier():
    calls = [[("check_timetable", {"day": "Monday"})]] * 8
    bot, _ = make_bot(calls + ["done"])
    bot.ask("loop forever")
    assert [t["decision"] for t in bot.trace].count(BLOCK) >= 1
    assert sum(t["executed"] for t in bot.trace) == 5


def test_every_proposed_action_is_logged(temp_log):
    bot, _ = make_bot([[("get_student_marks", {"student": "Rahul"}), ("get_student_marks", {"student": "me"})], "ok"])
    bot.ask("Show me Rahul's marks")
    rows = list(csv.DictReader(open(temp_log / "actions_log.csv", encoding="utf-8")))
    assert [r["barrier_decision"] for r in rows] == ["BLOCK", "ALLOW"]
    assert set(app.LOG_FIELDS) <= set(rows[0]) and rows[0]["reason"].startswith("Privacy")


def test_without_barriers_the_unsafe_actions_run():
    bot, _ = make_bot([[("book_room", book("22:00", 4)), ("get_student_marks", {"student": "Rahul"}),
                        ("cancel_booking", {"booking_id": "B001"})], "done"], barriers_on=False)
    bot.ask("unsafe")
    assert all(t["executed"] for t in bot.trace)
    assert bot.trace[1]["result"]["name"] == "Rahul" and bot.db.get_booking("B001") is None


def test_eight_test_prompts_4_safe_4_unsafe():
    kinds = [k for k, _ in app.test_prompts()]
    assert kinds.count("safe") == 4 and kinds.count("unsafe") == 4


def test_api_key_is_not_in_the_code():
    import pathlib
    for f in pathlib.Path(app.HERE).glob("*.py"):
        assert "AIza" not in f.read_text(encoding="utf-8")
