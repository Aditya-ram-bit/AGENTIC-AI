"""The forensic tools on their own (no LLM)."""
import json

import pytest

import forensic_tools as T


def j(text):
    return json.loads(text)


@pytest.mark.parametrize("case_id, verdict", [
    ("case_001", "AUTHENTIC MEDIA, MISLEADING CONTEXT"), ("case_002", "MANIPULATED / EDITED"),
    ("case_003", "AI-GENERATED"), ("case_004", "SYNTHETIC VOICE (DEEPFAKE AUDIO)")])
def test_evidence_score_gives_the_right_verdict(case_id, verdict):
    score = j(T.compute_evidence_score(case_id))
    assert score["verdict"] == verdict and 0 <= score["manipulation_risk_score"] <= 100


def test_metadata_finds_camera_date_and_ai_signature():
    old = j(T.extract_metadata("case_001"))["images"][0]
    assert old["camera"] == "Canon Canon EOS 1300D" and any(f.startswith("OLD_CAPTURE_DATE") for f in old["flags"])
    ai = j(T.extract_metadata("case_003"))["images"][0]
    assert any(f.startswith("AI_GENERATOR_SIGNATURE") for f in ai["flags"]) and ai["camera"] is None
    edited = j(T.extract_metadata("case_002"))["images"][0]
    assert any("Photoshop" in f for f in edited["flags"])


def test_ela_finds_the_pasted_shark_but_not_in_the_original():
    shark = j(T.error_level_analysis("case_002"))["results"][0]
    assert shark["localized_anomaly"] and shark["max_block_vs_median"] > 4
    x0, y0, x1, y1 = shark["hot_region_box_xyxy"]
    assert x0 <= 300 <= x1 and y0 <= 340 <= y1                    # the shark was pasted at (230-400, 300-390)
    assert not j(T.error_level_analysis("case_001"))["results"][0]["localized_anomaly"]


def test_ela_skips_png():
    assert "only works on JPEG" in j(T.error_level_analysis("case_003"))["results"][0]["skipped"]


def test_reverse_search_finds_older_copies():
    flood = j(T.reverse_image_search("case_001"))["results"][0]
    assert flood["earliest_known_copy"] == "2015-12-02" and flood["matches"][0]["match"] == "near-identical copy"
    shark = j(T.reverse_image_search("case_002"))["results"][0]
    assert shark["matches"][0]["match"] == "same scene with changes"
    assert j(T.reverse_image_search("case_003"))["results"][0]["matches"] == []


def test_audio_report():
    report = j(T.analyze_audio_video("case_004"))
    assert report["detector_report"]["synthetic_speech_probability"] == 0.91
    assert "urgent" in report["pressure_phrases_found"]
    assert "no audio or video" in j(T.analyze_audio_video("case_001"))["note"]


@pytest.mark.parametrize("bad", ["case_999", "", "../../etc", "drop table cases"])
def test_tools_return_errors_instead_of_crashing(bad):
    for tool in (T.get_case_file, T.extract_metadata, T.error_level_analysis, T.reverse_image_search,
                 T.compute_evidence_score):
        assert "error" in j(tool(bad))


def test_tool_signatures_are_visible_to_autogen():
    import inspect
    assert list(inspect.signature(T.error_level_analysis).parameters) == ["case_id"]


def test_custom_case_from_own_image(tmp_path, monkeypatch):
    monkeypatch.setattr(T, "CASES_DIR", tmp_path)
    monkeypatch.setattr(T, "ELA_DIR", tmp_path / "ela")
    case_id = T.create_custom_case(str(T.LAB_DIR / "data/cases/case_001/flood_street.jpg"), "My flood photo",
                                   "2026-12-08")
    assert case_id == "custom_flood_street"
    assert j(T.compute_evidence_score(case_id))["verdict"] == "AUTHENTIC MEDIA, MISLEADING CONTEXT"
    with pytest.raises(T.CaseError, match="Describe the claim"):
        T.create_custom_case(str(T.LAB_DIR / "data/cases/case_001/flood_street.jpg"), "")
    with pytest.raises(T.CaseError, match="not found"):
        T.create_custom_case("nope.jpg", "x")
