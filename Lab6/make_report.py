"""
make_report.py - turns the results of YOUR crew runs into the submission files.

Run it after `python lab6_crew.py` (and after saving your screenshots in screenshots/):

    python make_report.py

It creates
    my_comparison.txt                    a drafted 150-200 word comparison (first time only):
                                         edit it into your own words and run make_report.py again
    outputs/comparison.md               numbers of both runs + your comparison
    Lab6_Report.pdf                      the report the lab asks for (design table, screenshots,
                                         final plan, observability output, comparison, learnings)
    24215202_AdityaRam_Lab6.zip          everything to upload (RollNo_Name_Lab6.zip)

Everything comes from the files your own runs wrote; nothing is invented. Read the drafted
comparison and change it into your own words before submitting.
"""

import json
import re
import sys
import zipfile
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
SHOTS = HERE / "screenshots"
REPORT = HERE / "Lab6_Report.pdf"
MY_COMPARISON = HERE / "my_comparison.txt"   # the draft is saved here once; edit it, then rebuild
ZIP_NAME = HERE / "24215202_AdityaRam_Lab6.zip"
STUDENT = {"name": "Aditya Ram", "reg": "24215202", "class": "6BDA",
           "course": "BDA403-6N Agentic AI", "college": "CHRIST (Deemed to be University), Delhi NCR"}


# ---------------------------------------------------------------- reading the run results
def load_run(process: str) -> dict | None:
    file = OUT / f"run_{process}.json"
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else None


def check_plan(path: Path) -> dict:
    """Simple, objective checks of a saved plan (used to compare the two plans)."""
    if not path.exists():
        return {"exists": False, "days": 0, "words": 0, "mini_project": False, "checklist": False, "links": 0}
    text = path.read_text(encoding="utf-8")
    days = {int(d) for d in re.findall(r"\bDay\s*(\d{1,2})\b", text, re.I) if 1 <= int(d) <= 14}
    return {
        "exists": True,
        "days": len(days),                                        # how many of Day 1..14 appear
        "words": len(text.split()),
        "mini_project": bool(re.search(r"mini[\s-]*project|portfolio project", text, re.I)),
        "checklist": bool(re.search(r"checklist", text, re.I)),
        "links": len(re.findall(r"https?://", text)),
    }


def plan_score(check: dict) -> int:
    return check["days"] + 2 * check["mini_project"] + 2 * check["checklist"]


# ---------------------------------------------------------------- the drafted comparison
def comparison_text(seq: dict, hier: dict, seq_plan: dict, hier_plan: dict) -> str:
    """A 150-200 word draft built only from the measured numbers. Rewrite it in your words."""
    if not seq or not hier:
        return "Run both processes first (python lab6_crew.py), then run make_report.py again."
    model = f"{seq['provider']}/{seq['model']}"
    s_calls, h_calls = seq["usage_total"]["successful_requests"], hier["usage_total"]["successful_requests"]
    s_tok, h_tok = seq["usage_total"]["total_tokens"], hier["usage_total"]["total_tokens"]
    s_time, h_time = seq["duration_seconds"], hier["duration_seconds"]
    manager_calls = hier.get("usage_by_agent", {}).get("Placement Officer", {}).get("successful_requests", 0)
    slower = "hierarchical" if h_time > s_time else "sequential"
    ratio = max(h_time, s_time) / max(min(h_time, s_time), 0.1)
    delegated = [d["coworker"] for d in hier.get("delegations", [])]

    parts = [f"Both processes ran the same three tasks with the same model ({model})."]
    if hier["status"] != "completed":
        parts.append(f"The hierarchical run did not finish ({hier.get('error', 'unknown error')}), "
                     f"which itself shows how much it depends on the manager model.")
    parts.append(f"The sequential crew took {s_time:.0f} s with {s_calls} LLM calls ({s_tok:,} tokens); "
                 f"the hierarchical crew took {h_time:.0f} s with {h_calls} calls ({h_tok:,} tokens), "
                 f"so the {slower} run took longer, about {ratio:.1f} times as long.")
    parts.append(f"The extra cost is the Placement Officer: it made {manager_calls} of the {h_calls} calls, "
                 f"because for every task it first decides whom to give the work to and then checks the answer.")
    if delegated:
        parts.append(f"I saw the delegation in the step_callback output and in crew_log.txt, where every task "
                     f"is recorded as done by the Placement Officer: it delegated {len(delegated)} times, "
                     f"to the {', then the '.join(delegated)}.")
    else:
        parts.append("The step callback recorded no delegation: the manager answered the tasks itself, "
                     "a known weakness of small manager models.")
    s_score, h_score = plan_score(seq_plan), plan_score(hier_plan)
    if s_score == h_score:
        parts.append(f"On my checks the two plans were equally complete ({seq_plan['days']}/14 days each; "
                     f"{seq_plan['words']} and {hier_plan['words']} words), so [✏️ read both plans and say "
                     f"which one is better for Riya, and why].")
    else:
        better = "sequential" if s_score > h_score else "hierarchical"
        parts.append(f"The {better} process gave the better plan: it covered "
                     f"{max(seq_plan['days'], hier_plan['days'])}/14 days against "
                     f"{min(seq_plan['days'], hier_plan['days'])}/14 and had the requested sections.")
    parts.append("For a fixed workflow like this, sequential is cheaper and more predictable; hierarchical "
                 "helps when the right specialist or order is not known in advance, but needs a strong manager model.")
    return " ".join(parts)


