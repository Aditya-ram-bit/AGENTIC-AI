"""Offline tests for Lab 10 (no API key): python -m pytest -v"""
import json
from types import SimpleNamespace

import pytest

import lab10_prompts as lab


def quiz(n=5, opts=4, answer_from_options=True, fences=False, difficulty="easy"):
    qs = []
    for i in range(n):
        o = [f"Option {i}{c}" for c in "ABCD"[:opts]]
        qs.append({"question": f"Q{i}?", "options": o, "answer": o[1] if answer_from_options else "Something else",
                   "explanation": "Because.", "difficulty": difficulty})
    text = json.dumps({"topic": "t", "questions": qs})
    return f"```json\n{text}\n```" if fences else text


@pytest.fixture
def tmp_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(lab, "OUTPUTS", tmp_path)
    monkeypatch.setattr(lab, "HUMAN", tmp_path / "human_scores.csv")
    monkeypatch.setattr(lab, "JUDGE", tmp_path / "judge_scores.csv")
    monkeypatch.setattr(lab, "RESULTS", tmp_path / "results.csv")
    return tmp_path


class FakeClient:
    """Returns a perfect quiz for v3-v5, fenced JSON for v2, plain text for v1; judge answers JSON."""

    def __init__(self):
        self.calls = []
        self.chat = self
        self.completions = self

    def create(self, model, temperature, messages):
        p = messages[0]["content"]
        self.calls.append((temperature, p))
        if "QUIZ OUTPUT TO SCORE" in p:
            text = json.dumps({c: {"score": 4, "reason": "ok"} for c in lab.CRITERIA})
        elif "Before you reply, check" in p or "Output format" in p:
            text = quiz()
        elif "university examiner" in p:
            text = quiz(fences=True)
        else:
            text = "1. What is a behavior tree? a) ... b) ..."
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


def test_five_prompt_versions_each_add_one_technique():
    texts = [lab.build_prompt(v, "RAG") for v in lab.VERSIONS]
    assert all("RAG" in t for t in texts)
    assert texts[0].count("\n") == 0                      # v1 is one plain sentence
    assert "examiner" in texts[1] and "examiner" not in texts[0]
    assert "JSON" in texts[2] and "JSON" not in texts[1]
    assert "example question" in texts[3] and "example question" not in texts[2]
    assert "check your quiz" in texts[4] and "check your quiz" not in texts[3]
    for a, b in zip(texts, texts[1:]):
        assert len(b) > len(a)


def test_rubric_has_5_criteria_with_levels_1_3_5():
    assert len(lab.RUBRIC) == 5
    for c in lab.RUBRIC.values():
        assert {"name", "1", "3", "5"} <= set(c)


@pytest.mark.parametrize("text,expected", [
    (quiz(), True),
    (quiz(fences=True), True),                 # valid after removing fences, but not strict
    (quiz(n=4), False),
    (quiz(opts=3), False),
    (quiz(answer_from_options=False), False),
    ("not json at all", False),
])
def test_auto_checks(text, expected):
    assert lab.check_output(text)["pass"] is expected


def test_strict_json_and_letter_answers():
    assert lab.check_output(quiz())["valid_json_strict"] is True
    assert lab.check_output(quiz(fences=True))["valid_json_strict"] is False
    q = json.loads(quiz())
    for item in q["questions"]:
        item["answer"] = "B"
    assert lab.check_output(json.dumps(q))["one_answer_matches"] is True
    q["questions"][0]["options"][2] = q["questions"][0]["options"][1]      # duplicate option -> two correct
    assert lab.check_output(json.dumps(q))["one_answer_matches"] is False
    assert lab.check_output(quiz(difficulty="super hard"))["all_fields"] is False


def test_run_makes_75_outputs_at_temperature_07_and_resumes(tmp_paths):
    client = FakeClient()
    lab.run_all(client, pause=0, results=lab.RESULTS)
    rows = lab.read_csv(lab.RESULTS)
    assert len(rows) == 75 and {t for t, _ in client.calls} == {0.7}
    assert {r["version"] for r in rows} == set(lab.VERSIONS) and {r["run"] for r in rows} == {"1", "2", "3"}
    lab.run_all(client, pause=0, results=lab.RESULTS)                       # nothing left to do
    assert len(client.calls) == 75


def test_checks_pass_rates_by_version(tmp_paths):
    lab.run_all(FakeClient(), pause=0, results=lab.RESULTS)
    out = lab.check_all(lab.RESULTS)
    rate = {v: sum(int(o["pass"]) for o in out if o["version"] == v) / 15 for v in lab.VERSIONS}
    assert rate["v1"] == 0 and rate["v2"] == 1 and rate["v5"] == 1


def test_judge_parsing():
    good = json.dumps({c: {"score": 3, "reason": "r"} for c in lab.CRITERIA})
    assert lab.parse_judge(good)["format"] == 3
    assert lab.parse_judge("```json\n" + good + "\n```")["clarity"] == 3
    bad = json.dumps({c: {"score": 9, "reason": "r"} for c in lab.CRITERIA})
    assert lab.parse_judge(bad) is None and lab.parse_judge("no") is None


def test_judge_prompt_contains_rubric_and_output():
    p = lab.judge_prompt("RAG", '{"questions": []}')
    assert "Correctness" in p and "1 =" in p and '{"questions": []}' in p and "RAG" in p


def test_judge_compare_and_report(tmp_paths):
    client = FakeClient()
    lab.run_all(client, pause=0, results=lab.RESULTS)
    lab.check_all(lab.RESULTS)
    lab.judge_all(client, pause=0)
    assert len(lab.read_csv(lab.JUDGE)) == 25 and {t for t, _ in client.calls[75:]} == {0}
    # fake human scores: 2 everywhere for v1, 4 elsewhere
    for r in lab.sample_25():
        s = 2 if r["version"] == "v1" else 4
        lab.append_csv(lab.HUMAN, {"version": r["version"], "topic": r["topic"],
                                   **{c: s for c in lab.CRITERIA}, "notes": ""}, lab.SCORE_FIELDS)
    lab.compare()
    md = (tmp_paths / "human_vs_judge.md").read_text()
    assert "5 of 25 outputs" in md                           # v1: human 2 vs judge 4 on every topic
    table = lab.report()
    assert (tmp_paths / "chart.png").stat().st_size > 5000
    assert table[0]["human"] == 2 and table[1]["judge"] == 4 and table[0]["consistency"] == 1


def test_no_key_in_code():
    for f in lab.HERE.glob("*.py"):
        assert "AIza" not in f.read_text(encoding="utf-8")
