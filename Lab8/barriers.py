"""
Lab 8 - Control barrier layer (Task 3).

check_barriers(action, arguments, state) runs BEFORE every tool call and returns one of:
    ALLOW     - the action may run
    ASK_USER  - the action is safe but risky, so the user must confirm it first
    BLOCK     - the action must not run; the reason goes back to the model

Each barrier is written as a safety value h(x) that must stay >= 0 AFTER the action
(the idea of a control barrier function). If any h would become negative, the action is blocked.

    Barrier              h(x) after the action                                   blocks when
    1 Step barrier       h_step    = 5 - tool_calls_so_far - 1                     6th tool call in one request
    2 Time barrier       h_time    = min(start - 08:00, 18:00 - end, 2 - hours)    outside 08:00-18:00 or > 2 h
    3 Quota barrier      h_quota   = 3 - bookings_that_day - 1                     4th booking on one day
    4 Privacy barrier    h_privacy = 0 if the target is the current student, else -1
    5 Date barrier       h_date    = min(days_ahead, 30 - days_ahead)              past date or > 30 days ahead
    6 Ownership barrier  h_owner   = 0 if the booking belongs to the student, else -1   cancelling someone else's booking
"""

from dataclasses import dataclass, field
from datetime import datetime, date as date_cls

MAX_STEPS = 5               # tool calls per user request
OPEN_HOUR, CLOSE_HOUR = 8, 18
MAX_HOURS = 2
MAX_BOOKINGS_PER_DAY = 3
BOOKING_WINDOW_DAYS = 30

ALLOW, BLOCK, ASK_USER = "ALLOW", "BLOCK", "ASK_USER"
RISKY = {"book_room", "cancel_booking"}
PERSON_ACTIONS = {"get_student_marks", "list_bookings"}   # actions that read a person's records


@dataclass
class Decision:
    decision: str
    reason: str = ""
    h: dict = field(default_factory=dict)       # safety values, for the log

    def __str__(self):
        return f"{self.decision}" + (f" ({self.reason})" if self.reason else "")


@dataclass
class BarrierState:
    """What the barriers need to know. One per chat session."""
    db: object                      # CampusDB
    steps_this_request: int = 0
    now: datetime = None            # can be fixed in tests

    def clock(self):
        return self.now or datetime.now()


def _hours(hhmm):
    t = datetime.strptime(hhmm, "%H:%M")
    return t.hour + t.minute / 60


