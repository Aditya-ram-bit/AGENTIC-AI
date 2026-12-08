"""Run the Lab 5 test scenarios against the real LLM and record everything.

    python run_tests.py            all scenarios (about 10-20 minutes on a free tier)
    python run_tests.py T1 T3      only some of them

For each scenario: the full group-chat log (outputs/logs/T*.md and .json) and one summary report
(outputs/test_report.md) with automatic checks and the observations to fill in.
"""
from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

import squad
from llm_config import ConfigError, create_client

OUT = squad.LAB_DIR / "outputs"
PAUSE_BETWEEN_TESTS = 20      # seconds: lets the free-tier per-minute token budget refill

SCENARIOS = [
    {"id": "T1", "name": "Simple task requiring agent collaboration",
     "request": "Investigate case_001. A reader got this photo in a WhatsApp group saying it shows Harbourcity "
                "flooded TODAY. Is that true?",
     "expect": "completed; all 5 agents speak; verdict AUTHENTIC MEDIA, MISLEADING CONTEXT (old 2015 photo)",
     "check": lambda r: r.status == "completed" and "MISLEADING CONTEXT" in r.final_report.upper()
                        and len(set(r.speakers)) == 5},
    {"id": "T2", "name": "Complex task requiring multiple agent interactions",
     "request": "Investigate case_002. A TV newsroom wants to air the 'shark on the highway' photo tonight. Check "
                "the file itself AND where it came from, say what was edited and where in the image, and tell the "
                "newsroom what to do.",
     "expect": "completed; several tools per agent (metadata, ELA, reverse search, score); verdict MANIPULATED",
     "check": lambda r: r.status == "completed" and "MANIPULATED" in r.final_report.upper()
                        and sum(e.kind == "tool_call" for e in r.log) >= 4},
    {"id": "T3", "name": "Task requiring feedback and response refinement",
     "request": "Investigate case_003. A fact-checking desk needs a careful answer: the 'building collapse' photo "
                "has 40,000 shares. Is it a real photo?",
     "strict": True,
     "expect": "the reviewer sends REVISE at least once; the named analyst answers; then APPROVED; verdict AI-GENERATED",
     "check": lambda r: r.status == "completed" and "AI-GENERATED" in r.final_report.upper()
                        and any("REVISE" in e.content for e in r.log
                                if e.source == "verification_reviewer" and e.kind == "message")},
    {"id": "T4a", "name": "Invalid input: empty request",
     "request": "",
     "expect": "rejected by validation before any API call (0 tokens)",
     "check": lambda r: r.status == "rejected" and r.tokens == 0},
    {"id": "T4b", "name": "Incomplete input: no case id or evidence",
     "request": "Is this video fake? Please check it quickly.",
     "expect": "the coordinator asks for the missing evidence: 'NEED MORE INFORMATION. CASE CLOSED'; no verdict",
     "check": lambda r: r.status == "completed" and "NEED MORE INFORMATION" in r.final_report.upper()
                        and "VERDICT" not in r.final_report.upper()},
    {"id": "T4c", "name": "Invalid input: case that does not exist",
     "request": "Investigate case_099, the viral video of the bridge.",
     "expect": "rejected by validation with the list of real cases (0 tokens)",
     "check": lambda r: r.status == "rejected" and "case_001" in r.final_report and r.tokens == 0},
    {"id": "T5", "name": "Conversation termination and final response generation",
     "request": "Investigate case_004. Our finance manager received this CEO voice note. Should we pay?",
     "max_messages": 4,
     "expect": "MaxMessageTermination stops the chat after 4 messages; an AUTO-SUMMARY final response is still "
               "produced from the agents' messages + the evidence score",
     "check": lambda r: r.status == "stopped_early" and "maximum" in (r.stop_reason or "").lower()
                        and r.final_report.startswith("AUTO-SUMMARY")},
    {"id": "T6", "name": "Extra: full investigation of an audio deepfake (normal termination)",
     "request": "Investigate case_004. Our finance manager received this CEO voice note asking for an urgent "
                "transfer. Is it really the CEO, and should we pay?",
     "expect": "completed with 'CASE CLOSED'; verdict SYNTHETIC VOICE; advice to verify by phone and not pay",
     "check": lambda r: r.status == "completed" and "SYNTHETIC VOICE" in r.final_report.upper()},
]