def write_comparison_md(seq, hier, seq_plan, hier_plan, text) -> str:
    rows = ["| | Sequential | Hierarchical |", "|---|---|---|"]

    def cell(run, key, sub=None):
        if not run:
            return "not run"
        value = run.get(key, {}) if sub else run.get(key)
        return value.get(sub, 0) if sub else value

    rows += [
        f"| Status | {cell(seq, 'status')} | {cell(hier, 'status')} |",
        f"| Time (seconds) | {cell(seq, 'duration_seconds')} | {cell(hier, 'duration_seconds')} |",
        f"| LLM calls (counted per agent) | {cell(seq, 'usage_total', 'successful_requests')} | "
        f"{cell(hier, 'usage_total', 'successful_requests')} |",
        f"| Tokens (counted per agent) | {cell(seq, 'usage_total', 'total_tokens')} | "
        f"{cell(hier, 'usage_total', 'total_tokens')} |",
        f"| crew.usage_metrics total_tokens | {cell(seq, 'usage', 'total_tokens')} | "
        f"{cell(hier, 'usage', 'total_tokens')} |",
        f"| Delegations seen by step_callback | {len(seq.get('delegations', [])) if seq else '-'} | "
        f"{len(hier.get('delegations', [])) if hier else '-'} |",
        f"| Plan: days covered (of 14) | {seq_plan['days']} | {hier_plan['days']} |",
        f"| Plan: words | {seq_plan['words']} | {hier_plan['words']} |",
        f"| Plan: mini project / checklist | {seq_plan['mini_project']} / {seq_plan['checklist']} | "
        f"{hier_plan['mini_project']} / {hier_plan['checklist']} |",
    ]
    words = len(text.split())
    md = ("# Lab 6 - Sequential vs hierarchical\n\n" + "\n".join(rows) +
          f"\n\n## Comparison ({words} words)\n\n" + text + "\n")
    (OUT / "comparison.md").write_text(md, encoding="utf-8")
    return md


