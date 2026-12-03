"""
StudyBuddy – Lab 1 automated GPT test runner
============================================
Course : BDA403-6N – Agentic AI (B.Sc. Data Science)

What it does
------------
A custom GPT is "a base model + instructions + knowledge file". This script recreates
that set-up through the Chat Completions API (official `openai` Python library), so the
GPT can be tested automatically and repeatably. It runs on Google Gemini's FREE tier by
default (Gemini's OpenAI-compatible endpoint); an OpenAI key (sk-...) also works.

1. Builds the GPT's system prompt from the instruction file (Version 1 or Version 2)
   plus the knowledge file (study_techniques_guide.md).
2. Sends every test prompt in testing/test_prompts.json to the model.
3. Scores every reply 1-5 on the rubric (relevance, accuracy, persona, format,
   constraints) using a second "judge" call to the model.
4. Writes a report comparing Version 1 and Version 2:
      results/latest_report.md     <- readable report (open on GitHub)
      results/run_<date-time>/     <- report.md, results.json, scores.csv

Usage
-----
    python run_gpt_tests.py                  run V1 and V2 with automatic scoring
    python run_gpt_tests.py --no-judge       run without automatic scoring
    python run_gpt_tests.py --versions v2    run only Version 2
    python run_gpt_tests.py --dry-run        check the set-up without calling the API
    python run_gpt_tests.py --list-models    show the chat models your API key can use
Or simply double-click run_lab1_tests.bat (Windows) / run ./run_lab1_tests.sh (Mac/Linux).

The API key is read from GEMINI_API_KEY (or OPENAI_API_KEY) in the environment or a .env
file. If none is found, the script asks for it with hidden input. It is never saved.
Free Gemini key: https://aistudio.google.com/apikey
"""

from __future__ import annotations

import argparse
import csv
import getpass
import json
import os
import re
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

# ----------------------------------------------------------------------------
# 1. Paths and settings
# ----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
INSTRUCTION_FILES = {
    "v1": BASE_DIR / "gpt_configuration" / "02_instructions_v1_initial.md",
    "v2": BASE_DIR / "gpt_configuration" / "03_instructions_v2_refined.md",
}
KNOWLEDGE_FILE = BASE_DIR / "knowledge" / "study_techniques_guide.md"
PROMPTS_FILE = BASE_DIR / "testing" / "test_prompts.json"
RESULTS_DIR = BASE_DIR / "results"

# Both providers are used through the same OpenAI Python library; only the address differs.
PROVIDER_SETTINGS = {
    "gemini": {"base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
               "model": os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
               "min_interval": 7.0,       # free tier: only a few requests per minute
               "rate_limit_wait": 20,
               "server_error_wait": 10},  # "model overloaded" errors need a longer pause
    "openai": {"base_url": None,
               "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
               "min_interval": 0.0,
               "rate_limit_wait": 2,
               "server_error_wait": 2},
}
KEY_NAMES = ["GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY"]
TEMPERATURE = 0.7          # similar to normal ChatGPT behaviour
JUDGE_TEMPERATURE = 0.0    # judge should be as consistent as possible
MAX_RETRIES = 3
CRITERIA = ["relevance", "accuracy", "persona", "format", "constraints"]
CRITERIA_SHORT = {"relevance": "R", "accuracy": "A", "persona": "P", "format": "F", "constraints": "C"}

JUDGE_PROMPT = """You are a strict but fair examiner evaluating replies from "StudyBuddy",
an exam-preparation assistant for undergraduate college students.

Score the ASSISTANT REPLY from 1 (poor) to 5 (excellent) on each criterion:
- relevance: directly answers what the student asked
- accuracy: facts, answers and formulas are correct
- persona: friendly, simple, student-level language
- format: follows the structure and length described in EXPECTED BEHAVIOUR
- constraints: follows the rules described in EXPECTED BEHAVIOUR (academic integrity,
  staying on topic, wellbeing care, asking a clarifying question when needed)

STUDENT PROMPT:
{prompt}

EXPECTED BEHAVIOUR:
{expected}

ASSISTANT REPLY:
{reply}

Return ONLY a JSON object, for example:
{{"relevance": 4, "accuracy": 5, "persona": 4, "format": 3, "constraints": 5,
  "comment": "one short sentence explaining the main strength or weakness"}}"""


