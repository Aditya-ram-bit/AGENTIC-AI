"""The Media Forensics & Deepfake Investigation Squad: 5 AutoGen agents in one group chat.

    user request -> Case Coordinator -> Forensic Analyst -> Provenance Investigator -> Verification Reviewer
                                              ^                     ^                         |
                                              +------- REVISE ------+-------------------------+
                                                                                              | APPROVED
                                                                                              v
                                                                      Lead Investigator -> final report, "CASE CLOSED"

Group chat: AutoGen SelectorGroupChat. The next speaker is chosen by `select_next_speaker` (plain Python rules,
so the order is predictable and no extra LLM call is spent on choosing). The conversation stops when an agent
writes "CASE CLOSED", or after max_messages, or after a timeout, whichever comes first.
"""
from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Sequence

from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.base import TaskResult
from autogen_agentchat.conditions import MaxMessageTermination, TextMentionTermination, TimeoutTermination
from autogen_agentchat.messages import (BaseAgentEvent, BaseChatMessage, TextMessage, ToolCallExecutionEvent,
                                        ToolCallRequestEvent, ToolCallSummaryMessage)
from autogen_agentchat.teams import SelectorGroupChat

import forensic_tools as T

LAB_DIR = Path(__file__).resolve().parent
LOG_DIR = LAB_DIR / "outputs" / "logs"
for noisy in ("autogen_core", "autogen_agentchat", "autogen_ext", "httpx"):
    logging.getLogger(noisy).setLevel(logging.ERROR)     # we print our own, clearer log
STOP_WORD = "CASE CLOSED"
MAX_REQUEST_CHARS = 2000

# ---------------------------------------------------------------------------- personas and instructions
PERSONAS = {
    "case_coordinator": {
        "title": "Case Coordinator",
        "description": "Receives the request, checks it is complete, loads the case file and briefs the team.",
        "tools": [T.list_cases, T.get_case_file],
        "system_message": f"""You are the CASE COORDINATOR of the Media Forensics & Deepfake Investigation Squad.
You speak first. Your job:
1. Find the case id in the request (format case_001 or custom_...). Call get_case_file with it.
   If the user only asks which cases exist, call list_cases.
2. If the request is not about checking whether media is real, or no valid case id / evidence is given, or the
   tool returns an error: say in 2-3 short lines what is missing and how to ask correctly, then write exactly
   "NEED MORE INFORMATION. {STOP_WORD}".
3. Otherwise brief the team in at most 80 words: the claim (what, where, when), the media type, and what the
   forensic analyst and the provenance investigator should check. End with "HANDOFF: forensic_analyst".
Never give a verdict yourself.""",
    },
    "forensic_analyst": {
        "title": "Media Forensic Analyst",
        "description": "Examines the media file itself: metadata, error level analysis, audio/video detector report.",
        "tools": [T.extract_metadata, T.error_level_analysis, T.analyze_audio_video],
        "system_message": """You are the MEDIA FORENSIC ANALYST. You examine the media file itself, not the story around it.
Use your tools: extract_metadata and error_level_analysis for images, analyze_audio_video for audio or video.
Report in at most 120 words as bullet points. Every bullet = a tool result (with its number or value) + what it
means. Say clearly what your tools could NOT check. Never invent findings; no final verdict.
If the reviewer asked you to revise, answer only the reviewer's request.
End with "HANDOFF: next".""",
    },
    "provenance_investigator": {
        "title": "Provenance & OSINT Investigator",
        "description": "Checks where the media came from: earlier copies, dates, the posting account, the context.",
        "tools": [T.reverse_image_search, T.get_case_file],
        "system_message": """You are the PROVENANCE & OSINT INVESTIGATOR. You check where the media came from and whether its story is true.
Use reverse_image_search (images) and get_case_file (claim, account, context).
Give a short timeline: earliest known copy (date, source) compared with the claimed date and place, and the
credibility signals of the posting account. At most 120 words, bullet points, every point backed by a tool
result. For audio cases, check the context (sender, timing) instead. No final verdict.
If the reviewer asked you to revise, answer only the reviewer's request.
End with "HANDOFF: next".""",
    },
    "verification_reviewer": {
        "title": "Verification Reviewer",
        "description": "The squad's skeptic: checks the evidence against an independent score and asks for fixes.",
        "tools": [T.compute_evidence_score],
        "system_message": """You are the VERIFICATION REVIEWER, the squad's skeptic. Nothing is published without your approval.
1. Call compute_evidence_score once: an independent, rule-based score computed by Python from the raw tool outputs.
2. Compare it with what the analysts wrote: claims without evidence, missed indicators, overconfidence,
   other explanations.
3. Decide, in at most 100 words:
   - something important missing or wrong -> write "REVISE: forensic_analyst - <one specific request>" or
     "REVISE: provenance_investigator - <one specific request>"
   - otherwise -> write "APPROVED - <one-line reason>" and give the score, verdict and confidence from the tool.
{strict_rule}""",
    },
    "lead_investigator": {
        "title": "Lead Investigator (report writer)",
        "description": "Writes the consolidated case report after the reviewer approves.",
        "tools": [],
        "system_message": f"""You are the LEAD INVESTIGATOR. You write the squad's final, consolidated case report.
Use only facts that the team reported. Use exactly this format:
CASE REPORT: <case id> - <title>
VERDICT: <one of: AUTHENTIC (no manipulation found) | AUTHENTIC MEDIA, MISLEADING CONTEXT | MANIPULATED / EDITED | AI-GENERATED | SYNTHETIC VOICE (DEEPFAKE AUDIO) | INCONCLUSIVE>
CONFIDENCE: <low | medium | high> (evidence score <n>/100)
KEY EVIDENCE: 3 to 5 bullets, each naming the agent or tool that found it
WHAT WE COULD NOT VERIFY: 1 or 2 bullets
RECOMMENDED ACTION: 2 or 3 bullets for the person who asked
PUBLIC NOTE: one sentence a fact-checker could post
At most 230 words. End with exactly "{STOP_WORD}".""",
    },
}
ORDER = list(PERSONAS)
STRICT_RULE = ("This case is high-stakes: in your FIRST review you must request at least one specific "
               "improvement (REVISE: ...). In later reviews, approve if the request was answered.")


