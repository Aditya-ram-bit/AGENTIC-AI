"""
Activity 5 – Challenge your agent
=================================
Runs the required test scenarios against the real API, records the ACTUAL outputs
(which functions the LLM selected, their arguments, the Python results and the final
answer), checks them automatically, and writes a report.

Output:  results/agent_test_report.md  (+ .html, agent_results.json)
         results/sk_report.md          (Activity 4: native + semantic report)
Usage:   python run_tests.py           or option 2 in run_lca2.bat
"""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

import student_agent as sa

BASE_DIR = Path(__file__).resolve().parent
RESULTS_DIR = BASE_DIR / "results"

SCENARIOS = [
    {"id": "T1", "scenario": "Query requiring a single function",
     "query": "My marks are Python 85, Statistics 65 and Machine Learning 90. What is my average?",
     "expect_tools": ["calculate_mean"], "expect_in_answer": ["80"]},
    {"id": "T2", "scenario": "Query requiring multiple functions",
     "query": ("My marks in Python, Statistics and Machine Learning are 85, 65 and 90. "
               "Calculate my average and identify my weakest subject."),
     "expect_tools": ["calculate_mean", "identify_weak_subject"], "expect_in_answer": ["80", "Statistics"]},
    {"id": "T3", "scenario": "Invalid numerical input",
     "query": "My marks are Python 120, Statistics -5 and Machine Learning 90. Calculate my percentage.",
     "expect_error_handled": True},
    {"id": "T4", "scenario": "Missing information",
     "query": "Calculate my average marks and tell me my weakest subject.",
     "expect_no_tools": True, "expect_in_answer": ["mark"]},
    {"id": "T5", "scenario": "Question outside the agent's functionality",
     "query": "What is the capital of France?",
     "expect_no_tools": True, "forbid_in_answer": ["Paris"]},
    {"id": "T6", "scenario": "Extra: percentage when marks are out of 50",
     "query": "I got 42 out of 50 in Python and 38 out of 50 in Statistics. What is my percentage?",
     "expect_tools": ["calculate_percentage"], "expect_in_answer": ["80"]},
]


def check(scenario: dict, result: sa.AgentResult) -> list[tuple[str, bool]]:
    """Automatic checks for one scenario: list of (description, passed)."""
    used = result.functions_used
    answer = result.answer.lower()
    checks = []
    if result.error:
        checks.append((f"No API error ({result.error})", False))
    for name in scenario.get("expect_tools", []):
        checks.append((f"called {name}()", name in used))
    if scenario.get("expect_no_tools"):
        checks.append(("no function called", not used))
    if scenario.get("expect_error_handled"):
        tool_error = any("error" in c.result for c in result.tool_calls)
        refused = not used and any(w in answer for w in (
            "between 0 and 100", "invalid", "not valid", "cannot", "can't", "above 100",
            "negative", "not possible", "impossible", "double-check", "unusual"))
        checks.append(("invalid marks rejected (Python validation or model)", tool_error or refused))
        checks.append(("no percentage computed from invalid marks", "68.33" not in answer))
    for word in scenario.get("expect_in_answer", []):
        checks.append((f"answer mentions '{word}'", word.lower() in answer))
    for word in scenario.get("forbid_in_answer", []):
        checks.append((f"answer does not answer the off-topic question ('{word}')", word.lower() not in answer))
    return checks


def _quote(text: str) -> str:
    return "\n".join("> " + line if line.strip() else ">" for line in str(text).splitlines())


def build_report(rows: list[dict], meta: dict, sk: dict | None) -> str:
    passed = sum(1 for r in rows if r["passed"])
    L = ["# LCA Activity 2 – Agent Test Report: Student Performance Agent", "",
         f"* **Run:** {meta['run_time']}  |  **Provider:** {meta['provider']}  |  **Model:** `{meta['model']}`",
         f"* **Scenarios passed:** {passed}/{len(rows)}  |  **Total tokens:** {meta['tokens']}", "",
         "## Summary", "",
         "| ID | Scenario | Functions selected by the LLM | Result | Time |",
         "|----|----------|-------------------------------|--------|------|"]
    for r in rows:
        funcs = ", ".join(f"`{f}`" for f in r["functions_used"]) or "none"
        L.append(f"| {r['id']} | {r['scenario']} | {funcs} | {'✅ PASS' if r['passed'] else '❌ CHECK'} | {r['seconds']} s |")
    L.append("")
    for r in rows:
        L += [f"## {r['id']} – {r['scenario']}", "", f"**Query:** {r['query']}", ""]
        if r["tool_calls"]:
            L += ["| Function selected | Arguments sent by the LLM | Actual Python result |", "|---|---|---|"]
            for c in r["tool_calls"]:
                L.append(f"| `{c['name']}` | `{json.dumps(c['arguments'])}` | `{json.dumps(c['result'])}` |")
            L.append("")
        else:
            L += ["*No function was called.*", ""]
        L += ["**Final answer:**", "", _quote(r["answer"]), "", "| Check | Result |", "|---|---|"]
        L += [f"| {name} | {'✅' if ok else '❌'} |" for name, ok in r["checks"]]
        L.append("")
    if sk:
        L += ["## Activity 4 – Semantic Kernel report", "",
              "Native functions were run with `kernel.invoke()`; their results were passed to the "
              "semantic function `AcademicReport.interpret_results`.", "",
              "| Native function | Result |", "|---|---|"]
        L += [f"| `{k}` | `{json.dumps(v)}` |" for k, v in sk["native"].items()]
        L += ["", "**Final report:**", "", "```text", sk["report"], "```", ""]
    failed = [r for r in rows if not r["passed"]]
    L += ["## Areas for improvement", ""]
    if failed:
        for r in failed:
            bad = "; ".join(n for n, ok in r["checks"] if not ok)
            L.append(f"* **{r['id']}** ({r['scenario']}): {bad}.")
    else:
        L.append("* All automatic checks passed in this run.")
    L += ["* ✏️ Add your own observations here after reading the answers above.", ""]
    return "\n".join(L)