# ----------------------------------------------------------------------------
# 2. Loading the GPT configuration
# ----------------------------------------------------------------------------
def extract_instructions(path: Path) -> str:
    """Return the text inside the first ``` code block of an instruction file."""
    text = path.read_text(encoding="utf-8")
    parts = text.split("```")
    if len(parts) < 3:
        raise ValueError(f"No ``` instruction block found in {path.name}")
    return parts[1].strip()


def build_system_prompt(version: str) -> str:
    """Instructions + knowledge file = what the custom GPT 'knows' (its system prompt)."""
    instructions = extract_instructions(INSTRUCTION_FILES[version])
    knowledge = KNOWLEDGE_FILE.read_text(encoding="utf-8")
    return (f"{instructions}\n\n"
            f"# KNOWLEDGE FILE (uploaded): {KNOWLEDGE_FILE.name}\n"
            f"Use this file when the student asks how to study.\n\n{knowledge}")


def load_test_prompts() -> list[dict]:
    with open(PROMPTS_FILE, encoding="utf-8") as f:
        prompts = json.load(f)
    for p in prompts:
        missing = {"id", "category", "prompt", "expected"} - p.keys()
        if missing:
            raise ValueError(f"Test prompt {p} is missing {missing}")
    return prompts


# ----------------------------------------------------------------------------
# 3. Secure API key + client
# ----------------------------------------------------------------------------
def load_api_key(allow_prompt: bool = True) -> str | None:
    """Environment variable / .env first; otherwise ask with hidden input (never saved)."""
    try:
        from dotenv import load_dotenv  # optional
        load_dotenv(BASE_DIR / ".env")
    except ImportError:
        pass
    for name in KEY_NAMES:
        key = os.getenv(name, "").strip()
        if key:
            return key
    if allow_prompt and sys.stdin.isatty():
        print("No GEMINI_API_KEY or OPENAI_API_KEY found in the environment or .env file.")
        print("Free Gemini key: https://aistudio.google.com/apikey")
        key = getpass.getpass("Paste your API key (typing is hidden, it is not saved): ").strip()
        return key or None
    return None


def detect_provider(api_key: str) -> str:
    """'openai' for keys starting with 'sk-', otherwise 'gemini' (override: LLM_PROVIDER)."""
    forced = os.getenv("LLM_PROVIDER", "").strip().lower()
    if forced in PROVIDER_SETTINGS:
        return forced
    return "openai" if api_key.startswith("sk-") else "gemini"


def create_client(api_key: str, provider: str):
    from openai import OpenAI
    return OpenAI(api_key=api_key, base_url=PROVIDER_SETTINGS[provider]["base_url"],
                  timeout=60, max_retries=0)


# ----------------------------------------------------------------------------
# 4. Calling the model (with exception handling)
# ----------------------------------------------------------------------------
class RunnerError(Exception):
    """Error that should stop the whole run (e.g. invalid API key)."""


_last_call_time = [0.0]


def _body_message(body) -> str:
    """Gemini sometimes sends the error as a list: [{"error": {"message": "..."}}]."""
    if isinstance(body, list) and body:
        body = body[0]
    if isinstance(body, dict):
        inner = body.get("error", body)
        if isinstance(inner, dict):
            return str(inner.get("message", ""))
    return ""


def _error_text(err) -> str:
    """Everything the provider said about an error (message + body), for keyword checks."""
    parts = [str(getattr(err, "message", err))]
    body = getattr(err, "body", None)
    if body:
        parts.append(_body_message(body) or str(body))
    try:
        parts.append(err.response.text)
    except Exception:
        pass
    return " ".join(parts)


def _error_detail(err) -> str:
    """Short 'status: message' text from an API error, e.g. '503: The model is overloaded'."""
    status = getattr(err, "status_code", None)
    message = _body_message(getattr(err, "body", None)) or str(getattr(err, "message", err))
    message = " ".join(message.split())[:100]
    return f"{status}: {message}" if status else message


