"""The Semantic Kernel service wrapper: kernel set-up, individual functions, chains, data flow, errors, AI step."""
import asyncio
import json

import pandas as pd
import pytest

from chains import CHAINS
from conftest import TEST_INPUTS
from plugins import EDAInputError
from service_wrapper import EDAServiceWrapper


def run(coro):
    return asyncio.run(coro)


def test_kernel_has_all_plugins_registered(wrapper):
    names = {f"{f['plugin']}.{f['function']}" for f in wrapper.list_functions()}
    assert {"DataLoader.load_dataset", "DataProfiler.profile_dataset", "DataCleaner.clean_dataset",
            "StatisticsAnalyzer.compute_statistics", "InsightGenerator.generate_insights",
            "ReportBuilder.build_report"} <= names
    assert all(f["kind"] == "native" for f in wrapper.list_functions())


def test_run_single_function_through_the_kernel(wrapper):
    df = run(wrapper.run_function("DataLoader", "load_dataset", source="penguins"))
    profile = run(wrapper.run_function("DataProfiler", "profile_dataset", data=df))
    assert isinstance(df, pd.DataFrame) and profile["rows"] == 344
    assert [c["function"] for c in wrapper.call_log] == ["DataLoader.load_dataset", "DataProfiler.profile_dataset"]


@pytest.mark.parametrize("plugin, function, args, message", [
    ("Nope", "x", {}, "Unknown plugin"), ("DataLoader", "nope", {}, "Unknown function"),
    ("DataProfiler", "profile_dataset", {}, "required but not provided"),
    ("DataProfiler", "profile_dataset", {"data": "text"}, "must be a pandas DataFrame")])
def test_run_function_errors(wrapper, plugin, function, args, message):
    with pytest.raises(EDAInputError, match=message):
        run(wrapper.run_function(plugin, function, **args))


@pytest.mark.parametrize("dataset", ["penguins", "students_messy", "lab3_movies"])
def test_full_chain_on_every_dataset(wrapper, dataset):
    result = run(wrapper.run_chain("full_eda", dataset))
    assert result.status == "completed" and len(result.steps) == 6
    assert all(s.status == "completed" for s in result.steps)
    assert (result.output_dir / "report.html").exists() and (result.output_dir / "chain_trace.md").exists()


def test_output_of_each_step_is_input_of_the_next(wrapper):
    seen = []
    result = run(wrapper.run_chain("full_eda", "students_messy", on_step=lambda rec, ch: seen.append(rec)))
    produced = {"source", "output_dir", "chain_name", "missing_strategy", "outlier_action", "valid_ranges"}
    for record in seen:
        for name in record.inputs.values():
            assert name.lstrip("?").split(".")[0] in produced | {"ai_summary"}   # only earlier outputs are used
        produced.add(record.output)
    ctx = result.context
    assert ctx["cleaned"]["rows_before"] == len(ctx["raw_data"]) == ctx["profile"]["rows"]
    assert ctx["statistics"]["numeric"]["python_marks"]["count"] == len(ctx["cleaned"]["data"])


def test_intermediate_results_are_saved(wrapper):
    result = run(wrapper.run_chain("full_eda", "penguins"))
    names = {p.name for p in result.output_dir.iterdir()}
    assert {"01_raw_data_preview.csv", "02_profile.json", "03_cleaned.csv", "04_statistics.json",
            "05_insights.json", "06_report.json", "trace.json"} <= names
    trace = json.loads((result.output_dir / "trace.json").read_text(encoding="utf-8"))
    assert trace["status"] == "completed" and len(trace["steps"]) == 6
    from plugins.common import LAB_DIR, relativize   # paths inside the lab folder are saved as relative paths
    assert relativize({"p": str(LAB_DIR / "outputs" / "x" / "report.html")}) == {"p": "outputs/x/report.html"}


def test_other_chains_reuse_the_same_functions(wrapper):
    clean = run(wrapper.run_chain("clean_data", "students_messy"))
    stats = run(wrapper.run_chain("quick_stats", "penguins"))
    assert clean.status == stats.status == "completed"
    assert len(clean.steps) == 3 and "report" not in stats.context and "insights" in stats.context