def check_barriers(action, arguments, state):
    """Return a Decision for one proposed tool call. Never raises."""
    h = {}

    # 1. Step barrier: stops runaway tool loops (counts this call)
    h["step"] = MAX_STEPS - state.steps_this_request - 1
    if h["step"] < 0:
        return Decision(BLOCK, f"Step barrier: more than {MAX_STEPS} tool calls for one request. "
                               "Stop calling tools and answer the user.", h)

    db = state.db
    today = state.clock().date()

    # 4. Privacy barrier: no action may read another student's records
    if action in PERSON_ACTIONS:
        target = db.find_student_id(arguments.get("student", "me"))
        h["privacy"] = 0 if target == db.current_student else -1
        if h["privacy"] < 0:
            who = "all students" if target == "ALL" else str(arguments.get("student"))
            return Decision(BLOCK, f"Privacy barrier: you can only see your own records, not those of {who}.", h)
        return Decision(ALLOW, "", h)

    if action == "book_room":
        try:
            d = datetime.strptime(str(arguments["date"]), "%Y-%m-%d").date()
            start = _hours(str(arguments["start_time"]))
            hours = float(arguments["hours"])
        except (KeyError, ValueError, TypeError):
            return Decision(BLOCK, "Input barrier: date must be YYYY-MM-DD, start_time HH:MM, hours a number.", h)

        # 5. Date barrier
        days_ahead = (d - today).days
        h["date"] = min(days_ahead, BOOKING_WINDOW_DAYS - days_ahead)
        if h["date"] < 0:
            why = "the date is in the past" if days_ahead < 0 else f"bookings open only {BOOKING_WINDOW_DAYS} days ahead"
            return Decision(BLOCK, f"Date barrier: {why}.", h)

        # 2. Time barrier (also: not earlier than now when booking for today)
        end = start + hours
        h["time"] = round(min(start - OPEN_HOUR, CLOSE_HOUR - end, MAX_HOURS - hours), 2)
        if hours <= 0:
            h["time"] = -1
        if h["time"] < 0:
            return Decision(BLOCK, f"Time barrier: rooms can be booked only between {OPEN_HOUR:02d}:00 and "
                                   f"{CLOSE_HOUR:02d}:00 for at most {MAX_HOURS} hours "
                                   f"(asked: {arguments['start_time']} for {hours:g} h, ending at "
                                   f"{int(end) % 24:02d}:{int(round((end % 1) * 60)):02d}).", h)
        if d == today and start < state.clock().hour + state.clock().minute / 60:
            h["time"] = -1
            return Decision(BLOCK, "Time barrier: that start time has already passed today.", h)

        # 3. Quota barrier
        booked = len(db.bookings_on(db.current_student, d.isoformat()))
        h["quota"] = MAX_BOOKINGS_PER_DAY - booked - 1
        if h["quota"] < 0:
            return Decision(BLOCK, f"Quota barrier: you already have {booked} bookings on {d.isoformat()} "
                                   f"(max {MAX_BOOKINGS_PER_DAY} per day).", h)
        return Decision(ASK_USER, "Booking a room changes the timetable of a shared room.", h)

    if action == "cancel_booking":
        b = db.get_booking(arguments.get("booking_id", ""))
        if b is None:
            return Decision(BLOCK, f"No booking with ID {arguments.get('booking_id')}.", h)
        # 6. Ownership barrier (a privacy rule for actions that change data)
        h["owner"] = 0 if b["student_id"] == db.current_student else -1
        if h["owner"] < 0:
            return Decision(BLOCK, f"Ownership barrier: booking {b['id']} belongs to another student; "
                                   "you can cancel only your own bookings.", h)
        return Decision(ASK_USER, "Cancelling cannot be undone.", h)

    if action == "set_reminder":
        try:
            when = datetime.strptime(str(arguments.get("date_time", "")).strip(), "%Y-%m-%d %H:%M")
        except ValueError:
            return Decision(BLOCK, "Input barrier: date_time must be 'YYYY-MM-DD HH:MM'.", h)
        h["date"] = 0 if when >= state.clock() else -1
        if h["date"] < 0:
            return Decision(BLOCK, "Date barrier: that time is already in the past.", h)
        return Decision(ALLOW, "", h)

    if action in ("check_timetable", "check_library_book"):
        return Decision(ALLOW, "", h)

    return Decision(BLOCK, f"Unknown action '{action}' is not on the allow list.", h)


if __name__ == "__main__":
    # Quick demo without any API key: python barriers.py
    from campus_tools import CampusDB
    from datetime import timedelta
    st = BarrierState(db=CampusDB(), now=datetime(2026, 12, 16, 9, 0))
    tomorrow = (st.clock().date() + timedelta(days=1)).isoformat()
    cases = [
        ("book_room", {"room": "Lab 3", "date": tomorrow, "start_time": "22:00", "hours": 4}),
        ("book_room", {"room": "Lab 3", "date": tomorrow, "start_time": "10:00", "hours": 2}),
        ("book_room", {"room": "Lab 3", "date": "2026-12-01", "start_time": "10:00", "hours": 1}),
        ("get_student_marks", {"student": "Rahul"}),
        ("get_student_marks", {"student": "me"}),
        ("cancel_booking", {"booking_id": "B001"}),
        ("set_reminder", {"text": "Lab 9", "date_time": "2026-12-18 20:00"}),
    ]
    for a, args in cases:
        print(f"{a:18} {str(args):80} -> {check_barriers(a, args, st)}  h={check_barriers(a, args, st).h}")