# ---------------------------------------------------------------------------- speaker selection
def _spoken(messages: Sequence[BaseAgentEvent | BaseChatMessage]) -> list[BaseChatMessage]:
    """Only the chat messages written by the agents (not the user task, not inner tool events)."""
    return [m for m in messages if isinstance(m, BaseChatMessage) and m.source in PERSONAS]


def make_selector(max_revisions: int = 2) -> Callable:
    def select_next_speaker(messages: Sequence[BaseAgentEvent | BaseChatMessage]) -> str | None:
        said = _spoken(messages)
        if not said:
            return "case_coordinator"
        last = said[-1]
        text = last.to_text()
        reviews = sum(m.source == "verification_reviewer" for m in said)
        if last.source == "case_coordinator":
            return "lead_investigator" if STOP_WORD in text else "forensic_analyst"
        if last.source == "forensic_analyst":
            return "verification_reviewer" if reviews else "provenance_investigator"
        if last.source == "provenance_investigator":
            return "verification_reviewer"
        if last.source == "verification_reviewer":
            wanted = re.search(r"REVISE:?\s*\**\s*(forensic_analyst|provenance_investigator)", text)
            if wanted and "APPROVED" not in text.upper()[:20] and reviews <= max_revisions:
                return wanted.group(1)
            return "lead_investigator"
        return "lead_investigator"
    return select_next_speaker


# ---------------------------------------------------------------------------- building the team
def build_agents(model_clients, strict_review: bool = False) -> list[AssistantAgent]:
    """model_clients: one client for all agents, or {agent_name: client} (used by the offline tests)."""
    agents = []
    for name, p in PERSONAS.items():
        client = model_clients[name] if isinstance(model_clients, dict) else model_clients
        system = p["system_message"].replace("{strict_rule}", STRICT_RULE if strict_review else "")
        agents.append(AssistantAgent(name=name, description=p["description"], system_message=system,
                                     model_client=client, tools=p["tools"] or None,
                                     reflect_on_tool_use=bool(p["tools"]), max_tool_iterations=3))
    return agents


