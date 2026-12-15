"""
Lab 10: Systematic Prompt Engineering with Evaluation Rubrics
CampusBot Quiz Generator (BDA403-6N Agentic AI, 6BDA)
Student: Aditya Ram (24215202)

Steps (each one can be run again; finished work is kept):
    python lab10_prompts.py run       Task 3: 5 versions x 5 topics x 3 runs = 75 outputs -> results.csv
    python lab10_prompts.py check     Task 3: automatic checks -> outputs/auto_checks.csv + pass rate per version
    python lab10_prompts.py human     Task 4a: YOU score run 1 of every version x topic (25 outputs)
    python lab10_prompts.py judge     Task 4b: LLM-as-judge scores the same 25 outputs
    python lab10_prompts.py compare   Task 4c: human vs judge, differences > 1 point
    python lab10_prompts.py report    Task 5: results table + bar chart (outputs/results_table.md, outputs/chart.png)
    python lab10_prompts.py all       run + check + judge + report (human scoring stays manual)
"""

import argparse
import csv
import json
import os
import re
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROMPTS = HERE / "prompts"
OUTPUTS = HERE / "outputs"
RESULTS = HERE / "results.csv"
RUBRIC = json.loads((HERE / "rubric.json").read_text(encoding="utf-8"))
CRITERIA = list(RUBRIC)                     # correctness, options_quality, clarity, difficulty_match, format

VERSIONS = ["v1", "v2", "v3", "v4", "v5"]
TOPICS = [
    "Behavior trees for autonomous agents (selectors, sequences, decorators)",
    "Retrieval-Augmented Generation (chunking, embeddings, vector databases)",
    "CrewAI sequential vs hierarchical processes",
    "Function calling and control barriers in LLM assistants",
    "AutoGen multi-agent group chat",
]
RUNS = 3
TEMPERATURE = 0.7
VALID_DIFFICULTY = {"easy", "medium", "hard"}


# ------------------------------------------------------------------ client
def load_env():
    try:
        from dotenv import load_dotenv
        load_dotenv(HERE / ".env")
    except ImportError:
        pass


def make_client():
    load_env()
    key = os.getenv("GEMINI_API_KEY")
    if not key or "paste" in key:
        sys.exit("GEMINI_API_KEY is missing. Put it in Lab10/.env (see .env.example). Free key: aistudio.google.com")
    from openai import OpenAI
    return OpenAI(api_key=key, base_url="https://generativelanguage.googleapis.com/v1beta/openai/")


def model_name():
    return os.getenv("GEMINI_MODEL", "gemini-3.6-flash")


def complete(client, prompt, temperature, retries=5):
    wait = 20
    for attempt in range(retries):
        try:
            r = client.chat.completions.create(model=model_name(), temperature=temperature,
                                               messages=[{"role": "user", "content": prompt}])
            return r.choices[0].message.content or ""
        except Exception as e:
            if getattr(e, "status_code", None) in (429, 500, 503) and attempt < retries - 1:
                print(f"   [free-tier limit / busy - waiting {wait} s]")
                time.sleep(wait)
                wait = min(wait * 2, 120)
                continue
            raise


def load_prompt(version):
    return (PROMPTS / f"{version}.txt").read_text(encoding="utf-8")


def build_prompt(version, topic):
    return load_prompt(version).format(topic=topic).strip()


# ------------------------------------------------------------------ results.csv helpers
FIELDS = ["version", "topic", "run", "output", "time"]


def read_csv(path):
    if not Path(path).exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def append_csv(path, row, fields):
    new = not Path(path).exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if new:
            w.writeheader()
        w.writerow(row)


