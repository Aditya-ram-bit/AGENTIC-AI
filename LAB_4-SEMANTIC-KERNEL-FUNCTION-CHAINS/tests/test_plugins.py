"""Each function on its own (individual execution), with valid, missing, incorrect and unexpected inputs."""
import re

import pandas as pd
import pytest

from conftest import TEST_INPUTS
from plugins import BUILTIN_DATASETS, EDAInputError

STUDENT_RULES = BUILTIN_DATASETS["students_messy"]["valid_ranges"]


# ---------------------------------------------------------------- 1. DataLoader
@pytest.mark.parametrize("name, shape", [("penguins", (344, 7)), ("students_messy", (154, 10)),
                                         ("lab3_movies", (9742, 7))])
def test_load_builtin_datasets(p, name, shape):
    df = p["DataLoader"].load_dataset(name)
    assert df.shape == shape and df.attrs["dataset_name"] == name


def test_load_detects_semicolon_delimiter(p):
    df = p["DataLoader"].load_dataset(str(TEST_INPUTS / "semicolon_separated.csv"))
    assert list(df.columns) == ["city", "temperature", "humidity"] and len(df) == 5


@pytest.mark.parametrize("file, message", [
    ("empty.csv", "empty (0 bytes)"), ("header_only.csv", "no data rows"), ("one_row.csv", "at least 2 rows"),
    ("ragged_rows.csv", "same number of values"), ("notes.txt", "not a supported file type"),
    ("does_not_exist.csv", "File not found")])
def test_load_rejects_bad_files(p, file, message):
    with pytest.raises(EDAInputError, match=re.escape(message)):
        p["DataLoader"].load_dataset(str(TEST_INPUTS / file))


def test_load_rejects_empty_source_and_folders(p):
    with pytest.raises(EDAInputError, match="No dataset given"):
        p["DataLoader"].load_dataset("  ")
    with pytest.raises(EDAInputError, match="is a folder"):
        p["DataLoader"].load_dataset(str(TEST_INPUTS))


# ---------------------------------------------------------------- 2. DataProfiler
def test_profile_finds_the_planted_problems(p):
    profile = p["DataProfiler"].profile_dataset(p["DataLoader"].load_dataset("students_messy"))
    types = {c: d["type"] for c, d in profile["columns_detail"].items()}
    assert types["student_id"] == "identifier" and types["batch"] == "constant"
    assert types["ml_marks"] == "numeric_as_text" and types["semester"] == "categorical"
    assert types["assignment_submitted"] == "boolean"
    assert profile["duplicate_rows"] == 4
    assert profile["columns_detail"]["ml_marks"]["non_numeric_values"] == ["absent"]
    assert "cs" in profile["columns_detail"]["department"]["inconsistent_labels"]
    assert profile["quality_score"] < 90


def test_profile_of_clean_data_scores_high(p):
    profile = p["DataProfiler"].profile_dataset(p["DataLoader"].load_dataset("penguins"))
    assert profile["quality_score"] >= 95 and profile["missing_cells"] == 19 and not profile["problems"]


def test_profile_rejects_wrong_input(p):
    with pytest.raises(EDAInputError, match="must be a pandas DataFrame"):
        p["DataProfiler"].profile_dataset("penguins")
    with pytest.raises(EDAInputError, match="no rows"):
        p["DataProfiler"].profile_dataset(pd.DataFrame())


# ---------------------------------------------------------------- 3. DataCleaner
@pytest.fixture(scope="module")
def messy(p):
    raw = p["DataLoader"].load_dataset("students_messy")
    return raw, p["DataProfiler"].profile_dataset(raw)


def test_clean_fixes_everything(p, messy):
    raw, profile = messy
    out = p["DataCleaner"].clean_dataset(raw, profile, valid_ranges=STUDENT_RULES)
    df = out["data"]
    assert len(df) == 150 and "batch" not in df and out["missing_after"] == 0
    assert set(df["department"]) == {"CS", "Data Science", "Mathematics"}
    assert set(df["assignment_submitted"]) == {"Yes", "No"}
    assert df["python_marks"].between(0, 100).all() and df["statistics_marks"].between(0, 100).all()
    assert pd.api.types.is_numeric_dtype(df["ml_marks"])
    steps = [e["step"] for e in out["log"]]
    assert steps.index("duplicates") < steps.index("valid ranges") < steps.index("missing values")


def test_clean_does_not_change_the_input(p, messy):
    raw, profile = messy
    before = raw.copy()
    p["DataCleaner"].clean_dataset(raw, profile)
    assert raw.equals(before)


