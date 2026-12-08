"""The multi-agent group chat, offline: scripted model replies drive the real AutoGen team and the real tools."""
import asyncio

import pytest

import squad
from llm_config import ConfigError, MODEL_INFO, PacedClient, detect_provider, resolve
from scripted import call, full_case_clients, replay, start_fake_server


def run(coro):
    return asyncio.run(coro)


def test_full_investigation_all_five_agents_collaborate():
    r = run(squad.investigate("Investigate case_001: is the flood photo from today?",
                              full_case_clients("case_001", "AUTHENTIC MEDIA, MISLEADING CONTEXT")))
    assert r.status == "completed" and "CASE CLOSED" in r.final_report
    assert r.speakers == ["case_coordinator", "forensic_analyst", "provenance_investigator",
                          "verification_reviewer", "lead_investigator"]
    tool_names = " ".join(e.content for e in r.log if e.kind == "tool_call")
    assert all(t in tool_names for t in ("get_case_file", "extract_metadata", "error_level_analysis",
                                         "reverse_image_search", "compute_evidence_score"))
    results = [e for e in r.log if e.kind == "tool_result" and "compute_evidence_score" in e.content]
    assert "MISLEADING CONTEXT" in results[0].content          # the real tool ran, not a scripted value


def test_review_loop_sends_work_back_and_refines():
    r = run(squad.investigate("Investigate case_002", full_case_clients("case_002", "MANIPULATED / EDITED",
                                                                        revise=True)))
    assert r.speakers == ["case_coordinator", "forensic_analyst", "provenance_investigator",
                          "verification_reviewer", "forensic_analyst", "verification_reviewer", "lead_investigator"]
    assert r.status == "completed"


def test_selector_rules():
    from autogen_agentchat.messages import TextMessage
    select = squad.make_selector(max_revisions=1)
    msg = lambda src, text: TextMessage(source=src, content=text)            # noqa: E731
    assert select([msg("user", "task")]) == "case_coordinator"
    assert select([msg("case_coordinator", "brief")]) == "forensic_analyst"
    assert select([msg("case_coordinator", "NEED MORE INFORMATION. CASE CLOSED")]) == "lead_investigator"
    assert select([msg("forensic_analyst", "x")]) == "provenance_investigator"
    review = msg("verification_reviewer", "REVISE: provenance_investigator - check the account")
    assert select([review]) == "provenance_investigator"
    assert select([review, msg("provenance_investigator", "done"), msg("verification_reviewer",
                   "REVISE: provenance_investigator - again")]) == "lead_investigator"   # revision limit reached
    assert select([msg("verification_reviewer", "APPROVED - fine")]) == "lead_investigator"


def test_incomplete_request_is_closed_by_the_coordinator():
    clients = full_case_clients("case_001", "x")
    clients["case_coordinator"] = replay("I need the case id or the media file to check. NEED MORE INFORMATION. CASE CLOSED")
    r = run(squad.investigate("Is this video fake?", clients))
    assert r.status == "completed" and r.speakers == ["case_coordinator"]
    assert "NEED MORE INFORMATION" in r.final_report


@pytest.mark.parametrize("request_text, reason", [
    ("", "empty"), ("   ", "empty"), ("x" * 2001, "limit"), ("check case_099", "does not exist")])
def test_invalid_requests_are_rejected_before_any_api_call(request_text, reason):
    r = run(squad.investigate(request_text, full_case_clients("case_001", "x")))
    assert r.status == "rejected" and reason in r.final_report and r.tokens == 0 and not r.speakers


def test_message_limit_stops_the_chat_and_still_gives_a_final_response():
    r = run(squad.investigate("Investigate case_004", full_case_clients("case_004", "SYNTHETIC VOICE"),
                              max_messages=3))
    assert r.status == "stopped_early" and "Maximum number of messages" in r.stop_reason
    assert r.final_report.startswith("AUTO-SUMMARY") and "SYNTHETIC VOICE" in r.final_report


def test_tool_error_reaches_the_agent_without_crashing():
    clients = full_case_clients("case_001", "AUTHENTIC MEDIA, MISLEADING CONTEXT")
    clients["forensic_analyst"] = replay(call(("extract_metadata", '{"case_id": "case_777"}')),
                                         "- The tool said the case does not exist. HANDOFF: next")
    r = run(squad.investigate("Investigate case_001", clients))
    errors = [e for e in r.log if e.kind == "tool_result" and "does not exist" in e.content]
    assert errors and r.status == "completed"


def test_api_errors_are_explained():
    server, url = start_fake_server()
    try:
        for model, words in (("deny", "API key was rejected"), ("busy", "rate limit")):
            client = PacedClient(model=model, api_key="test", base_url=url, model_info=MODEL_INFO, max_retries=0)
            r = run(squad.investigate("Investigate case_001", client))
            assert r.status == "failed" and words in r.error, r.error
            assert r.final_report.startswith("AUTO-SUMMARY")       # the user still gets a summary
    finally:
        server.shutdown()


def test_think_tags_are_removed():
    from autogen_core.models import UserMessage
    server, url = start_fake_server()
    try:
        client = PacedClient(model="think", api_key="test", base_url=url, model_info=MODEL_INFO, max_retries=0)
        result = run(client.create([UserMessage(content="hi", source="user")]))
        assert result.content == "Briefing done. HANDOFF: forensic_analyst"
    finally:
        server.shutdown()


def test_provider_detection_and_missing_key(monkeypatch, tmp_path):
    assert detect_provider("gsk_abc") == "groq" and detect_provider("sk-abc") == "openai"
    assert detect_provider("AIzaabc") == "gemini"
    for name in ("GROQ_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY", "LLM_PROVIDER"):
        monkeypatch.delenv(name, raising=False)
    import llm_config
    monkeypatch.setattr(llm_config, "LAB_DIR", tmp_path)               # no .env file
    with pytest.raises(ConfigError, match="No API key"):
        resolve(ask=False)
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    assert resolve(ask=False)["base_url"].startswith("http://localhost:11434")


def test_personas_have_distinct_roles_and_tools():
    assert len(squad.PERSONAS) == 5
    assert len({p["title"] for p in squad.PERSONAS.values()}) == 5
    assert squad.PERSONAS["lead_investigator"]["tools"] == []
    assert "CASE CLOSED" in squad.PERSONAS["lead_investigator"]["system_message"]


def test_log_file_is_written(tmp_path, monkeypatch):
    monkeypatch.setattr(squad, "LOG_DIR", tmp_path)
    r = run(squad.investigate("Investigate case_003", full_case_clients("case_003", "AI-GENERATED")))
    md = squad.save_log(r, "t").read_text(encoding="utf-8")
    assert "TOOL CALL" in md and "Final consolidated response" in md and (tmp_path / "t.json").exists()
