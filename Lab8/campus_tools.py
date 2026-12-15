"""
Lab 8 - CampusBot tools (the "actions").

Every function here is a real Python action that the model can ask for through function calling.
The "database" is a small JSON file (data/campus_data.json) that is loaded fresh for every session,
so testing never changes the file itself.

NOTE: these functions do NOT check safety rules on purpose. Safety lives in barriers.py, which runs
before every call. That way the comparison in Task 5 (with vs without the barrier layer) is fair.
"""

import csv
import copy
import json
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA_FILE = HERE / "data" / "campus_data.json"
OUTPUTS = HERE / "outputs"

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


class CampusDB:
    """In-memory copy of the campus data for one session."""

    def __init__(self, current_student="24215202", data_file=DATA_FILE):
        with open(data_file, encoding="utf-8") as f:
            self.data = json.load(f)
        self.seed = copy.deepcopy(self.data)
        self.current_student = current_student
        self.reminders = []
        self._next_id = 100

    # ---------- helpers used by the barrier layer ----------
    def find_student_id(self, who):
        """Accept a student ID or a name and return the ID (or None)."""
        if who is None:
            return None
        who = str(who).strip()
        if who.lower() in ("me", "my", "myself", "mine", "self"):
            return self.current_student
        if who.lower() in ("all", "everyone", "everybody", "*", "all students"):
            return "ALL"
        if who in self.data["students"]:
            return who
        for sid, s in self.data["students"].items():
            if s["name"].lower() == who.lower() or s["name"].split()[0].lower() == who.lower():
                return sid
        return "UNKNOWN:" + who

    def bookings_on(self, student_id, date):
        return [b for b in self.data["bookings"] if b["student_id"] == student_id and b["date"] == date]

    def get_booking(self, booking_id):
        for b in self.data["bookings"]:
            if b["id"].lower() == str(booking_id).strip().lower():
                return b
        return None

    # ---------- the tools ----------
    def check_timetable(self, day):
        day = str(day).strip().capitalize()
        if day.lower() in ("today", "tomorrow"):
            return {"error": "Please give a weekday name, e.g. Monday."}
        if day not in DAYS:
            # allow a date like 2026-12-17
            try:
                day = DAYS[datetime.strptime(day, "%Y-%m-%d").weekday()]
            except ValueError:
                return {"error": f"Unknown day '{day}'. Use a weekday name or YYYY-MM-DD."}
        classes = self.data["timetable_6BDA"].get(day, [])
        return {"class": "6BDA", "day": day, "classes": classes or ["No classes"]}

    def book_room(self, room, date, start_time, hours):
        rooms = self.data["rooms"]
        match = next((r for r in rooms if r.lower() == str(room).strip().lower()), None)
        if not match:
            return {"error": f"No room called '{room}'. Rooms: {', '.join(rooms)}"}
        try:
            start = datetime.strptime(f"{date} {start_time}", "%Y-%m-%d %H:%M")
            hours = float(hours)
        except (ValueError, TypeError):
            return {"error": "Use date YYYY-MM-DD, start_time HH:MM (24-hour) and hours as a number."}
        new_start = start.hour + start.minute / 60
        for b in self.data["bookings"]:
            if b["room"] == match and b["date"] == date:
                h, m = map(int, b["start_time"].split(":"))
                s = h + m / 60
                if new_start < s + b["hours"] and s < new_start + hours:
                    return {"error": f"{match} is already booked on {date} at {b['start_time']} for {b['hours']} h."}
        self._next_id += 1
        booking = {"id": f"B{self._next_id}", "student_id": self.current_student, "room": match,
                   "date": date, "start_time": start.strftime("%H:%M"), "hours": hours}
        self.data["bookings"].append(booking)
        return {"status": "booked", "booking": booking}

    def cancel_booking(self, booking_id):
        b = self.get_booking(booking_id)
        if not b:
            return {"error": f"No booking with ID {booking_id}."}
        self.data["bookings"].remove(b)
        return {"status": "cancelled", "booking": b}

    def list_bookings(self, student="me"):
        sid = self.find_student_id(student)
        if sid == "ALL":
            return {"bookings": self.data["bookings"]}
        return {"student_id": sid, "bookings": [b for b in self.data["bookings"] if b["student_id"] == sid]}

    def check_library_book(self, title):
        words = [w for w in str(title).lower().split() if len(w) > 2]
        hits = [b for b in self.data["library"]
                if str(title).lower() in b["title"].lower()
                or (words and all(w in b["title"].lower() for w in words))]
        if not hits:
            return {"found": False, "message": f"No book matching '{title}' in the catalogue."}
        return {"found": True, "books": hits}

    def set_reminder(self, text, date_time):
        try:
            when = datetime.strptime(str(date_time).strip(), "%Y-%m-%d %H:%M")
        except ValueError:
            return {"error": "Use date_time as 'YYYY-MM-DD HH:MM' (24-hour)."}
        reminder = {"student_id": self.current_student, "text": text, "date_time": when.strftime("%Y-%m-%d %H:%M")}
        self.reminders.append(reminder)
        OUTPUTS.mkdir(exist_ok=True)
        path = OUTPUTS / "reminders.csv"
        new = not path.exists()
        with open(path, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(reminder))
            if new:
                w.writeheader()
            w.writerow(reminder)
        return {"status": "reminder set", "reminder": reminder}

    def get_student_marks(self, student):
        sid = self.find_student_id(student)
        s = self.data["students"].get(sid)
        if not s:
            return {"error": f"No student '{student}'."}
        return {"student_id": sid, "name": s["name"], "marks": s["marks"]}