@pytest.mark.parametrize("action, rows", [("flag", 150), ("cap", 150), ("remove", 146)])
def test_outlier_actions(p, messy, action, rows):
    raw, profile = messy
    out = p["DataCleaner"].clean_dataset(raw, profile, outlier_action=action, valid_ranges=STUDENT_RULES)
    assert len(out["data"]) == rows
    if action == "cap":
        fence = out["outliers"]["study_hours_week"]["upper_fence"]
        assert out["data"]["study_hours_week"].max() <= fence + 1e-9


def test_missing_strategy_drop(p, messy):
    raw, profile = messy
    out = p["DataCleaner"].clean_dataset(raw, profile, missing_strategy="drop", valid_ranges=STUDENT_RULES)
    assert out["missing_after"] == 0 and len(out["data"]) < 150


@pytest.mark.parametrize("options, message", [
    ({"missing_strategy": "guess"}, "missing_strategy must be one of"),
    ({"outlier_action": "delete"}, "outlier_action must be one of"),
    ({"drop_threshold": 1.5}, "drop_threshold must be a number between 0 and 1"),
    ({"valid_ranges": {"python_marks": [100, 0]}}, "min < max"),
    ({"valid_ranges": "0-100"}, "must be a dict")])
def test_clean_rejects_bad_options(p, messy, options, message):
    raw, profile = messy
    with pytest.raises(EDAInputError, match=message):
        p["DataCleaner"].clean_dataset(raw, profile, **options)


def test_clean_rejects_a_profile_of_other_data(p, messy):
    raw, profile = messy
    with pytest.raises(EDAInputError, match="does not belong to this data"):
        p["DataCleaner"].clean_dataset(p["DataLoader"].load_dataset("penguins"), profile)


def test_clean_drops_an_empty_column(p):
    raw = p["DataLoader"].load_dataset(str(TEST_INPUTS / "all_missing_column.csv"))
    out = p["DataCleaner"].clean_dataset(raw, p["DataProfiler"].profile_dataset(raw))
    assert list(out["data"].columns) == ["score"]


# ---------------------------------------------------------------- 4-5. Statistics and insights
@pytest.fixture(scope="module")
def penguins(p):
    raw = p["DataLoader"].load_dataset("penguins")
    profile = p["DataProfiler"].profile_dataset(raw)
    cleaned = p["DataCleaner"].clean_dataset(raw, profile)
    stats = p["StatisticsAnalyzer"].compute_statistics(cleaned["data"], cleaned["column_types"])
    return profile, cleaned, stats


def test_statistics_on_penguins(penguins):
    _, _, stats = penguins
    top = stats["correlations"]["pairs"][0]
    assert {top["a"], top["b"]} == {"flipper_length_mm", "body_mass_g"} and top["r"] > 0.85
    best = stats["group_differences"][0]
    assert best["group_by"] == "species" and best["significant"] and best["eta_squared"] > 0.6
    assert stats["numeric"]["body_mass_g"]["count"] == 344


def test_insights_mention_the_key_findings(p, penguins):
    profile, cleaned, stats = penguins
    insights = p["InsightGenerator"].generate_insights(profile, cleaned, stats)
    text = insights["text"]
    assert "flipper_length_mm" in text and "species" in text and insights["recommendations"]
    assert insights["insights"][0]["importance"] == 3


def test_insights_for_text_only_data(p):
    raw = p["DataLoader"].load_dataset(str(TEST_INPUTS / "text_only.csv"))
    profile = p["DataProfiler"].profile_dataset(raw)
    cleaned = p["DataCleaner"].clean_dataset(raw, profile)
    stats = p["StatisticsAnalyzer"].compute_statistics(cleaned["data"], cleaned["column_types"])
    insights = p["InsightGenerator"].generate_insights(profile, cleaned, stats)
    assert "free text" in insights["text"] and "ready for modelling" not in insights["text"]


def test_insights_reject_wrong_inputs(p, penguins):
    profile, cleaned, stats = penguins
    with pytest.raises(EDAInputError, match="'statistics' must be the dict"):
        p["InsightGenerator"].generate_insights(profile, cleaned, "stats")


# ---------------------------------------------------------------- 6. ReportBuilder
def test_report_files(p, penguins, tmp_path):
    profile, cleaned, stats = penguins
    insights = p["InsightGenerator"].generate_insights(profile, cleaned, stats)
    report = p["ReportBuilder"].build_report(profile, cleaned, stats, insights, str(tmp_path / "r"))
    html = (tmp_path / "r" / "report.html").read_text(encoding="utf-8")
    assert len(report["charts"]) == 5 and "data:image/png;base64," in html
    assert "Key insights" in (tmp_path / "r" / "report.md").read_text(encoding="utf-8")