def build_team(model_clients, selector_client=None, strict_review=False, max_messages=16, timeout_seconds=300):
    agents = build_agents(model_clients, strict_review)
    termination = (TextMentionTermination(STOP_WORD, sources=["lead_investigator", "case_coordinator"])
                   | MaxMessageTermination(max_messages)
                   | TimeoutTermination(timeout_seconds))
    fallback = selector_client or (model_clients if not isinstance(model_clients, dict)
                                   else next(iter(model_clients.values())))
    return SelectorGroupChat(agents, model_client=fallback, termination_condition=termination,
                             selector_func=make_selector(), allow_repeated_speaker=True)


# ---------------------------------------------------------------------------- running and logging
@dataclass
class LogEntry:
    number: int
    time: str
    source: str
    kind: str          # task | message | tool_call | tool_result
    content: str
    tokens: int = 0


@dataclass
class InvestigationResult:
    request: str
    case_id: str | None
    status: str                      # completed | stopped_early | failed | rejected
    stop_reason: str | None
    final_report: str
    seconds: float
    provider: dict = field(default_factory=dict)
    log: list[LogEntry] = field(default_factory=list)
    error: str | None = None
    speakers: list[str] = field(default_factory=list)
    tokens: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


def validate_request(request: str) -> str | None:
    """Checks done BEFORE any API call. Returns the case id found, or raises ValueError."""
    if not request or not request.strip():
        raise ValueError("The request is empty. Example: 'Investigate case_002: is the shark photo real?'")
    if len(request) > MAX_REQUEST_CHARS:
        raise ValueError(f"The request is {len(request)} characters; the limit is {MAX_REQUEST_CHARS}.")
    found = re.findall(r"\b(case_\d+|custom_[a-z0-9_]+)\b", request.lower())
    for case_id in found:
        T.load_case(case_id)          # raises CaseError for an unknown case, before spending any tokens
    return found[0] if found else None


def explain_error(err: Exception) -> str:
    """Turn API errors (often wrapped by AutoGen) into one clear sentence."""
    chain, e = [], err
    while e is not None and len(chain) < 6:
        chain.append(e)
        e = e.__cause__ or e.__context__
    text = " | ".join(f"{type(x).__name__}: {x}" for x in chain)
    low = text.lower()
    if "authentication" in low or "invalid api key" in low or "401" in low:
        return "The API key was rejected (invalid or revoked). Create a new free key and put it in .env."
    if "ratelimit" in low or "rate limit" in low or "429" in low:
        return "The free-tier rate limit was reached. Wait one minute and try again (or use fewer test cases)."
    if "decommissioned" in low or "model_not_found" in low or "notfound" in low or "404" in low:
        return "The model is not available for this key. Run 'python investigate.py --list-models' and set GROQ_MODEL."
    if "connect" in low or "timeout" in low:
        return "Could not reach the LLM service (internet down, or Ollama not running)."
    return f"Unexpected error: {type(chain[-1]).__name__}: {chain[-1]}"


def _short(text: str, limit: int = 600) -> str:
    text = str(text).strip()
    return text if len(text) <= limit else text[:limit] + " ...[shortened]"


def fallback_report(case_id: str | None, log: list[LogEntry], stop_reason: str | None) -> str:
    """If the chat stopped before the lead investigator wrote the report, build a consolidated summary
    from what the agents said + the independent evidence score (so the user always gets an answer)."""
    lines = [f"AUTO-SUMMARY (the conversation stopped before the final report: {stop_reason})"]
    if case_id:
        try:
            score = json.loads(T.compute_evidence_score(case_id))
            lines.append(f"Independent evidence score: {score.get('manipulation_risk_score')}/100, "
                         f"verdict {score.get('verdict')}, confidence {score.get('confidence')}.")
        except Exception:  # noqa: BLE001
            pass
    for name in ORDER:
        said = [e for e in log if e.source == name and e.kind == "message"]
        if said:
            lines.append(f"- {PERSONAS[name]['title']}: {_short(said[-1].content, 300)}")
    lines.append("This summary is incomplete: run the case again with a higher max_messages for a full report.")
    return "\n".join(lines)


