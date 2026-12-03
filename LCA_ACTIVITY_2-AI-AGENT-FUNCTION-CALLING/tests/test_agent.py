"""
Offline tests for the Student Performance Agent (no API key, no internet, no cost).
A fake OpenAI-compatible server (tests/fake_llm.py) plays the LLM, so the real
`openai` library, the function-calling loop and Semantic Kernel are all exercised.
Run:  python -m pytest -v
"""

import asyncio
import json
import os
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
sys.path.insert(0, HERE)

import student_agent as sa  # noqa: E402
import run_tests as rt  # noqa: E402
from fake_llm import start_server  # noqa: E402

SAMPLE = [{"subject": "Python", "score": 85}, {"subject": "Statistics", "score": 65},
          {"subject": "Machine Learning", "score": 90}]


@pytest.fixture()
def fake(monkeypatch):
    server = start_server()
    url = f"http://127.0.0.1:{server.server_port}/v1"
    monkeypatch.setitem(sa.PROVIDER_SETTINGS["groq"], "base_url", url)
    monkeypatch.setitem(sa.PROVIDER_SETTINGS["groq"], "min_interval", 0.0)
    yield server
    server.shutdown()


def make_agent(model=None, key="gsk_test_key_123"):
    client = sa.create_client(key, "groq")
    return sa.StudentPerformanceAgent(client, "groq", model, sleep_fn=lambda s: None)


# ---------------------------------------------------------------- native functions
def test_native_functions_match_the_assignment_sample():
    assert sa.calculate_mean(SAMPLE) == {"average_marks": 80, "number_of_subjects": 3}
    weak = sa.identify_weak_subject(SAMPLE)
    assert weak["weakest_subject"] == "Statistics" and weak["lowest_marks"] == 65
    assert sa.calculate_percentage(SAMPLE)["percentage"] == 80


def test_percentage_with_other_maximum_and_dict_input():
    result = sa.calculate_percentage({"Python": 42, "Statistics": 38}, max_marks_per_subject=50)
    assert result == {"total_obtained": 80, "total_maximum": 100, "percentage": 80}


def test_tie_for_weakest_subject():
    result = sa.identify_weak_subject({"A": 60, "B": 60, "C": 90})
    assert result["weakest_subject"] == "A, B" and result["tie"] is True


@pytest.mark.parametrize("marks, message", [
    ([], "No marks"),
    ([{"subject": "Python", "score": 120}], "between 0 and 100"),
    ([{"subject": "Python", "score": -5}], "between 0 and 100"),
    ([{"subject": "Python", "score": "abc"}], "not a number"),
    ([{"subject": "", "score": 50}], "empty"),
    ([{"subject": "Python", "score": 50}, {"subject": "python", "score": 60}], "more than once"),
    ("85, 65", "list"),
])
def test_validation_rejects_bad_marks(marks, message):
    with pytest.raises(sa.MarksError, match=message):
        sa.calculate_mean(marks)


def test_execute_tool_never_crashes():
    assert "Unknown function" in sa.execute_tool("delete_files", "{}")["error"]
    assert "not valid JSON" in sa.execute_tool("calculate_mean", "{oops")["error"]
    assert "Wrong arguments" in sa.execute_tool("calculate_mean", '{"scores": []}')["error"]
    assert "between 0 and 100" in sa.execute_tool(
        "calculate_mean", json.dumps({"marks": [{"subject": "X", "score": 150}]}))["error"]


def test_every_schema_matches_a_python_function():
    names = [t["function"]["name"] for t in sa.TOOLS]
    assert names == list(sa.FUNCTIONS)
    for tool in sa.TOOLS:
        params = tool["function"]["parameters"]
        assert params["type"] == "object" and "marks" in params["required"]


# ---------------------------------------------------------------- function calling (fake LLM)
def test_single_function_query(fake):
    result = make_agent().run(rt.SCENARIOS[0]["query"])
    assert result.functions_used == ["calculate_mean"]
    assert result.tool_calls[0].result["average_marks"] == 80
    assert "80" in result.answer


def test_multiple_functions_query_sends_results_back(fake):
    result = make_agent().run(rt.SCENARIOS[1]["query"])
    assert result.functions_used == ["calculate_mean", "identify_weak_subject"]
    second_request = fake.requests[-1]["messages"]
    tool_messages = [m for m in second_request if m["role"] == "tool"]
    assert len(tool_messages) == 2 and "Statistics" in tool_messages[1]["content"]
    assert "Statistics" in result.answer


def test_invalid_numbers_are_rejected_by_python_validation(fake):
    result = make_agent().run(rt.SCENARIOS[2]["query"])
    assert "error" in result.tool_calls[0].result
    assert "between 0 and 100" in result.answer


def test_missing_information_and_off_topic_call_no_function(fake):
    agent = make_agent()
    assert agent.run(rt.SCENARIOS[3]["query"]).functions_used == []
    assert agent.run(rt.SCENARIOS[4]["query"]).functions_used == []