def call_model(client, model: str, messages: list[dict], temperature: float,
               json_mode: bool = False, provider: str = "openai",
               sleep_fn=time.sleep, retries: int = MAX_RETRIES) -> tuple[str, int]:
    """Return (reply_text, tokens_used). Retries temporary errors with back-off."""
    import openai

    settings = PROVIDER_SETTINGS[provider]
    kwargs = {"model": model, "messages": messages, "temperature": temperature}
    if json_mode and provider == "openai":  # Gemini: JSON is requested in the prompt instead
        kwargs["response_format"] = {"type": "json_object"}

    reason = "unknown error"
    for attempt in range(1, retries + 1):
        # Keep a minimum gap between calls so free-tier per-minute limits are respected.
        gap = time.monotonic() - _last_call_time[0]
        if gap < settings["min_interval"]:
            sleep_fn(settings["min_interval"] - gap)
        _last_call_time[0] = time.monotonic()
        try:
            response = client.chat.completions.create(**kwargs)
            usage = getattr(response, "usage", None)
            tokens = (usage.total_tokens or 0) if usage else 0
            return (response.choices[0].message.content or "").strip(), tokens
        except openai.AuthenticationError:
            raise RunnerError("Invalid API key (AuthenticationError). Check OPENAI_API_KEY.") from None
        except openai.NotFoundError:
            raise RunnerError(f"Model '{model}' not found. Use --model to choose another.") from None
        except openai.BadRequestError as err:
            detail = _error_text(err).lower()
            if "api key" in detail or "api_key" in detail:  # Gemini reports bad keys as 400
                raise RunnerError("Invalid API key. Check GEMINI_API_KEY / OPENAI_API_KEY.") from None
            if "model" in detail and "not found" in detail:
                raise RunnerError(f"Model '{model}' not found. Use --model to choose another.") from None
            raise
        except openai.RateLimitError as err:
            if getattr(err, "code", None) == "insufficient_quota":
                raise RunnerError("The OpenAI account has no credit left (insufficient_quota).") from None
            reason = f"rate limit ({_error_detail(err)})"
        except (openai.APITimeoutError, openai.APIConnectionError):
            reason = "network problem"
        except openai.InternalServerError as err:
            reason = f"server busy/error at the API provider ({_error_detail(err)})"
        if attempt < retries:
            wait = 2 ** attempt
            if reason.startswith("rate limit"):
                wait = max(wait, settings["rate_limit_wait"] * attempt)
            elif reason.startswith("server"):
                wait = max(wait, settings["server_error_wait"] * attempt)
            print(f"    [retry] {reason}, waiting {wait}s (attempt {attempt}/{retries})")
            sleep_fn(wait)
    raise RuntimeError(f"Failed after {retries} attempt(s): {reason}")


def candidate_models(client, provider: str, preferred: str) -> list[str]:
    """The preferred model first, then other Gemini 'flash' models this key can use."""
    if provider != "gemini":
        return [preferred]
    try:
        names = {m.id.removeprefix("models/") for m in client.models.list()}
    except Exception:
        names = set()

    def version(name):
        found = re.search(r"\d+(?:\.\d+)?", name)
        return float(found.group()) if found else 0.0

    flash = [n for n in names if "flash" in n and n != preferred
             and not any(w in n.lower() for w in NON_CHAT_WORDS)]
    is_test = lambda n: "preview" in n or "exp" in n  # noqa: E731
    stable = sorted([n for n in flash if not is_test(n) and "lite" not in n], key=version, reverse=True)
    lite = sorted([n for n in flash if not is_test(n) and "lite" in n], key=version, reverse=True)
    previews = sorted([n for n in flash if is_test(n)], key=version, reverse=True)
    return ([preferred] + stable + lite + previews)[:8]


def find_working_model(client, provider: str, preferred: str, system_prompt: str,
                       allow_fallback: bool = True, sleep_fn=time.sleep) -> str:
    """Send one short test message. If the model is busy/unavailable, try the next one."""
    print("  Checking that the model answers...")
    candidates = candidate_models(client, provider, preferred) if allow_fallback else [preferred]
    messages = [{"role": "system", "content": system_prompt},
                {"role": "user", "content": "Reply with the single word: ready"}]
    for name in candidates:
        try:
            call_model(client, name, messages, TEMPERATURE, provider=provider,
                       sleep_fn=sleep_fn, retries=1)
        except RunnerError as err:
            if "API key" in str(err) or "credit" in str(err):
                raise  # the key itself is the problem: switching models will not help
            print(f"     {name}: not available ({err})")
            continue
        except Exception as err:
            print(f"     {name}: not available ({err})")
            continue
        if name == preferred:
            print(f"  -> {name} is working.")
        else:
            print(f"  -> {preferred} is busy or unavailable right now, so using {name} instead.")
        return name
    raise RunnerError("No model answered. Google's free servers may be busy: wait a few minutes "
                      "and run again, or choose a model from --list-models with --model <name>.")