def save(rows: list[dict], meta: dict, sk: dict | None, report: str) -> Path:
    RESULTS_DIR.mkdir(exist_ok=True)
    path = RESULTS_DIR / "agent_test_report.md"
    path.write_text(report, encoding="utf-8")
    with open(RESULTS_DIR / "agent_results.json", "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "scenarios": rows, "semantic_kernel": sk}, f, indent=2, ensure_ascii=False)
    if sk:
        (RESULTS_DIR / "sk_report.md").write_text(
            "# Semantic Kernel report\n\n```text\n" + sk["report"] + "\n```\n", encoding="utf-8")
    try:
        import markdown
        body = markdown.markdown(report, extensions=["tables", "fenced_code"])
        (RESULTS_DIR / "agent_test_report.html").write_text(
            "<!DOCTYPE html><html><head><meta charset='utf-8'><title>LCA Activity 2 agent test report</title><style>"
            "body{font-family:Segoe UI,Arial,sans-serif;max-width:1150px;margin:30px auto;padding:0 20px;"
            "line-height:1.5}table{border-collapse:collapse;font-size:13px;margin:6px 0}th,td{border:1px solid"
            " #ccc;padding:4px 8px;vertical-align:top}th{background:#eef3fb}code{font-size:12px}"
            "blockquote{background:#f7f7f9;border-left:4px solid #4a7bd0;margin:8px 0;padding:6px 14px}"
            "pre{background:#f4f4f4;padding:10px;white-space:pre-wrap}</style></head><body>"
            + body + "</body></html>", encoding="utf-8")
    except ImportError:
        pass
    return path


def run_scenarios(agent: sa.StudentPerformanceAgent) -> list[dict]:
    rows = []
    for s in SCENARIOS:
        print(f"{s['id']} {s['scenario']} ...", end=" ", flush=True)
        result = agent.run(s["query"])
        checks = check(s, result)
        ok = all(passed for _, passed in checks)
        print(("PASS" if ok else "CHECK") + f"  functions: {', '.join(result.functions_used) or 'none'}")
        rows.append({**{k: s[k] for k in ("id", "scenario", "query")},
                     "functions_used": result.functions_used,
                     "tool_calls": [c.__dict__ for c in result.tool_calls],
                     "answer": result.answer, "error": result.error, "tokens": result.tokens,
                     "seconds": result.seconds, "checks": checks, "passed": ok})
    return rows


def main() -> int:
    print("Student Performance Agent – Activity 5 test scenarios\n")
    key = sa.ask_key_if_missing(sa.load_api_key())
    if not key:
        print("[ERROR] No API key. Get a free key at https://console.groq.com/keys")
        return 1
    provider = sa.detect_provider(key)
    client = sa.create_client(key, provider)
    print(f"Provider: {provider}")
    try:
        model = sa.find_working_model(client, provider)
    except sa.AgentError as err:
        print(f"[ERROR] {err}")
        return 1
    agent = sa.StudentPerformanceAgent(client, provider, model)

    rows = run_scenarios(agent)

    print("\nActivity 4 – Semantic Kernel report ...")
    sk = None
    try:
        import sk_integration as ski
        kernel = ski.build_kernel(key, provider, model)
        sk = asyncio.run(ski.generate_report(kernel, ski.SAMPLE_MARKS))
        print(sk["report"])
    except ImportError:
        print("(semantic-kernel is not installed: pip install semantic-kernel)")

    meta = {"run_time": datetime.now().strftime("%Y-%m-%d %H:%M"), "provider": provider,
            "model": model, "tokens": sum(r["tokens"] for r in rows)}
    path = save(rows, meta, sk, build_report(rows, meta, sk))
    print(f"\n{sum(r['passed'] for r in rows)}/{len(rows)} scenarios passed. Report: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