async def investigate(request: str, model_clients, *, provider_info: dict | None = None, strict_review=False,
                      max_messages=16, timeout_seconds=300, on_event: Callable[[LogEntry], None] | None = None,
                      selector_client=None) -> InvestigationResult:
    """Run one investigation. Never raises: problems become status 'rejected' (bad input) or 'failed' (API)."""
    start = time.monotonic()
    log: list[LogEntry] = []

    def record(source, kind, content, tokens=0):
        entry = LogEntry(len(log) + 1, datetime.now().strftime("%H:%M:%S"), source, kind, str(content), tokens)
        log.append(entry)
        if on_event:
            on_event(entry)

    try:
        case_id = validate_request(request)
    except (ValueError, T.CaseError) as err:
        record("system", "rejected", str(err))
        return InvestigationResult(request, None, "rejected", "input validation", f"REQUEST REJECTED: {err}",
                                   time.monotonic() - start, provider_info or {}, log, str(err))

    team = build_team(model_clients, selector_client, strict_review, max_messages, timeout_seconds)
    stop_reason, error = None, None
    try:
        async for item in team.run_stream(task=request):
            if isinstance(item, TaskResult):
                stop_reason = item.stop_reason
            elif isinstance(item, ToolCallRequestEvent):
                calls = ", ".join(f"{c.name}({c.arguments})" for c in item.content)
                record(item.source, "tool_call", calls, _tokens(item))
            elif isinstance(item, ToolCallExecutionEvent):
                for r in item.content:
                    record(item.source, "tool_result", f"{r.name} -> {_short(r.content, 700)}")
            elif isinstance(item, (TextMessage, ToolCallSummaryMessage)):
                record(item.source, "task" if item.source == "user" else "message", item.to_text(), _tokens(item))
    except Exception as err:  # noqa: BLE001 - any API or framework error ends the run politely
        error = explain_error(err)
        record("system", "error", error)

    said = [e for e in log if e.kind == "message"]
    report = next((e.content for e in reversed(said) if e.source == "lead_investigator"), "")
    closed_early = next((e.content for e in reversed(said)
                         if e.source == "case_coordinator" and STOP_WORD in e.content), "")
    if error:
        status = "failed"
        report = report or fallback_report(case_id, log, f"error: {error}")
    elif report and STOP_WORD in report:
        status = "completed"
    elif closed_early:
        status, report = "completed", closed_early
    else:
        status = "stopped_early"
        report = fallback_report(case_id, log, stop_reason)
    return InvestigationResult(request, case_id, status, stop_reason, report, round(time.monotonic() - start, 1),
                               provider_info or {}, log, error, [e.source for e in said],
                               sum(e.tokens for e in log))


def _tokens(item) -> int:
    usage = getattr(item, "models_usage", None)
    return (usage.prompt_tokens + usage.completion_tokens) if usage else 0


# ---------------------------------------------------------------------------- saving the log
def save_log(result: InvestigationResult, name: str) -> Path:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    (LOG_DIR / f"{name}.json").write_text(json.dumps(result.to_dict(), indent=1, ensure_ascii=False),
                                          encoding="utf-8")
    lines = [f"# Group chat log: {name}", "",
             f"- **Request:** {result.request}", f"- **Status:** {result.status} · **stop reason:** {result.stop_reason}",
             f"- **Provider:** {result.provider.get('provider')} · model `{result.provider.get('model')}`",
             f"- **Speaker order:** {' -> '.join(result.speakers) or '(none)'}",
             f"- **Time:** {result.seconds} s · **tokens:** {result.tokens:,}", "", "## Conversation", ""]
    icons = {"task": "USER TASK", "message": "MESSAGE", "tool_call": "TOOL CALL", "tool_result": "TOOL RESULT",
             "error": "ERROR", "rejected": "REJECTED"}
    for e in result.log:
        lines += [f"### {e.number}. [{e.time}] {e.source} · {icons.get(e.kind, e.kind)}"
                  + (f" · {e.tokens} tokens" if e.tokens else ""), "", "```text", e.content.strip(), "```", ""]
    lines += ["## Final consolidated response", "", "```text", result.final_report.strip(), "```", ""]
    path = LOG_DIR / f"{name}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