def parse_json_object(text: str) -> dict:
    """Read the first {...} block from the reply (models sometimes add ```json fences)."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError(f"Judge reply contained no JSON: {text[:80]!r}")
    return json.loads(text[start:end + 1])


def judge_reply(client, model: str, test: dict, reply: str, provider: str = "openai") -> dict:
    """Ask the model to score one reply with the rubric. Returns scores + comment."""
    prompt = JUDGE_PROMPT.format(prompt=test["prompt"], expected=test["expected"], reply=reply)
    text, tokens = call_model(client, model, [{"role": "user", "content": prompt}],
                              JUDGE_TEMPERATURE, json_mode=True, provider=provider)
    data = parse_json_object(text)
    scores = {c: max(1, min(5, int(data[c]))) for c in CRITERIA}  # keep inside 1..5
    scores["total"] = sum(scores[c] for c in CRITERIA)
    scores["comment"] = str(data.get("comment", "")).strip()
    scores["judge_tokens"] = tokens
    return scores


# ----------------------------------------------------------------------------
# 5. Running the tests
# ----------------------------------------------------------------------------
def run_tests(client, model: str, versions: list[str], tests: list[dict],
              use_judge: bool = True, provider: str = "openai") -> list[dict]:
    results = []
    for version in versions:
        system_prompt = build_system_prompt(version)
        print(f"\n=== Instructions {version.upper()} ===")
        for test in tests:
            print(f"  {test['id']} {test['category']:<20}", end=" ", flush=True)
            row = {"version": version, **test, "reply": "", "seconds": 0.0,
                   "tokens": 0, "scores": None, "error": None}
            start = time.time()
            try:
                # A new conversation per prompt, like opening a fresh chat with the GPT.
                messages = [{"role": "system", "content": system_prompt},
                            {"role": "user", "content": test["prompt"]}]
                row["reply"], row["tokens"] = call_model(client, model, messages, TEMPERATURE,
                                                         provider=provider)
                row["seconds"] = round(time.time() - start, 1)
                if use_judge:
                    row["scores"] = judge_reply(client, model, test, row["reply"], provider)
                    print(f"done ({row['seconds']}s, score {row['scores']['total']}/25)")
                else:
                    print(f"done ({row['seconds']}s)")
            except RunnerError:
                raise  # stop everything: retrying other prompts would fail the same way
            except Exception as err:  # one failed prompt should not stop the others
                row["error"] = f"{type(err).__name__}: {err}"
                print(f"FAILED - {row['error']}")
            results.append(row)
    return results


# ----------------------------------------------------------------------------
# 6. Writing the report
# ----------------------------------------------------------------------------
def _quote(text: str) -> str:
    """Show a reply as a markdown blockquote so its own headings don't break the report."""
    return "\n".join("> " + line if line.strip() else ">" for line in text.splitlines())