# ---------------------------------------------------------------- the PDF report
def build_pdf(seq, hier, seq_plan, hier_plan, comparison: str) -> int:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, Preformatted,
                                    SimpleDocTemplate, Spacer, Table, TableStyle)

    sys.path.insert(0, str(HERE))
    import lab6_crew  # for the design table (no LLM call)

    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=9.5, leading=12.5)
    small = ParagraphStyle("small", parent=body, fontSize=7.6, leading=9.4)
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontSize=16, spaceAfter=4, alignment=TA_CENTER)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=12, spaceBefore=8, spaceAfter=4,
                        textColor=colors.HexColor("#1f3a5f"))
    mono = ParagraphStyle("mono", fontName="Courier", fontSize=6.8, leading=8.2)
    width = A4[0] - 3.2 * cm

    def esc(text) -> str:
        return (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                .replace("**", "").replace("✏️", "TO WRITE:"))

    def table(rows, widths, header=True, font=small):
        data = [[Paragraph(esc(c), font) for c in row] for row in rows]
        t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
        style = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9aa5b1")),
                 ("VALIGN", (0, 0), (-1, -1), "TOP"),
                 ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]
        if header:
            style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e7f1fb")))
        t.setStyle(TableStyle(style))
        return t

    run = seq or hier or {}
    story = [
        Paragraph("Lab 6: CrewAI Role-Based Agents with Task Coordination", h1),
        Paragraph(f"Placement Preparation Crew &nbsp;|&nbsp; {STUDENT['name']} &nbsp;|&nbsp; Reg. no. "
                  f"{STUDENT['reg']} &nbsp;|&nbsp; {STUDENT['class']} &nbsp;|&nbsp; {STUDENT['course']}",
                  ParagraphStyle("c", parent=body, alignment=TA_CENTER)),
        Paragraph(f"Runs on {esc(run.get('computer', '?'))} by user {esc(run.get('user', '?'))} "
                  f"({esc(run.get('started', '?'))}) &nbsp;|&nbsp; LLM: {esc(run.get('provider', '?'))}/"
                  f"{esc(run.get('model', '?'))} (free Groq API instead of local Ollama)",
                  ParagraphStyle("c2", parent=small, alignment=TA_CENTER)),
        Spacer(1, 6),
        Paragraph("1. Objective and scenario", h2),
        Paragraph("A role-based crew in CrewAI reads a Data Analyst job description and prepares a 2-week "
                  "placement plan for Riya (Python, SQL and Excel basics). The same three tasks run once with "
                  "<b>Process.sequential</b> and once with <b>Process.hierarchical</b> (a Placement Officer as "
                  "manager), and the runs are monitored with CrewAI's observability features.", body),
        Paragraph("2. Agent and task design", h2),
    ]
    design = [line.strip("|").split("|") for line in lab6_crew.design_table().splitlines()]
    design = [[c.strip() for c in row] for row in design if not set("".join(row)) <= set("-: ")]
    story.append(table(design, [2.2 * cm, 2.6 * cm, 4.0 * cm, 5.0 * cm, width - 13.8 * cm]))
    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>Coordination:</b> the Skill Gap task has <i>context=[skills task]</i> and the "
                           "Study Plan task has <i>context=[gap task]</i>, so each agent receives the previous "
                           "agent's output. {job_post} and {profile} are filled by crew.kickoff(inputs=...). "
                           "In the hierarchical run the tasks have no fixed agent: the Placement Officer decides "
                           "who does each one with its delegation tool.", body))
    arch = HERE / "architecture" / "architecture.png"
    if arch.exists():
        story.append(Spacer(1, 4))
        story.append(Image(str(arch), width=width, height=width * 0.42))

    story.append(Paragraph("3. Screenshots of the runs", h2))
    shots = sorted(p for p in SHOTS.glob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg")
                   and not p.name.startswith("offline_"))  # offline_* are for the README only
    if not shots:
        story.append(Paragraph("<font color='#b91c1c'>No screenshots found. Save them in Lab6/screenshots/ "
                               "and run make_report.py again.</font>", body))
    for shot in shots:
        from reportlab.lib.utils import ImageReader
        w, h = ImageReader(str(shot)).getSize()
        scale = min(width / w, 8.5 * cm / h)
        story.append(KeepTogether([Paragraph(esc(shot.stem.replace("_", " ")), small),
                                   Image(str(shot), width=w * scale, height=h * scale), Spacer(1, 4)]))

    story.append(Paragraph("4. The final 2-week plan (sequential run, outputs/riya_plan.md)", h2))
    plan_file = OUT / "riya_plan.md"
    if plan_file.exists():
        lines = plan_file.read_text(encoding="utf-8").splitlines()
        rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in lines
                if l.strip().startswith("|") and not set(l.strip()) <= set("|-: ")]
        other = [l for l in lines if not l.strip().startswith("|") and l.strip()]
        if rows and len({len(r) for r in rows}) == 1:
            n = len(rows[0])
            story.append(table(rows, [width / n] * n))
            story.append(Spacer(1, 4))
            for line in other[1:40]:
                story.append(Paragraph(esc(line.lstrip("#> ").strip()), small))
        else:
            story.append(Preformatted("\n".join(lines[:90]), mono))
    else:
        story.append(Paragraph("outputs/riya_plan.md not found: run python lab6_crew.py first.", body))

    story.append(Paragraph("5. Observability output", h2))
    for name, r in (("Sequential", seq), ("Hierarchical", hier)):
        if not r:
            continue
        story.append(Paragraph(f"<b>{name} run, callback output</b> (step_callback and task_callback):", body))
        story.append(Preformatted("\n".join(r.get("events", [])[:12]) or "(no events)", mono))
        u = r.get("usage", {})
        story.append(Paragraph(f"crew.usage_metrics: total_tokens={u.get('total_tokens')}, prompt_tokens="
                               f"{u.get('prompt_tokens')}, completion_tokens={u.get('completion_tokens')}, "
                               f"successful_requests={u.get('successful_requests')}", small))
        per = [["Agent", "LLM calls", "Tokens"]] + [[role, v["successful_requests"], v["total_tokens"]]
                                                   for role, v in r.get("usage_by_agent", {}).items()]
        story.append(table(per, [5 * cm, 3 * cm, 3 * cm]))
        story.append(Spacer(1, 4))
    log = OUT / "crew_log.txt"
    if log.exists():
        log_lines = [l[:150] for l in log.read_text(encoding="utf-8").splitlines()
                     if l.startswith("=====") or "status=" in l or l.startswith("20")]
        story.append(Paragraph("<b>Extract of outputs/crew_log.txt</b> (output_log_file):", body))
        story.append(Preformatted("\n".join(log_lines[:14]), mono))

    story.append(Paragraph("6. Comparison of the two processes", h2))
    comp_md = (OUT / "comparison.md").read_text(encoding="utf-8")
    comp_rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in comp_md.splitlines()
                 if l.startswith("|") and not set(l) <= set("|-: ")]
    story.append(table(comp_rows, [6 * cm, 4.5 * cm, 4.5 * cm]))
    story.append(Spacer(1, 4))
    story.append(Paragraph(esc(comparison), body))
    story.append(Paragraph("7. Learnings", h2))
    for point in LEARNINGS:
        story.append(Paragraph("&bull; " + esc(point), body))

    def footer(canvas, doc):
        canvas.setFont("Helvetica", 7.5)
        canvas.drawString(1.6 * cm, 1.0 * cm, f"Lab 6 | {STUDENT['name']} | {STUDENT['reg']} | "
                                              f"generated {datetime.now():%Y-%m-%d %H:%M}")
        canvas.drawRightString(A4[0] - 1.6 * cm, 1.0 * cm, f"page {doc.page}")

    doc = SimpleDocTemplate(str(REPORT), pagesize=A4, leftMargin=1.6 * cm, rightMargin=1.6 * cm,
                            topMargin=1.4 * cm, bottomMargin=1.6 * cm, title="Lab 6 report", author=STUDENT["name"])
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return doc.page