def test_all_scenarios_pass_with_the_fake_llm(fake):
    rows = rt.run_scenarios(make_agent())
    assert [r["passed"] for r in rows] == [True] * len(rt.SCENARIOS)


def test_empty_and_too_long_input_make_no_api_call(fake):
    agent = make_agent()
    assert agent.run("   ").error == "empty input"
    assert agent.run("x" * 5000).error == "input too long"
    assert fake.requests == []


# ---------------------------------------------------------------- exception handling
def test_invalid_key_gives_clear_message(fake):
    result = make_agent(key="gsk_invalid_key_xyz").run(rt.SCENARIOS[0]["query"])
    assert "Authentication failed" in result.answer


def test_missing_model_and_busy_server(fake):
    assert "not found" in make_agent("model-missing").run(rt.SCENARIOS[0]["query"]).answer
    busy = make_agent("model-busy").run(rt.SCENARIOS[0]["query"])
    assert "failed after 3 attempts" in busy.answer and "overloaded" in busy.answer


def test_badly_formatted_tool_call_is_retried(fake):
    result = make_agent("model-badtool").run(rt.SCENARIOS[0]["query"])
    assert result.error is None and result.functions_used == ["calculate_mean"]


def test_busy_model_falls_back_to_backup(fake, monkeypatch):
    monkeypatch.setitem(sa.PROVIDER_SETTINGS["groq"], "backup_models", ["llama-3.1-8b-instant"])
    client = sa.create_client("gsk_test_key_123", "groq")
    # model-busy is offered but answers 503 -> falls back to the default model
    assert sa.find_working_model(client, "groq", "model-busy", sleep_fn=lambda s: None) == "qwen/qwen3.8-27b"


def test_provider_detection(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    assert sa.detect_provider("gsk_abc") == "groq"
    assert sa.detect_provider("sk-abc") == "openai"
    assert sa.detect_provider("AIzaabc") == "gemini"


# ---------------------------------------------------------------- report
def test_report_is_written(fake, tmp_path, monkeypatch):
    monkeypatch.setattr(rt, "RESULTS_DIR", tmp_path)
    rows = rt.run_scenarios(make_agent())
    meta = {"run_time": "now", "provider": "groq", "model": "fake", "tokens": 1}
    report = rt.build_report(rows, meta, None)
    assert "Scenarios passed:** 6/6" in report and "`calculate_mean`" in report
    rt.save(rows, meta, None, report)
    assert (tmp_path / "agent_results.json").exists()


# ---------------------------------------------------------------- Semantic Kernel
def test_semantic_kernel_native_functions_without_key():
    import sk_integration as ski
    kernel = ski.build_kernel()
    assert list(kernel.plugins) == ["StudentPerformance"]
    result = asyncio.run(ski.generate_report(kernel, ski.SAMPLE_MARKS))
    assert result["native"]["calculate_mean"]["average_marks"] == 80
    assert "Weakest subject: Statistics (65 marks)" in result["report"]
    assert "skipped" in result["interpretation"]


def test_semantic_kernel_rejects_invalid_marks():
    import sk_integration as ski
    result = asyncio.run(ski.generate_report(ski.build_kernel(), "Python: 120, Statistics: 65"))
    assert result["report"].startswith("⚠️") and result["interpretation"] is None


def test_semantic_function_runs_through_the_kernel(fake):
    import sk_integration as ski
    kernel = ski.build_kernel("gsk_test_key_123", "groq", "llama-3.3-70b-versatile")
    assert set(kernel.plugins) == {"StudentPerformance", "AcademicReport"}
    result = asyncio.run(ski.generate_report(kernel, ski.SAMPLE_MARKS))
    assert "Statistics is the weakest subject" in result["interpretation"]
    prompt_sent = fake.requests[-1]["messages"][-1]["content"]
    assert "Average marks: 80" in prompt_sent and "Statistics (65 marks)" in prompt_sent


# ---------------------------------------------------------------- model availability (real-run findings)
def test_decommissioned_model_gives_clear_message(fake):
    result = make_agent("model-retired").run(rt.SCENARIOS[0]["query"])
    assert "no longer available" in result.answer


def test_default_model_is_one_the_key_can_use(fake):
    client = sa.create_client("gsk_test_key_123", "groq")
    assert sa.find_working_model(client, "groq", sleep_fn=lambda s: None) == "qwen/qwen3.8-27b"


def test_models_not_offered_to_the_key_are_skipped(fake, capsys):
    client = sa.create_client("gsk_test_key_123", "groq")
    chosen = sa.find_working_model(client, "groq", "llama-3.3-70b-versatile", sleep_fn=lambda s: None)
    assert chosen == "qwen/qwen3.8-27b"
    assert "(skipped): llama-3.3-70b-versatile" in capsys.readouterr().out


def test_sk_parser_accepts_space_format_and_singular_subject():
    import sk_integration as ski
    assert ski.parse_marks_text("Maths 56") == [{"subject": "Maths", "score": "56"}]
    result = asyncio.run(ski.generate_report(ski.build_kernel(), "Maths: 56"))
    assert "(1 subject)" in result["report"]