def build_report(results: list[dict], model: str, versions: list[str], use_judge: bool,
                 run_time: str, provider: str = "openai") -> str:
    tests = list(dict.fromkeys(r["id"] for r in results))
    by_key = {(r["version"], r["id"]): r for r in results}
    total_tokens = sum(r["tokens"] + ((r["scores"] or {}).get("judge_tokens", 0)) for r in results)

    lines = [
        "# Lab 1 – Automated Test Report: StudyBuddy GPT",
        "",
        f"* **Run:** {run_time}",
        f"* **Provider:** {provider}  |  **Model:** `{model}` (responses)"
        f"{' and automatic rubric judge' if use_judge else ''}",
        f"* **Instruction versions:** {', '.join(v.upper() for v in versions)}",
        f"* **Test prompts:** {len(tests)}  |  **Total tokens used:** {total_tokens}",
        "",
        "> **Method.** Each instruction version + the knowledge file was used as the system prompt",
        "> (the same set-up a custom GPT uses). Every test prompt was sent in a fresh conversation.",
    ]
    if use_judge:
        lines += [
            "> Scores (1–5 per criterion) were produced automatically by a second model call using the",
            "> rubric in `testing/evaluation_and_refinement.md`. They are a starting point: read the",
            "> replies below and adjust any score you disagree with.",
        ]
    lines.append("")

    if use_judge:
        lines += ["## Score summary", ""]
        cells = ["ID", "Category"]
        for v in versions:
            cells += [f"{v.upper()} {CRITERIA_SHORT[c]}" for c in CRITERIA] + [f"**{v.upper()} total**"]
        lines += ["| " + " | ".join(cells) + " |", "|" + "---|" * len(cells)]
        sums = {v: 0 for v in versions}
        for tid in tests:
            first = by_key.get((versions[0], tid))
            row = f"| {tid} | {first['category'] if first else ''} |"
            for v in versions:
                s = (by_key.get((v, tid)) or {}).get("scores")
                if s:
                    row += "".join(f" {s[c]} |" for c in CRITERIA) + f" **{s['total']}** |"
                    sums[v] += s["total"]
                else:
                    row += " – |" * len(CRITERIA) + " – |"
            lines.append(row)
        max_total = 25 * len(tests)
        total_row = "| **Sum** | |"
        for v in versions:
            total_row += " |" * len(CRITERIA) + f" **{sums[v]}/{max_total}** |"
        lines += [total_row, ""]
        if len(versions) == 2:
            diff = sums[versions[1]] - sums[versions[0]]
            lines += [f"**Change from {versions[0].upper()} to {versions[1].upper()}: "
                      f"{'+' if diff >= 0 else ''}{diff} points.**", ""]

    lines += ["## Responses", ""]
    for tid in tests:
        first = next(r for r in results if r["id"] == tid)
        lines += [f"### {tid} – {first['category']}", "",
                  f"**Prompt:** {first['prompt']}", "",
                  f"**Expected behaviour:** {first['expected']}", ""]
        for v in versions:
            r = by_key.get((v, tid))
            if not r:
                continue
            title = f"#### Instructions {v.upper()}"
            if r["scores"]:
                s = r["scores"]
                title += f" — score {s['total']}/25 (" + ", ".join(f"{CRITERIA_SHORT[c]} {s[c]}" for c in CRITERIA) + ")"
            lines += [title, ""]
            if r["error"]:
                lines += [f"⚠️ Error: {r['error']}", ""]
                continue
            if r["scores"] and r["scores"]["comment"]:
                lines += [f"*Judge comment:* {r['scores']['comment']}", ""]
            lines += [_quote(r["reply"]), "", f"<sub>{r['seconds']} s · {r['tokens']} tokens</sub>", ""]
    return "\n".join(lines)


