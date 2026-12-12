"""Offline tests for make_report.py: comparison draft, PDF report and submission ZIP."""
import zipfile
from pathlib import Path

import pytest

import lab6_crew as L
import llm_setup
import make_report as R


@pytest.fixture
def finished_runs(groq_env, monkeypatch):
    """Both crews run against the fake server, then make_report works in the same temp folder."""
    new_llm, info = llm_setup.make_llm()
    inputs = L.read_inputs("job_post.txt", "riya_profile.txt")
    for process in ("sequential", "hierarchical"):
        L.run_crew(process, new_llm, info, inputs)
    for name, value in {"HERE": groq_env, "OUT": groq_env / "outputs", "SHOTS": groq_env / "screenshots",
                        "REPORT": groq_env / "Lab6_Report.pdf", "MY_COMPARISON": groq_env / "my_comparison.txt",
                        "ZIP_NAME": groq_env / "24215202_AdityaRam_Lab6.zip"}.items():
        monkeypatch.setattr(R, name, value)
    (groq_env / "screenshots").mkdir()
    (groq_env / "lab6_crew.py").write_text("# code", encoding="utf-8")
    (groq_env / ".env").write_text("GROQ_API_KEY=gsk_secret", encoding="utf-8")
    return groq_env


def test_plan_checks(tmp_path):
    plan = tmp_path / "p.md"
    plan.write_text("| Day 1 | x |\n| Day 2 | y |\n| Day 14 | z |\n## Mini project\n## Final checklist", encoding="utf-8")
    check = R.check_plan(plan)
    assert check["days"] == 3 and check["mini_project"] and check["checklist"]
    assert R.check_plan(tmp_path / "missing.md")["exists"] is False


def test_report_comparison_and_zip(finished_runs, monkeypatch):
    monkeypatch.setattr("sys.argv", ["make_report.py"])
    assert R.main() == 0
    draft = (finished_runs / "my_comparison.txt").read_text(encoding="utf-8")
    assert 150 <= len(draft.split()) <= 200
    assert "delegated 3 times" in draft and "Placement Officer" in draft
    comparison = (finished_runs / "outputs" / "comparison.md").read_text(encoding="utf-8")
    assert "| LLM calls (counted per agent) | 3 | 9 |" in comparison
    pdf = (finished_runs / "Lab6_Report.pdf").read_bytes()
    assert pdf.startswith(b"%PDF") and pdf.count(b"/Type /Page") >= 3
    with zipfile.ZipFile(finished_runs / "24215202_AdityaRam_Lab6.zip") as z:
        names = z.namelist()
    assert "24215202_AdityaRam_Lab6/outputs/riya_plan.md" in names
    assert "24215202_AdityaRam_Lab6/outputs/crew_log.txt" in names
    assert "24215202_AdityaRam_Lab6/Lab6_Report.pdf" in names
    assert not any(n.endswith(".env") for n in names)  # the key never goes into the ZIP


def test_your_own_comparison_is_kept(finished_runs, monkeypatch):
    mine = "My own words about the two runs. " * 20
    (finished_runs / "my_comparison.txt").write_text(mine, encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["make_report.py", "--no-zip"])
    assert R.main() == 0
    assert (finished_runs / "my_comparison.txt").read_text(encoding="utf-8") == mine
    assert "My own words" in (finished_runs / "outputs" / "comparison.md").read_text(encoding="utf-8")


def test_no_runs_yet(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "OUT", tmp_path / "outputs")
    assert R.main() == 1
