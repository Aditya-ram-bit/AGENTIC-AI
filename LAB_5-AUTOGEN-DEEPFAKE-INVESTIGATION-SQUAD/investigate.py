"""Lab 5 - Media Forensics & Deepfake Investigation Squad (AutoGen multi-agent group chat).

    python investigate.py case_002                         investigate one case (live group chat)
    python investigate.py --request "Is case_001 really from today's flood?"
    python investigate.py --image my_photo.jpg --claim "Photo of today's protest"   your own image
    python investigate.py --list-cases | --list-models | --personas
    python investigate.py                                  menu: choose a case or type a request

Options: --provider groq|gemini|openai|ollama  --max-messages 16  --strict (reviewer must ask for a revision)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import datetime

import forensic_tools as T
import squad
from llm_config import ConfigError, PROVIDERS, create_client, resolve

KIND = {"task": "TASK", "message": "SAYS", "tool_call": "CALLS", "tool_result": "TOOL RESULT", "error": "ERROR",
        "rejected": "REJECTED"}


def print_event(e: squad.LogEntry):
    """Live view of the group chat: who speaks, which tools they call, what the tools return."""
    who = squad.PERSONAS.get(e.source, {}).get("title", e.source)
    text = e.content.strip()
    if e.kind == "tool_result":
        text = text[:260] + (" ..." if len(text) > 260 else "")
    if e.kind == "message":
        print(f"\n[{e.time}] {who.upper()} {KIND[e.kind]}:" + (f"   ({e.tokens} tokens)" if e.tokens else ""))
        print("   " + text.replace("\n", "\n   "))
    else:
        print(f"[{e.time}] {who} {KIND.get(e.kind, e.kind)}: {text}")


def default_request(case_id: str) -> str:
    case = T.load_case(case_id)
    return (f"Investigate {case_id}. Claim to verify: \"{case['claim']}\" "
            f"Is the media authentic, manipulated or AI-generated, and is the claim true?")


async def run(request: str, args) -> squad.InvestigationResult:
    try:
        client, info = create_client(args.provider)
    except ConfigError as err:
        print(f"\nSETUP PROBLEM: {err}")
        sys.exit(1)
    print(f"LLM: {info['provider']} / {info['model']} (key {info['key']})  |  max messages {args.max_messages}"
          f"{'  |  strict review' if args.strict else ''}")
    print("=" * 90 + f"\nREQUEST: {request}\n" + "=" * 90)
    result = await squad.investigate(request, client, provider_info=info, strict_review=args.strict,
                                     max_messages=args.max_messages, on_event=print_event)
    await client.close()
    print("\n" + "=" * 90 + f"\nFINAL CONSOLIDATED RESPONSE   (status: {result.status}; stop reason: "
          f"{result.stop_reason}; {result.seconds} s; {result.tokens:,} tokens)\n" + "=" * 90)
    print(result.final_report)
    name = f"{datetime.now():%Y%m%d_%H%M%S}_{result.case_id or 'request'}"
    print(f"\nConversation log saved: outputs/logs/{squad.save_log(result, name).name}")
    return result


def list_models(args):
    cfg = resolve(args.provider)
    from openai import OpenAI
    client = OpenAI(api_key=cfg["key"], base_url=cfg["base_url"], timeout=20)
    offered = sorted(m.id for m in client.models.list())
    print(f"Models offered to this {cfg['provider']} key:")
    for m in offered:
        print(("  * " if m in cfg["candidates"] else "    ") + m)
    print(f"Set one with {PROVIDERS[cfg['provider']]['model_env']}=<model> in .env  (* = tested for this lab)")


def write_personas():
    lines = ["# Agent personas and system instructions", "",
             "Generated from `squad.py` with `python investigate.py --personas`, so it always matches the code.", ""]
    for i, (name, p) in enumerate(squad.PERSONAS.items(), 1):
        tools = ", ".join(f"`{t.__name__}`" for t in p["tools"]) or "none (writes the report)"
        system = p["system_message"].replace("{strict_rule}", f"[only in strict mode] {squad.STRICT_RULE}")
        lines += [f"## {i}. {p['title']} (`{name}`)", "", f"**Responsibility:** {p['description']}", "",
                  f"**Tools:** {tools}", "", "**System instructions:**", "", "```text", system.strip(), "```", ""]
    lines += ["## Group chat rules", "",
              "- **Type:** AutoGen `SelectorGroupChat`; the next speaker is chosen by `select_next_speaker()` "
              "(Python rules, no extra LLM call).",
              "- **Order:** coordinator -> forensic analyst -> provenance investigator -> reviewer -> "
              "(REVISE: back to the named analyst, at most 2 times) -> lead investigator.",
              f"- **Termination:** `TextMentionTermination(\"{squad.STOP_WORD}\")` from the lead or the coordinator "
              "OR `MaxMessageTermination(16)` OR `TimeoutTermination(300 s)`."]
    path = squad.LAB_DIR / "AGENT_PERSONAS.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Saved {path.name}")


def show_evidence():
    """Run every forensic tool on every case (no LLM, no key) and save the measurements."""
    lines = ["# Forensic measurements of the sample cases (tools only, no LLM)", "",
             "Generated by `python investigate.py --evidence`. These are the facts the agents receive.", ""]
    for case_id in T.available_cases():
        score = json.loads(T.compute_evidence_score(case_id))
        case = T.load_case(case_id)
        print(f"\n{case_id}: {case['title']}\n  claim: {case['claim']}")
        print(f"  -> score {score['manipulation_risk_score']}/100, {score['verdict']}, confidence {score['confidence']}")
        lines += [f"## {case_id}: {case['title']}", "", f"**Claim:** {case['claim']}", "",
                  f"**Evidence score:** {score['manipulation_risk_score']}/100 · **verdict:** {score['verdict']} · "
                  f"**confidence:** {score['confidence']}", "", "| Indicator | Points | Evidence |", "|---|---|---|"]
        for i in score["indicators"]:
            print(f"     +{i['points']:>2} {i['indicator']}: {i['evidence'][:110]}")
            lines.append(f"| {i['indicator']} | +{i['points']} | {i['evidence']} |")
        ela = json.loads(T.error_level_analysis(case_id)).get("results", [])
        for r in ela:
            if "ela_map" in r:
                lines += ["", f"ELA map: ![ELA {case_id}](ela/{r['ela_map'].split('/')[-1]})"]
        lines.append("")
    out = squad.LAB_DIR / "outputs" / "evidence_measurements.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nSaved outputs/{out.name} (ELA maps in outputs/ela/)")


def menu() -> str:
    cases = T.available_cases()
    print("Cases:")
    for i, c in enumerate(cases, 1):
        print(f"  {i}. {c}: {T.load_case(c)['title']}")
    choice = input("Choose a number, or type your own request: ").strip()
    if choice.isdigit() and 1 <= int(choice) <= len(cases):
        return default_request(cases[int(choice) - 1])
    return choice


def main(argv=None):
    parser = argparse.ArgumentParser(description="Media Forensics & Deepfake Investigation Squad (AutoGen)")
    parser.add_argument("case", nargs="?", help="case id, e.g. case_002")
    parser.add_argument("--request", help="free-text request instead of a case id")
    parser.add_argument("--image", help="investigate your own image (with --claim)")
    parser.add_argument("--claim", help="what the image supposedly shows")
    parser.add_argument("--date", help="claimed date YYYY-MM-DD (default: today)")
    parser.add_argument("--provider", choices=list(PROVIDERS))
    parser.add_argument("--max-messages", type=int, default=16)
    parser.add_argument("--strict", action="store_true", help="the reviewer must request at least one revision")
    parser.add_argument("--list-cases", action="store_true")
    parser.add_argument("--list-models", action="store_true")
    parser.add_argument("--personas", action="store_true", help="write AGENT_PERSONAS.md")
    parser.add_argument("--evidence", action="store_true", help="run the forensic tools on all cases (no LLM)")
    args = parser.parse_args(argv)

    try:
        if args.list_cases:
            print(json.dumps(json.loads(T.list_cases()), indent=2))
            return 0
        if args.personas:
            write_personas()
            return 0
        if args.evidence:
            show_evidence()
            return 0
        if args.list_models:
            list_models(args)
            return 0
        if args.image:
            case_id = T.create_custom_case(args.image, args.claim or "", args.date)
            print(f"Created {case_id} from your image.")
            request = default_request(case_id)
        elif args.request:
            request = args.request
        elif args.case:
            request = default_request(args.case)
        else:
            request = menu()
    except (T.CaseError, ConfigError) as err:
        print(f"ERROR: {err}")
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.")
        return 1
    result = asyncio.run(run(request, args))
    return 0 if result.status in ("completed", "stopped_early") else 1


if __name__ == "__main__":
    sys.exit(main())