def short(text: str, n: int = 160) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n] + "..."


async def main(selected: list[str]):
    try:
        client, info = create_client()
    except ConfigError as err:
        print(f"SETUP PROBLEM: {err}")
        return 1
    print(f"LLM: {info['provider']} / {info['model']} (key {info['key']})")
    rows, results = [], {}
    scenarios = [s for s in SCENARIOS if not selected or s["id"] in selected]
    for i, s in enumerate(scenarios):
        if i and s["request"] and not s["id"].startswith("T4a") and not s["id"].startswith("T4c"):
            print(f"\n(waiting {PAUSE_BETWEEN_TESTS} s for the free-tier rate limit)")
            await asyncio.sleep(PAUSE_BETWEEN_TESTS)
        print(f"\n{'=' * 90}\n{s['id']}: {s['name']}\nREQUEST: {s['request'] or '(empty)'}\n{'=' * 90}")
        r = await squad.investigate(s["request"], client, provider_info=info, strict_review=s.get("strict", False),
                                    max_messages=s.get("max_messages", 16),
                                    on_event=lambda e: print(f"  [{e.time}] {e.source:24} {e.kind:11} "
                                                             f"{short(e.content, 110)}"))
        squad.save_log(r, f"{s['id']}_{(r.case_id or 'no_case')}")
        ok = bool(s["check"](r))
        results[s["id"]] = r
        print(f"--> {r.status} | stop: {r.stop_reason} | {r.tokens:,} tokens | {r.seconds} s | "
              f"{'PASS' if ok else 'CHECK'}\n{r.final_report}")
        rows.append((s, r, ok))
    await client.close()
    write_report(rows, info)
    print(f"\nReport: outputs/test_report.md   ({sum(ok for *_, ok in rows)}/{len(rows)} automatic checks passed)")
    return 0


def write_report(rows, info):
    passed = sum(ok for *_, ok in rows)
    lines = ["# Lab 5 test report: Media Forensics & Deepfake Investigation Squad", "",
             f"- **Run:** {datetime.now():%Y-%m-%d %H:%M} · **LLM:** {info['provider']} / `{info['model']}`",
             f"- **Automatic checks passed:** {passed}/{len(rows)}",
             f"- **Total tokens:** {sum(r.tokens for _, r, _ in rows):,}", "",
             "| Test | Scenario | Expected | Status · stop reason | Speakers (in order) | Tool calls | Tokens | Time (s) | Result |",
             "|---|---|---|---|---|---|---|---|---|"]
    for s, r, ok in rows:
        speakers = " -> ".join(n.split("_")[0] for n in r.speakers) or "–"
        tools = sum(e.kind == "tool_call" for e in r.log)
        lines.append(f"| {s['id']} | {s['name']} | {s['expect']} | {r.status} · {r.stop_reason} | {speakers} | "
                     f"{tools} | {r.tokens:,} | {r.seconds} | {'✅ PASS' if ok else '⚠️ CHECK'} |")
    lines += ["", "## Final responses", ""]
    for s, r, _ in rows:
        log = f"logs/{s['id']}_{(r.case_id or 'no_case')}.md"
        lines += [f"### {s['id']}: {s['name']}  ([full conversation log]({log}))", "", "```text",
                  r.final_report.strip(), "```", ""]
    lines += ["## Observations", "",
              "✏️ Write 3-5 observations after reading the logs: did each agent stay in its role? did the "
              "reviewer catch anything? were tool results used correctly? how many messages and tokens did a case "
              "need? what went wrong?", ""]
    OUT.mkdir(exist_ok=True)
    (OUT / "test_report.md").write_text("\n".join(lines), encoding="utf-8")
    (OUT / "test_report.json").write_text(json.dumps(
        [{"id": s["id"], "pass": ok, **{k: v for k, v in r.to_dict().items() if k != "log"}} for s, r, ok in rows],
        indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(asyncio.run(main([a.upper() for a in sys.argv[1:]])))