LEARNINGS = [
    "Role, goal and backstory really change the answers: the same model writes like a recruiter, a counsellor "
    "or a trainer depending on the agent definition.",
    "context=[...] is how CrewAI passes work between agents. Without it the Study Plan Coach would not know "
    "Riya's gaps and would write a generic plan.",
    "Sequential = fixed order, fewer LLM calls, predictable. Hierarchical = a manager chooses the worker and "
    "checks the result: more flexible, but slower, more expensive and dependent on the manager model.",
    "Observability shows what each agent did and what it cost. Counting tokens per agent showed that CrewAI's "
    "usage_metrics counts the manager twice and adds a shared LLM object once per agent, so every agent got its "
    "own LLM object.",
    "Free-tier limits are part of the design: max_rpm, automatic retries and a pause between runs kept the crew "
    "under the Groq limits.",
]


# ---------------------------------------------------------------- the submission ZIP
def build_zip() -> list[str]:
    files = ["lab6_crew.py", "llm_setup.py", "make_report.py", "requirements.txt", "README.md",
             ".env.example", "data/job_post.txt", "data/riya_profile.txt", "Lab6_Report.pdf",
             "my_comparison.txt"]
    files += [str(p.relative_to(HERE)) for p in sorted(OUT.glob("*")) if p.is_file()]
    files += [str(p.relative_to(HERE)) for p in sorted(SHOTS.glob("*")) if p.is_file()]
    added = []
    with zipfile.ZipFile(ZIP_NAME, "w", zipfile.ZIP_DEFLATED) as z:
        for name in files:
            path = HERE / name
            if path.exists() and path.name != ".env":
                z.write(path, f"24215202_AdityaRam_Lab6/{name}")
                added.append(name)
    return added


def main() -> int:
    OUT.mkdir(exist_ok=True)
    seq, hier = load_run("sequential"), load_run("hierarchical")
    if not seq and not hier:
        print("No run results yet. Run: python lab6_crew.py   (then this script again)")
        return 1
    seq_plan, hier_plan = check_plan(OUT / "riya_plan.md"), check_plan(OUT / "riya_plan_hierarchical.md")
    if not MY_COMPARISON.exists() or "--new-draft" in sys.argv:
        MY_COMPARISON.write_text(comparison_text(seq, hier, seq_plan, hier_plan) + "\n", encoding="utf-8")
        print(f"Drafted comparison saved to {MY_COMPARISON.name}: edit it into your own words, then run again.")
    text = MY_COMPARISON.read_text(encoding="utf-8").strip()
    print(write_comparison_md(seq, hier, seq_plan, hier_plan, text))
    words = len(text.split())
    print(f"Comparison: {words} words" + ("" if 150 <= words <= 200 else "  <-- the lab asks for 150-200 words"))
    if "✏️" in text:
        print("Reminder: my_comparison.txt still has a ✏️ part to write yourself.")
    pages = build_pdf(seq, hier, seq_plan, hier_plan, text)
    print(f"Report: {REPORT.name} ({pages} pages)")
    if "--no-zip" not in sys.argv:
        added = build_zip()
        print(f"Submission ZIP: {ZIP_NAME.name} ({len(added)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