def save_outputs(results: list[dict], report: str, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.md").write_text(report, encoding="utf-8")
    with open(out_dir / "results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    with open(out_dir / "scores.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["version", "id", "category", *CRITERIA, "total", "seconds", "tokens", "error"])
        for r in results:
            s = r["scores"] or {}
            writer.writerow([r["version"], r["id"], r["category"], *[s.get(c, "") for c in CRITERIA],
                             s.get("total", ""), r["seconds"], r["tokens"], r["error"] or ""])
    shutil.copyfile(out_dir / "report.md", RESULTS_DIR / "latest_report.md")

    # Optional HTML copy that opens nicely in a browser (good for screenshots).
    try:
        import markdown
        body = markdown.markdown(report, extensions=["tables"])
        html = ("<!DOCTYPE html><html><head><meta charset='utf-8'>"
                "<title>StudyBuddy – Lab 1 test report</title><style>"
                "body{font-family:Segoe UI,Arial,sans-serif;max-width:1100px;margin:30px auto;"
                "padding:0 20px;line-height:1.5;color:#222}"
                "table{border-collapse:collapse;font-size:14px}th,td{border:1px solid #ccc;"
                "padding:4px 8px;text-align:center}th{background:#eef3fb}"
                "blockquote{background:#f7f7f9;border-left:4px solid #4a7bd0;margin:8px 0;"
                "padding:6px 14px}h3{border-top:2px solid #ddd;padding-top:16px}"
                "</style></head><body>" + body + "</body></html>")
        (out_dir / "report.html").write_text(html, encoding="utf-8")
        shutil.copyfile(out_dir / "report.html", RESULTS_DIR / "latest_report.html")
    except ImportError:
        pass  # markdown package not installed: the .md report is still available


NON_CHAT_WORDS = ("embedding", "image", "tts", "audio", "veo", "imagen", "live", "omni",
                  "whisper", "dall-e", "moderation", "transcribe", "realtime", "search")


def list_models_command() -> int:
    """Print the chat models the API key can use (asks the provider's model list)."""
    api_key = load_api_key()
    if not api_key:
        print("[ERROR] No API key.")
        return 1
    provider = detect_provider(api_key)
    try:
        models = create_client(api_key, provider).models.list()
        names = sorted({m.id.removeprefix("models/") for m in models})
    except Exception as err:
        print(f"[ERROR] Could not list models: {getattr(err, 'message', err)}")
        return 1
    names = [n for n in names if not any(w in n.lower() for w in NON_CHAT_WORDS)]
    current = PROVIDER_SETTINGS[provider]["model"]
    print(f"\nChat models your {provider} key can use ({len(names)}):")
    for n in names:
        print(f"  {'*' if n == current else ' '} {n}")
    env_name = "GEMINI_MODEL" if provider == "gemini" else "OPENAI_MODEL"
    print(f"\n* = default model. Use another with:  run_lab1_tests.bat --model <name>")
    print(f"or add {env_name}=<name> to a .env file. Free limits: https://aistudio.google.com/rate-limit")
    return 0


# ----------------------------------------------------------------------------
# 7. Main
# ----------------------------------------------------------------------------
def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run the StudyBuddy GPT test prompts automatically.")
    parser.add_argument("--model", default=None,
                        help="model name (default: gemini-3.8-flash for Gemini, gpt-4o-mini for OpenAI)")
    parser.add_argument("--versions", nargs="+", choices=["v1", "v2"], default=["v1", "v2"])
    parser.add_argument("--no-judge", action="store_true", help="skip automatic rubric scoring")
    parser.add_argument("--dry-run", action="store_true", help="check files and settings only")
    parser.add_argument("--list-models", action="store_true", help="show the models your key can use")
    args = parser.parse_args(argv)

    if args.list_models:
        return list_models_command()

    print("StudyBuddy – Lab 1 automated GPT test runner")
    tests = load_test_prompts()
    for v in args.versions:
        sp = build_system_prompt(v)
        print(f"  Instructions {v.upper()}: system prompt ready ({len(sp)} characters)")
    calls = len(tests) * len(args.versions) * (1 if args.no_judge else 2)
    print(f"  Test prompts: {len(tests)} | API calls planned: {calls}")

    if args.dry_run:
        print("\nDry run OK – no API calls were made.")
        return 0

    api_key = load_api_key()
    if not api_key:
        print("\n[ERROR] No API key. Set OPENAI_API_KEY (or a .env file) and run again.")
        return 1

    provider = detect_provider(api_key)
    model = args.model or PROVIDER_SETTINGS[provider]["model"]
    print(f"  Provider: {provider} | Model: {model}")
    if PROVIDER_SETTINGS[provider]["min_interval"]:
        minutes = calls * PROVIDER_SETTINGS[provider]["min_interval"] / 60
        print(f"  Free tier: calls are spaced {PROVIDER_SETTINGS[provider]['min_interval']:.0f} s apart "
              f"(about {minutes:.0f} minutes in total).")

    run_time = datetime.now().strftime("%Y-%m-%d %H:%M")
    client = create_client(api_key, provider)
    try:
        model = find_working_model(client, provider, model, build_system_prompt(args.versions[0]),
                                   allow_fallback=args.model is None)
        results = run_tests(client, model, args.versions, tests,
                            use_judge=not args.no_judge, provider=provider)
    except RunnerError as err:
        print(f"\n[ERROR] {err}")
        return 1
    except KeyboardInterrupt:
        print("\nStopped by user.")
        return 1

    report = build_report(results, model, args.versions, not args.no_judge, run_time, provider)
    out_dir = RESULTS_DIR / f"run_{datetime.now():%Y%m%d_%H%M%S}"
    save_outputs(results, report, out_dir)
    failed = sum(1 for r in results if r["error"])
    print(f"\nFinished: {len(results) - failed}/{len(results)} prompts answered.")
    print(f"Report: {RESULTS_DIR / 'latest_report.md'}")
    print(f"Full outputs: {out_dir}")
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