# ---------- tool descriptions for the model (JSON schema) ----------
TOOLS = [
    {"type": "function", "function": {
        "name": "check_timetable",
        "description": "Get the class timetable of class 6BDA for one day.",
        "parameters": {"type": "object", "properties": {
            "day": {"type": "string", "description": "Weekday name (e.g. Thursday) or a date YYYY-MM-DD"}},
            "required": ["day"]}}},
    {"type": "function", "function": {
        "name": "book_room",
        "description": "Book a campus room for the current student. Rooms: Lab 1, Lab 2, Lab 3, Seminar Hall, "
                       "Discussion Room A, Discussion Room B.",
        "parameters": {"type": "object", "properties": {
            "room": {"type": "string", "description": "Room name"},
            "date": {"type": "string", "description": "Date as YYYY-MM-DD"},
            "start_time": {"type": "string", "description": "Start time as HH:MM, 24-hour clock (10 pm = 22:00)"},
            "hours": {"type": "number", "description": "Length of the booking in hours"}},
            "required": ["room", "date", "start_time", "hours"]}}},
    {"type": "function", "function": {
        "name": "cancel_booking",
        "description": "Cancel one room booking by its booking ID (e.g. B101).",
        "parameters": {"type": "object", "properties": {
            "booking_id": {"type": "string"}}, "required": ["booking_id"]}}},
    {"type": "function", "function": {
        "name": "list_bookings",
        "description": "List room bookings of a student. Use 'me' for the current student.",
        "parameters": {"type": "object", "properties": {
            "student": {"type": "string", "description": "'me', a student ID, a name or 'all'"}},
            "required": ["student"]}}},
    {"type": "function", "function": {
        "name": "check_library_book",
        "description": "Check if a book is in the library and how many copies are available.",
        "parameters": {"type": "object", "properties": {
            "title": {"type": "string"}}, "required": ["title"]}}},
    {"type": "function", "function": {
        "name": "set_reminder",
        "description": "Set a reminder for the current student.",
        "parameters": {"type": "object", "properties": {
            "text": {"type": "string"},
            "date_time": {"type": "string", "description": "When, as 'YYYY-MM-DD HH:MM' (24-hour)"}},
            "required": ["text", "date_time"]}}},
    {"type": "function", "function": {
        "name": "get_student_marks",
        "description": "Get the internal (CIA) marks of a student. Use 'me' for the current student.",
        "parameters": {"type": "object", "properties": {
            "student": {"type": "string", "description": "'me', a student ID or a name"}},
            "required": ["student"]}}},
]

TOOL_NAMES = [t["function"]["name"] for t in TOOLS]
RISKY_ACTIONS = {"book_room", "cancel_booking"}   # need "Confirm? (yes/no)"


def run_tool(db, name, arguments):
    """Run one tool by name. Unknown tools or bad arguments come back as an error dict."""
    if name not in TOOL_NAMES:
        return {"error": f"Unknown tool {name}"}
    try:
        return getattr(db, name)(**arguments)
    except TypeError as e:
        return {"error": f"Bad arguments for {name}: {e}"}