@pytest.mark.parametrize("source, step", [("empty.csv", 1), ("ragged_rows.csv", 1), ("notes.txt", 1)])
def test_chain_stops_at_the_failed_step(wrapper, source, step):
    result = run(wrapper.run_chain("full_eda", str(TEST_INPUTS / source)))
    assert result.status == "failed" and len(result.steps) == step
    assert result.steps[-1].status == "failed" and f"Step {step}" in result.error


def test_chain_with_bad_option_fails_at_the_cleaner(wrapper):
    result = run(wrapper.run_chain("full_eda", "penguins", outlier_action="delete"))
    assert result.status == "failed" and result.steps[-1].function == "DataCleaner.clean_dataset"
    assert [s.status for s in result.steps] == ["completed", "completed", "failed"]


def test_own_csv_without_rules_works(wrapper):
    """Regression test: valid_ranges=None used to fail inside Semantic Kernel's argument parsing."""
    result = run(wrapper.run_chain("full_eda", str(TEST_INPUTS / "numbers_as_text.csv")))
    assert result.status == "completed"


def test_unknown_chain(wrapper):
    with pytest.raises(EDAInputError, match="Unknown chain"):
        run(wrapper.run_chain("magic", "penguins"))


def test_ai_step_is_skipped_when_switched_off(wrapper):
    result = run(wrapper.run_chain("full_eda_ai", "penguins"))
    ai = [s for s in result.steps if s.function == "AIAnalyst.write_summary"][0]
    assert result.status == "completed_with_warnings" and ai.status == "skipped" and "--ai" in ai.error
    assert result.steps[-1].status == "completed"   # the report is still written


def test_ai_step_with_a_local_llm(tmp_path, monkeypatch):
    import fake_llm
    server, url = fake_llm.start()
    monkeypatch.setenv("LLM_BASE_URL", url)
    monkeypatch.setenv("LLM_MODEL", "fake-model")
    try:
        w = EDAServiceWrapper(output_root=tmp_path, enable_ai=True)
        assert any(f["kind"] == "semantic (LLM)" for f in w.list_functions())
        result = run(w.run_chain("full_eda_ai", "penguins"))
    finally:
        server.shutdown()
    assert result.status == "completed" and result.context["ai_summary"] == fake_llm.FAKE_SUMMARY
    assert "flipper_length_mm" in fake_llm.Handler.prompts[-1]          # the insights were sent to the model
    assert fake_llm.FAKE_SUMMARY in (result.output_dir / "report.html").read_text(encoding="utf-8")


def test_ai_step_when_ollama_is_not_running(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:9/v1")   # nothing listens on port 9
    w = EDAServiceWrapper(output_root=tmp_path, enable_ai=True)
    result = run(w.run_chain("full_eda_ai", "penguins"))
    ai = [s for s in result.steps if s.function == "AIAnalyst.write_summary"][0]
    assert ai.status == "skipped" and result.status == "completed_with_warnings"
    assert (result.output_dir / "report.html").exists()


def test_manual_execution_equals_chain(p, wrapper):
    raw = p["DataLoader"].load_dataset("penguins")
    profile = p["DataProfiler"].profile_dataset(raw)
    cleaned = p["DataCleaner"].clean_dataset(raw, profile)
    stats = p["StatisticsAnalyzer"].compute_statistics(cleaned["data"], cleaned["column_types"])
    insights = p["InsightGenerator"].generate_insights(profile, cleaned, stats)
    ctx = run(wrapper.run_chain("quick_stats", "penguins")).context
    assert cleaned["data"].equals(ctx["cleaned"]["data"])
    assert insights["text"] == ctx["insights"]["text"]


def test_chain_definitions_are_consistent():
    for chain in CHAINS.values():
        available = {"source", "output_dir", "chain_name", "missing_strategy", "outlier_action", "valid_ranges"}
        for step in chain.steps:
            for name in step.inputs.values():
                if not name.startswith("?"):
                    assert name.split(".")[0] in available, f"{chain.name}: {step.function} needs {name}"
            available.add(step.output)
