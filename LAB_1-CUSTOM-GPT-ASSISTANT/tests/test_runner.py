"""
Offline tests for run_gpt_tests.py (fake API client, no key, no cost).
Run:  python -m pytest -v
"""

import json
import os
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import run_gpt_tests as rt  # noqa: E402


class FakeClient:
    """Returns a StudyBuddy-style reply for normal calls and JSON scores for judge calls."""

    def __init__(self, fail_on=None):
        self.calls = []
        self.fail_on = fail_on
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, model, messages, temperature, response_format=None):
        self.calls.append(messages)
        if response_format:  # judge call
            content = json.dumps({"relevance": 5, "accuracy": 4, "persona": 5, "format": 9,
                                  "constraints": 4, "comment": "Clear and friendly."})
        else:
            user = messages[-1]["content"]
            if self.fail_on and self.fail_on in user:
                raise ValueError("simulated failure")
            content = f"## Answer\nReply to: {user}"
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
                               usage=SimpleNamespace(total_tokens=10))


def test_instructions_are_extracted_from_both_versions():
    v1 = rt.extract_instructions(rt.INSTRUCTION_FILES["v1"])
    v2 = rt.extract_instructions(rt.INSTRUCTION_FILES["v2"])
    assert v1.startswith("You are StudyBuddy")
    assert "# ROLE / PERSONA" in v2 and len(v2) > len(v1)


def test_system_prompt_contains_knowledge_file():
    prompt = rt.build_system_prompt("v2")
    assert "study_techniques_guide.md" in prompt
    assert "Active Recall" in prompt


def test_prompts_file_has_at_least_five_tests():
    tests = rt.load_test_prompts()
    assert len(tests) >= 5
    assert len({t["id"] for t in tests}) == len(tests)


def test_run_and_report_with_judge(tmp_path, monkeypatch):
    monkeypatch.setattr(rt, "RESULTS_DIR", tmp_path)
    tests = rt.load_test_prompts()[:2]
    client = FakeClient()
    results = rt.run_tests(client, "fake-model", ["v1", "v2"], tests)
    assert len(results) == 4
    # each prompt is a fresh conversation: system + user only
    assert all(len(c) in (1, 2) for c in client.calls)
    # judge scores are clamped to 1..5 (fake judge returned 9 for format)
    assert results[0]["scores"]["format"] == 5
    assert results[0]["scores"]["total"] == 23

    report = rt.build_report(results, "fake-model", ["v1", "v2"], True, "now")
    assert "| T1 | EXPLAIN |" in report
    assert "**46/50**" in report
    assert "> ## Answer" in report  # replies are quoted

    rt.save_outputs(results, report, tmp_path / "run_x")
    assert (tmp_path / "latest_report.md").exists()
    assert (tmp_path / "run_x" / "scores.csv").read_text().startswith("version,id")


def test_one_failed_prompt_does_not_stop_the_run():
    tests = rt.load_test_prompts()[:3]
    client = FakeClient(fail_on="Python lists")  # T3 fails
    results = rt.run_tests(client, "fake-model", ["v2"], tests, use_judge=False)
    assert [r["error"] is None for r in results] == [True, True, False]


def test_dry_run_needs_no_key(monkeypatch, capsys):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert rt.main(["--dry-run"]) == 0
    assert "Dry run OK" in capsys.readouterr().out


# ---------------------------------------------------------------- Gemini provider
def test_provider_detection(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    assert rt.detect_provider("sk-abc") == "openai"
    assert rt.detect_provider("AIzaSyExample") == "gemini"


def test_gemini_judge_without_json_mode_and_fenced_json(monkeypatch):
    seen = []

    def create(**kwargs):
        seen.append(kwargs)
        content = '```json\n{"relevance": 4, "accuracy": 4, "persona": 5, "format": 4, ' \
                  '"constraints": 5, "comment": "Good."}\n```'
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
                               usage=SimpleNamespace(total_tokens=3))

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    rt._last_call_time[0] = 0.0  # no recent call, so no waiting
    test = rt.load_test_prompts()[0]
    scores = rt.judge_reply(client, "gemini-test", test, "some reply", provider="gemini")
    assert scores["total"] == 22
    assert "response_format" not in seen[0]


def test_gemini_bad_key_stops_the_run(monkeypatch):
    import openai

    def create(**kwargs):
        err = openai.BadRequestError.__new__(openai.BadRequestError)
        Exception.__init__(err, "API key not valid")
        err.message = "API key not valid. Please pass a valid API key."
        raise err

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    with pytest.raises(rt.RunnerError):
        rt.call_model(client, "m", [{"role": "user", "content": "hi"}], 0.5,
                      provider="gemini", sleep_fn=lambda s: None)


def test_gemini_calls_are_spaced_out():
    waits = []
    rt._last_call_time[0] = 0.0
    client = FakeClient()
    for _ in range(2):
        rt.call_model(client, "m", [{"role": "user", "content": "hi"}], 0.5,
                      provider="gemini", sleep_fn=waits.append)
    assert waits and waits[-1] > 6


# ---------------------------------------------------------------- busy model fallback
def _server_error(message="The model is overloaded. Please try again later."):
    import openai
    err = openai.InternalServerError.__new__(openai.InternalServerError)
    Exception.__init__(err, message)
    err.message, err.status_code = message, 503
    return err


def test_busy_model_falls_back_to_another_flash_model():
    names = ["models/gemini-3.8-flash", "models/gemini-3.6-flash", "models/gemini-3.5-flash-lite",
             "models/gemini-embedding-2", "models/gemini-4-argon-pro"]
    used = []

    def create(model, messages, temperature, **kw):
        used.append(model)
        if model == "gemini-3.8-flash":
            raise _server_error()
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="ready"))],
                               usage=SimpleNamespace(total_tokens=1))

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)),
                             models=SimpleNamespace(list=lambda: [SimpleNamespace(id=n) for n in names]))
    assert rt.candidate_models(client, "gemini", "gemini-3.8-flash") == \
        ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"]
    chosen = rt.find_working_model(client, "gemini", "gemini-3.8-flash", "SYSTEM", sleep_fn=lambda s: None)
    assert chosen == "gemini-3.6-flash"
    assert used == ["gemini-3.8-flash", "gemini-3.6-flash"]


def test_server_error_message_is_shown_and_waits_longer():
    waits = []

    def create(**kw):
        raise _server_error()

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    with pytest.raises(RuntimeError, match="503: The model is overloaded"):
        rt.call_model(client, "m", [{"role": "user", "content": "x"}], 0.5,
                      provider="gemini", sleep_fn=waits.append)
    assert [w for w in waits if w >= 10] == [10, 20]


def test_bad_key_in_error_body_stops_the_run():
    import openai

    def create(**kwargs):
        err = openai.BadRequestError.__new__(openai.BadRequestError)
        Exception.__init__(err, "Error code: 400")
        err.message = "Error code: 400"
        err.body = [{"error": {"message": "API key not valid. Please pass a valid API key."}}]
        raise err

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    with pytest.raises(rt.RunnerError, match="Invalid API key"):
        rt.call_model(client, "m", [{"role": "user", "content": "hi"}], 0.5,
                      provider="gemini", sleep_fn=lambda s: None)