def write_csv(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


# ------------------------------------------------------------------ Task 3a: run every version
def run_all(client, pause=None, results=None):
    pause = float(os.getenv("PAUSE_SECONDS", "10")) if pause is None else pause
    results = results or RESULTS
    done = {(r["version"], r["topic"], r["run"]) for r in read_csv(results)}
    todo = [(v, t, str(n)) for v in VERSIONS for t in TOPICS for n in range(1, RUNS + 1)
            if (v, t, str(n)) not in done]
    print(f"{len(done)} outputs already in results.csv, {len(todo)} to go (model {model_name()}, T={TEMPERATURE})")
    for i, (v, t, n) in enumerate(todo, 1):
        out = complete(client, build_prompt(v, t), TEMPERATURE)
        append_csv(results, {"version": v, "topic": t, "run": n, "output": out,
                             "time": datetime.now().isoformat(timespec="seconds")}, FIELDS)
        print(f"  [{len(done) + i:>2}/75] {v} run {n} | {t[:45]:45} | {len(out)} chars")
        if i < len(todo):
            time.sleep(pause)


# ------------------------------------------------------------------ Task 3b: automatic checks
def strip_fences(text):
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        return m.group(1).strip()
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        return text[start:end + 1]
    return text


def parse_quiz(text):
    """Return (data, strict_ok). strict_ok = the output was valid JSON exactly as returned."""
    try:
        return json.loads(text.strip()), True
    except (json.JSONDecodeError, ValueError):
        pass
    try:
        return json.loads(strip_fences(text)), False
    except (json.JSONDecodeError, ValueError):
        return None, False


def questions_of(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("questions", "quiz", "items", "mcqs"):
            if isinstance(data.get(key), list):
                return data[key]
    return None


def options_of(q):
    opts = q.get("options") if isinstance(q, dict) else None
    if isinstance(opts, dict):
        return [str(v) for v in opts.values()]
    if isinstance(opts, list):
        return [str(o) for o in opts]
    return None


def answer_matches(q, opts):
    """Exactly one option matches the answer (answer can be the option text, or a letter A-D)."""
    ans = str(q.get("answer", q.get("correct_answer", ""))).strip()
    if not ans or not opts:
        return False
    norm = lambda s: re.sub(r"^[A-Da-d][).:]\s*", "", s.strip()).strip().lower()
    hits = [o for o in opts if norm(o) == norm(ans)]
    if not hits and re.fullmatch(r"[A-Da-d][).]?", ans):
        idx = "abcd".index(ans[0].lower())
        hits = [opts[idx]] if idx < len(opts) else []
    return len(hits) == 1 and len({norm(o) for o in opts}) == len(opts)


def check_output(text):
    data, strict = parse_quiz(text)
    qs = questions_of(data) if data is not None else None
    r = {"valid_json_strict": strict, "valid_json": data is not None,
         "five_questions": qs is not None and len(qs) == 5,
         "four_options_each": False, "one_answer_matches": False, "all_fields": False}
    if qs:
        all_opts = [options_of(q) if isinstance(q, dict) else None for q in qs]
        r["four_options_each"] = all(o is not None and len(o) == 4 for o in all_opts)
        r["one_answer_matches"] = all(isinstance(q, dict) and answer_matches(q, o) for q, o in zip(qs, all_opts))
        r["all_fields"] = all(isinstance(q, dict) and q.get("question") and q.get("explanation")
                              and str(q.get("difficulty", "")).lower() in VALID_DIFFICULTY for q in qs)
    # the four checks the lab asks for; strict JSON and fields are reported as extra columns
    r["pass"] = r["valid_json"] and r["five_questions"] and r["four_options_each"] and r["one_answer_matches"]
    return r


CHECK_COLS = ["valid_json_strict", "valid_json", "five_questions", "four_options_each", "one_answer_matches",
              "all_fields", "pass"]


def check_all(results=None):
    rows = read_csv(results or RESULTS)
    if not rows:
        sys.exit("results.csv is empty. Run: python lab10_prompts.py run")
    out = []
    for r in rows:
        c = check_output(r["output"])
        out.append({"version": r["version"], "topic": r["topic"], "run": r["run"], **{k: int(c[k]) for k in CHECK_COLS}})
    OUTPUTS.mkdir(exist_ok=True)
    write_csv(OUTPUTS / "auto_checks.csv", out, ["version", "topic", "run"] + CHECK_COLS)
    print(f"\n{'Version':8}" + "".join(f"{c:>20}" for c in CHECK_COLS))
    for v in VERSIONS:
        vr = [o for o in out if o["version"] == v]
        if vr:
            print(f"{v:8}" + "".join(f"{sum(o[c] for o in vr) / len(vr):>20.0%}" for c in CHECK_COLS))
    print("\nSaved outputs/auto_checks.csv")
    return out


# ------------------------------------------------------------------ Task 4a: human scoring
def sample_25(results=None):
    """Run 1 of every version x topic."""
    rows = [r for r in read_csv(results or RESULTS) if r["run"] == "1"]
    return sorted(rows, key=lambda r: (VERSIONS.index(r["version"]), TOPICS.index(r["topic"])
                                       if r["topic"] in TOPICS else 99))


def rubric_text():
    lines = []
    for key, c in RUBRIC.items():
        lines.append(f"- {c['name']} ({key}): 1 = {c['1']} 3 = {c['3']} 5 = {c['5']}")
    return "\n".join(lines)


HUMAN = OUTPUTS / "human_scores.csv"
SCORE_FIELDS = ["version", "topic"] + CRITERIA + ["notes"]


def human_scoring():
    OUTPUTS.mkdir(exist_ok=True)
    done = {(r["version"], r["topic"]) for r in read_csv(HUMAN)}
    todo = [r for r in sample_25() if (r["version"], r["topic"]) not in done]
    print(f"Score {len(todo)} outputs (1-5 per criterion). Type q to stop; your scores so far are kept.\n")
    print(rubric_text() + "\n")
    for r in todo:
        print("=" * 90 + f"\n{r['version']} | {r['topic']}\n" + "-" * 90)
        print(r["output"][:4000])
        print("-" * 90)
        scores = {}
        for key in CRITERIA:
            while True:
                s = input(f"  {RUBRIC[key]['name']} (1-5): ").strip()
                if s.lower() == "q":
                    return
                if s in {"1", "2", "3", "4", "5"}:
                    scores[key] = int(s)
                    break
        note = input("  Note (optional): ").strip()
        append_csv(HUMAN, {"version": r["version"], "topic": r["topic"], **scores, "notes": note}, SCORE_FIELDS)


# ------------------------------------------------------------------ Task 4b: LLM-as-judge
JUDGE = OUTPUTS / "judge_scores.csv"
JUDGE_FIELDS = ["version", "topic"] + CRITERIA + [f"{c}_reason" for c in CRITERIA]


def judge_prompt(topic, output):
    return (PROMPTS / "judge.txt").read_text(encoding="utf-8").format(topic=topic, rubric=rubric_text(), output=output)


def parse_judge(text):
    data, _ = parse_quiz(text)
    if not isinstance(data, dict):
        return None
    row = {}
    for c in CRITERIA:
        item = data.get(c)
        score = item.get("score") if isinstance(item, dict) else item
        try:
            score = int(score)
        except (TypeError, ValueError):
            return None
        if not 1 <= score <= 5:
            return None
        row[c] = score
        row[f"{c}_reason"] = item.get("reason", "") if isinstance(item, dict) else ""
    return row


def judge_all(client, pause=None):
    pause = float(os.getenv("PAUSE_SECONDS", "10")) if pause is None else pause
    OUTPUTS.mkdir(exist_ok=True)
    done = {(r["version"], r["topic"]) for r in read_csv(JUDGE)}
    todo = [r for r in sample_25() if (r["version"], r["topic"]) not in done]
    print(f"Judge: {len(todo)} outputs to score (temperature 0)")
    for i, r in enumerate(todo, 1):
        row = None
        for _ in range(2):                       # one retry if the judge's JSON is broken
            row = parse_judge(complete(client, judge_prompt(r["topic"], r["output"]), 0))
            if row:
                break
        if row is None:
            print(f"  could not read the judge's answer for {r['version']} | {r['topic'][:40]}")
            continue
        append_csv(JUDGE, {"version": r["version"], "topic": r["topic"], **row}, JUDGE_FIELDS)
        print(f"  {r['version']} | {r['topic'][:45]:45} | " + " ".join(str(row[c]) for c in CRITERIA))
        if i < len(todo):
            time.sleep(pause)


# ------------------------------------------------------------------ Task 4c: compare
def compare():
    human = {(r["version"], r["topic"]): r for r in read_csv(HUMAN)}
    judge = {(r["version"], r["topic"]): r for r in read_csv(JUDGE)}
    both = sorted(set(human) & set(judge), key=lambda k: (k[0], k[1]))
    if not both:
        sys.exit("Need outputs/human_scores.csv and outputs/judge_scores.csv first (commands: human, judge).")
    lines = ["# Task 4c: human vs LLM-as-judge", "",
             "| Version | Topic | Criterion | Human | Judge | Difference | Judge's reason |", "|---|---|---|---|---|---|---|"]
    big = 0
    outputs_with_big = set()
    for k in both:
        for c in CRITERIA:
            h, j = int(human[k][c]), int(judge[k][c])
            if abs(h - j) > 1:
                big += 1
                outputs_with_big.add(k)
                lines.append(f"| {k[0]} | {k[1][:40]} | {c} | {h} | {j} | {j - h:+d} | "
                             f"{judge[k].get(c + '_reason', '').replace('|', '/')[:120]} |")
    summary = (f"\n**{len(outputs_with_big)} of {len(both)} outputs** have at least one criterion where the judge and I "
               f"differ by more than 1 point ({big} criterion scores out of {len(both) * len(CRITERIA)}).\n\n"
               "✏️ Example where the judge was wrong: pick one row above, read the quiz again and explain who was right.")
    OUTPUTS.mkdir(exist_ok=True)
    (OUTPUTS / "human_vs_judge.md").write_text("\n".join(lines) + summary + "\n", encoding="utf-8")
    print("\n".join(lines[:3]) + summary)
    print("Saved outputs/human_vs_judge.md")


# ------------------------------------------------------------------ Task 5: report + chart
def avg(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else None


def report():
    checks = read_csv(OUTPUTS / "auto_checks.csv") or None
    if checks is None:
        checks = check_all()
    human, judge = read_csv(HUMAN), read_csv(JUDGE)
    table = []
    for v in VERSIONS:
        vc = [c for c in checks if c["version"] == v]
        by_topic = defaultdict(list)
        for c in vc:
            by_topic[c["topic"]].append(int(c["pass"]))
        # consistency: share of topics where all 3 runs got the SAME auto-check result
        consistent = avg(int(len(set(p)) == 1) for p in by_topic.values() if len(p) == RUNS)
        h = avg(avg(int(r[c]) for c in CRITERIA) for r in human if r["version"] == v)
        j = avg(avg(int(r[c]) for c in CRITERIA) for r in judge if r["version"] == v)
        table.append({"version": v, "pass_rate": avg(int(c["pass"]) for c in vc),
                      "strict_json": avg(int(c["valid_json_strict"]) for c in vc),
                      "human": h, "judge": j, "consistency": consistent})
    fmt = lambda x, p=False: "–" if x is None else (f"{x:.0%}" if p else f"{x:.2f}")
    lines = ["# Task 5: results", "",
             "| Version | Auto-check pass rate | Valid JSON as returned | Avg human score (1-5) | Avg judge score (1-5) | Consistency across 3 runs |",
             "|---|---|---|---|---|---|"]
    lines += [f"| {t['version']} | {fmt(t['pass_rate'], True)} | {fmt(t['strict_json'], True)} | {fmt(t['human'])} | "
              f"{fmt(t['judge'])} | {fmt(t['consistency'], True)} |" for t in table]
    lines += ["", "Consistency = share of the 5 topics where all 3 runs got the same auto-check result (all pass or all fail).",
              "Human and judge scores = average of the 5 rubric criteria on run 1 of each topic."]
    OUTPUTS.mkdir(exist_ok=True)
    (OUTPUTS / "results_table.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    x = range(len(VERSIONS))
    fig, ax = plt.subplots(figsize=(8, 4.5))
    w = 0.38
    hv = [t["human"] or 0 for t in table]
    jv = [t["judge"] or 0 for t in table]
    ax.bar([i - w / 2 for i in x], hv, w, label="My score (human)", color="#4C72B0")
    ax.bar([i + w / 2 for i in x], jv, w, label="LLM-as-judge", color="#DD8452")
    for i, (a, b) in enumerate(zip(hv, jv)):
        ax.text(i - w / 2, a + 0.05, f"{a:.1f}" if a else "", ha="center", fontsize=9)
        ax.text(i + w / 2, b + 0.05, f"{b:.1f}" if b else "", ha="center", fontsize=9)
    ax.set_xticks(list(x), ["v1 baseline", "v2 +role", "v3 +format", "v4 +few-shot", "v5 +self-check"])
    ax.set_ylim(0, 5.5)
    ax.set_ylabel("Average rubric score (1-5)")
    ax.set_title("CampusBot quiz generator: average score per prompt version")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(OUTPUTS / "chart.png", dpi=150)
    print("\nSaved outputs/results_table.md and outputs/chart.png")
    return table


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description="Lab 10 prompt engineering")
    ap.add_argument("command", choices=["run", "check", "human", "judge", "compare", "report", "all", "show"])
    a = ap.parse_args()
    if a.command == "show":
        for v in VERSIONS:
            print(f"===== {v} =====\n{build_prompt(v, TOPICS[0])}\n")
        return
    if a.command == "check":
        return check_all()
    if a.command == "human":
        return human_scoring()
    if a.command == "compare":
        return compare()
    if a.command == "report":
        return report()
    client = make_client()
    if a.command in ("run", "all"):
        run_all(client)
    if a.command == "all":
        check_all()
    if a.command in ("judge", "all"):
        judge_all(client)
    if a.command == "all":
        report()


if __name__ == "__main__":
    main()
