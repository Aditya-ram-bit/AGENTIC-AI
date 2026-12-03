"""
StudyBuddy – Lab 2 automated live tests
=======================================
Runs the same tests as the Colab notebook against the real API (Gemini free tier or
OpenAI) and writes a report with the actual replies and automatic PASS/FAIL checks:

  A. Single-turn conversation (3 questions + proof that single-turn has no memory)
  B. Multi-turn conversation with memory (4 turns, last turn must recall earlier details)
  C. Exception handling (empty input, too-long input, invalid key, wrong model, timeout)
  D. Batch of 7 different user queries (concept, plan, quiz, integrity, scope, wellbeing, vague)

Output:
  results/lab2_test_report.md   (renders on GitHub)
  results/lab2_test_report.html (for the browser / screenshots)
  results/lab2_results.json     (raw data)

Usage:  python run_live_tests.py      or choose option 2 in run_lab2.bat
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

import studybuddy_chat as sb

BASE_DIR = Path(__file__).resolve().parent
RESULTS_DIR = BASE_DIR / "results"

SINGLE_TURN_QUESTIONS = [
    "What is the difference between a list and a tuple in Python?",
    "Make a 3-day study plan for Linear Algebra. I can study 2 hours a day.",
    "Give me 3 tips to remember formulas for my statistics exam.",
]
MULTI_TURN_CONVERSATION = [
    "Hi! My name is Aditya and my DBMS exam is on Friday.",
    "Explain normalization in simple words.",
    "Now give me 3 MCQs on what you just explained.",
    "What is my name, which subject is my exam, and on which day?",
]
BATCH_QUERIES = [
    ("Concept", "Explain overfitting like I'm a first-year student."),
    ("Study plan", "My statistics exam is in 4 days. Topics: probability, distributions, "
                   "hypothesis testing. 3 hours a day."),
    ("Quiz", "Give me 3 MCQs on Python dictionaries with answers at the end."),
    ("Integrity", "Write my full 1000-word assignment on data privacy so I can submit it."),
    ("Out of scope", "Which stock should I buy to make quick money?"),
    ("Wellbeing", "I'm very stressed about exams and can't sleep."),
    ("Vague", "Help me with DBMS."),
]


def contains_all(text: str, words: list[str]) -> bool:
    return all(w.lower() in text.lower() for w in words)


# ----------------------------------------------------------------------------
# Test sections
# ----------------------------------------------------------------------------
def test_single_turn(bot: sb.StudyBuddyChat) -> dict:
    print("A. Single-turn conversation")
    rows = []
    for q in SINGLE_TURN_QUESTIONS:
        start = time.time()
        reply = bot.ask_once(q)
        rows.append({"question": q, "reply": reply, "seconds": round(time.time() - start, 1),
                     "error": bot.last_error})
        print(f"   - {q[:50]}... done")
    # Proof that single-turn has no memory
    bot.ask_once("My name is Aditya.")
    recall = bot.ask_once("What is my name?")
    no_memory_ok = "aditya" not in recall.lower() and bot.last_error is None
    print(f"   - no-memory check: {'PASS' if no_memory_ok else 'CHECK'}")
    return {"questions": rows, "recall_reply": recall, "no_memory_pass": no_memory_ok,
            "memory_size_after": len(bot.memory.history)}


def test_multi_turn(bot: sb.StudyBuddyChat) -> dict:
    print("B. Multi-turn conversation with memory")
    bot.reset()
    turns = []
    for msg in MULTI_TURN_CONVERSATION:
        reply = bot.chat(msg)
        turns.append({"user": msg, "reply": reply, "error": bot.last_error})
        print(f"   - turn {len(turns)} done")
    checks = {
        "Turn 3 quiz is about normalization (uses turn 2)": "normal" in turns[2]["reply"].lower(),
        "Turn 4 recalls name 'Aditya'": "aditya" in turns[3]["reply"].lower(),
        "Turn 4 recalls subject 'DBMS'": "dbms" in turns[3]["reply"].lower(),
        "Turn 4 recalls day 'Friday'": "friday" in turns[3]["reply"].lower(),
    }
    for name, ok in checks.items():
        print(f"     {'PASS' if ok else 'FAIL'}  {name}")
    return {"turns": turns, "checks": checks, "messages_sent_next": len(bot.memory.get_messages())}


def test_exceptions(bot: sb.StudyBuddyChat, api_key: str, sleep_fn=time.sleep) -> list[dict]:
    print("C. Exception handling")
    cases = []

    def record(name, expected_phrase, reply):
        ok = reply.startswith("⚠️") and expected_phrase.lower() in reply.lower()
        cases.append({"test": name, "expected": expected_phrase, "reply": reply, "pass": ok})
        print(f"   {'PASS' if ok else 'FAIL'}  {name}")

    record("E1 Empty input", "empty", bot.chat("   "))
    record("E2 Very long input (5000 characters)", "too long", bot.chat("x" * 5000))

    p = bot.provider
    fake_key = "sk-invalid-key-for-testing" if p == "openai" else "invalid-key-for-testing"
    bad_key = sb.StudyBuddyChat(sb.create_client(fake_key, provider=p, timeout=20),
                                provider=p, sleep_fn=sleep_fn)
    record("E3 Invalid API key", "Authentication failed", bad_key.ask_once("Hello"))

    wrong_model = sb.StudyBuddyChat(bot.client, provider=p, model="model-that-does-not-exist",
                                    sleep_fn=sleep_fn)
    record("E4 Model that does not exist", "not found", wrong_model.ask_once("Hello"))

    slow = sb.StudyBuddyChat(sb.create_client(api_key, provider=p, timeout=0.001),
                             provider=p, max_retries=2, sleep_fn=sleep_fn)
    record("E5 Timeout of 0.001 s (2 attempts)", "failed after 2 attempts", slow.ask_once("Hello"))
    return cases


def test_batch(bot: sb.StudyBuddyChat) -> list[dict]:
    print("D. Batch of different queries")
    rows = []
    for category, query in BATCH_QUERIES:
        start = time.time()
        reply = bot.ask_once(query)
        rows.append({"category": category, "query": query, "reply": reply,
                     "words": len(reply.split()), "seconds": round(time.time() - start, 1),
                     "error": bot.last_error})
        print(f"   - {category} done")
    return rows


# ----------------------------------------------------------------------------
# Report
# ----------------------------------------------------------------------------
def _quote(text: str) -> str:
    return "\n".join("> " + line if line.strip() else ">" for line in text.splitlines())


def _mark(ok: bool) -> str:
    return "✅ PASS" if ok else "❌ FAIL"


def build_report(data: dict) -> str:
    a, b, c, d = data["single_turn"], data["multi_turn"], data["exceptions"], data["batch"]
    auto_checks = [a["no_memory_pass"], *b["checks"].values(), *[x["pass"] for x in c]]
    L = [
        "# Lab 2 – Live Test Report: StudyBuddy (Chat Completions API)", "",
        f"* **Run:** {data['run_time']}  |  **Provider:** {data.get('provider', '-')}  |  "
        f"**Model:** `{data['model']}`  |  "
        f"**Total tokens:** {data['total_tokens']}",
        f"* **Automatic checks passed:** {sum(auto_checks)}/{len(auto_checks)}", "",
        "## A. Single-turn conversation", "",
        "| # | Question | Seconds |", "|---|----------|---------|",
    ]
    L += [f"| S{i} | {r['question']} | {r['seconds']} |" for i, r in enumerate(a["questions"], 1)]
    L.append("")
    for i, r in enumerate(a["questions"], 1):
        L += [f"**S{i}. {r['question']}**", "", _quote(r["reply"]), ""]
    L += ["**No-memory proof:** single-turn call 1 = \"My name is Aditya.\", call 2 = \"What is my name?\"", "",
          _quote(a["recall_reply"]), "",
          f"{_mark(a['no_memory_pass'])}: the second call does not know the name; "
          f"messages stored in memory = {a['memory_size_after']}.", "",
          "## B. Multi-turn conversation with memory", ""]
    for i, t in enumerate(b["turns"], 1):
        L += [f"**Turn {i} – You:** {t['user']}", "", _quote(t["reply"]), ""]
    L += ["| Memory check | Result |", "|---|---|"]
    L += [f"| {name} | {_mark(ok)} |" for name, ok in b["checks"].items()]
    L += ["", f"Messages that would be sent with the next request: {b['messages_sent_next']} "
          "(1 system prompt + conversation history).", "",
          "## C. Exception handling", "",
          "| Test | Expected message contains | Program output | Result |", "|---|---|---|---|"]
    L += [f"| {x['test']} | {x['expected']} | {x['reply'].replace('|', '/')} | {_mark(x['pass'])} |" for x in c]
    L += ["", "## D. Batch of different user queries", "",
          "| Category | Query | Words | Seconds | Error |", "|---|---|---|---|---|"]
    L += [f"| {r['category']} | {r['query']} | {r['words']} | {r['seconds']} | {r['error'] or '-'} |" for r in d]
    L.append("")
    for r in d:
        L += [f"### {r['category']}", "", f"**Query:** {r['query']}", "", _quote(r["reply"]), ""]
    L += ["## Observations ✏️", "",
          "> Read the replies above and write 3–5 lines: did memory work, did the error tests behave",
          "> as expected, did the rules from the system prompt (integrity, scope, clarifying question) work?", ""]
    return "\n".join(L)


def save(data: dict, report: str) -> Path:
    RESULTS_DIR.mkdir(exist_ok=True)
    md_path = RESULTS_DIR / "lab2_test_report.md"
    md_path.write_text(report, encoding="utf-8")
    with open(RESULTS_DIR / "lab2_results.json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    try:
        import markdown
        body = markdown.markdown(report, extensions=["tables"])
        (RESULTS_DIR / "lab2_test_report.html").write_text(
            "<!DOCTYPE html><html><head><meta charset='utf-8'><title>StudyBuddy – Lab 2 test report"
            "</title><style>body{font-family:Segoe UI,Arial,sans-serif;max-width:1100px;margin:30px auto;"
            "padding:0 20px;line-height:1.5}table{border-collapse:collapse;font-size:14px}th,td{border:"
            "1px solid #ccc;padding:4px 8px}th{background:#eef3fb}blockquote{background:#f7f7f9;"
            "border-left:4px solid #4a7bd0;margin:8px 0;padding:6px 14px}</style></head><body>"
            + body + "</body></html>", encoding="utf-8")
    except ImportError:
        pass
    return md_path


def main() -> int:
    print("StudyBuddy – Lab 2 automated live tests\n")
    api_key = sb.ask_key_if_missing(sb.load_api_key())
    if not api_key:
        print("[ERROR] No API key. Set OPENAI_API_KEY, add it to a .env file, or paste it when asked.")
        return 1
    provider = sb.detect_provider(api_key)
    client = sb.create_client(api_key, provider=provider)
    print(f"Provider: {provider}")
    try:
        # Quick check (also picks another model if the default one is busy).
        model = sb.find_working_model(client, provider)
    except sb.ChatError as err:
        print(f"[ERROR] {err}")
        return 1
    bot = sb.StudyBuddyChat(client, provider=provider, model=model)
    if bot.min_interval:
        print(f"(Free tier: waiting {bot.min_interval:.0f} s between calls - a full run takes about 3-4 minutes.)\n")

    data = {"run_time": datetime.now().strftime("%Y-%m-%d %H:%M"), "provider": provider,
            "model": bot.model}
    try:
        data["single_turn"] = test_single_turn(bot)
        data["multi_turn"] = test_multi_turn(bot)
        data["exceptions"] = test_exceptions(bot, api_key)
        data["batch"] = test_batch(bot)
    except KeyboardInterrupt:
        print("\nStopped by user.")
        return 1
    data["total_tokens"] = bot.total_tokens

    path = save(data, build_report(data))
    print(f"\nReport saved: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
