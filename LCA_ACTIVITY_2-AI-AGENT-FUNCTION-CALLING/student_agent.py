"""
Student Performance Agent – LCA Activity 2: Build Your Own Intelligent AI Agent Using a Free API
=====================================================================================
Course   : BDA403-6N – Agentic AI (B.Sc. Data Science)
Purpose  : An AI agent that understands questions about a student's marks, CHOOSES the
           right Python function (tool), runs it, and explains the real result.

How it works (function calling)
-------------------------------
1. The student writes a question in normal English.
2. The question + JSON schemas of our Python functions are sent to the LLM (Groq).
3. The LLM does NOT run code. It replies with "tool_calls": which function to run and
   with which arguments (JSON).
4. Our Python code runs that function and sends the result back to the LLM.
5. The LLM writes the final answer from the real result.

API: the official `openai` Python library pointed at Groq's free OpenAI-compatible
endpoint (https://api.groq.com/openai/v1). Groq keys start with "gsk_".
Optional: a Gemini key (free) or an OpenAI key (paid) also works.

Run from a terminal:   python student_agent.py      (or double-click run_lca2.bat)
"""

from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import dataclass, field

import openai
from openai import OpenAI

# ======================================================================
# SECTION 1: CONFIGURATION
# ======================================================================
PROVIDER_SETTINGS = {
    "groq": {      # FREE: https://console.groq.com/keys (keys start with "gsk_")
        "base_url": "https://api.groq.com/openai/v1",
        # Groq retires models over time (llama-3.3-70b was decommissioned), so the agent
        # checks which models the key can use and picks the first available one below.
        "model": os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b"),  # supports parallel tool calls
        "backup_models": ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "llama-3.3-70b-versatile"],
        "min_interval": 3.0,       # seconds between calls (free tier has per-minute token limits)
        "rate_limit_wait": 15,     # seconds to wait after "too many requests"
        "server_error_wait": 5,    # seconds to wait after "server busy"
    },
    "gemini": {    # FREE alternative: https://aistudio.google.com/apikey
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "model": os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
        "backup_models": ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.5-flash"],
        "min_interval": 7.0,
        "rate_limit_wait": 20,
        "server_error_wait": 10,
    },
    "openai": {    # paid
        "base_url": None,
        "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        "backup_models": [],
        "min_interval": 0.0,
        "rate_limit_wait": 2,
        "server_error_wait": 2,
    },
}
TEMPERATURE = 0.2         # low = consistent tool selection
MAX_TOOL_ROUNDS = 5       # safety limit for the "call tool -> read result" loop
MAX_RETRIES = 3           # attempts for temporary errors
REQUEST_TIMEOUT = 60      # seconds
MAX_QUERY_CHARS = 2000    # reject extremely long questions

SYSTEM_PROMPT = """You are the Student Performance Agent. You analyse a student's marks using these tools:
calculate_mean, identify_weak_subject and calculate_percentage.

Rules:
1. ALWAYS use the tools for calculations. Never calculate averages, percentages or minimums yourself.
2. Pass every subject and mark exactly as the student wrote them, as a list of {"subject", "score"}
   items. Do not correct, round or guess any number. Even if a mark looks impossible (negative or
   above the maximum), still call the tool: the Python function validates the marks. Never suggest
   what the correct mark might be.
3. If the student asks for several things, call every tool that is needed (several tools at once is fine).
4. If marks or subject names are missing, do NOT call a tool. Ask the student for the missing marks.
   If the student gives marks but does not say what to calculate, calculate all three.
5. If a tool result contains "error", explain the problem simply and ask for corrected marks.
6. If the question is not about analysing marks, politely say you can only help with marks analysis
   (average, weakest subject and percentage). Do not answer the unrelated question.
7. After the tool results, give the numbers first, then a short academic interpretation
   (2-3 sentences) with one study tip for the weakest area."""


# ======================================================================
# SECTION 2: SECURE API-KEY HANDLING
# ======================================================================
KEY_NAMES = ["GROQ_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY"]


class MissingAPIKeyError(Exception):
    """Raised when no API key can be found."""


def load_api_key() -> str | None:
    """Return the API key without hard-coding it: Colab Secrets first, then environment
    variables (optionally from a .env file). Returns None if nothing is found."""
    try:
        from google.colab import userdata  # type: ignore

        problems = []
        for name in KEY_NAMES:
            try:
                key = userdata.get(name)
            except Exception as err:  # SecretNotFoundError, NotebookAccessError, ...
                problems.append(type(err).__name__)
                continue
            if key and key.strip():
                return key.strip()
        if any("NotebookAccess" in p for p in problems):
            print("[key] A secret exists but 'Notebook access' is OFF. Switch it on in the 🔑 panel "
                  "and run this cell again.")
        else:
            print("[key] No Colab secret named GROQ_API_KEY was found (names are case-sensitive).")
    except ImportError:
        pass  # not running in Colab

    try:
        from dotenv import load_dotenv  # type: ignore

        load_dotenv()
    except ImportError:
        pass

    for name in KEY_NAMES:
        key = os.getenv(name, "").strip()
        if key:
            return key
    return None


def ask_key_if_missing(key: str | None) -> str | None:
    """Ask for the key with hidden input when none was found (never saved)."""
    if key or not sys.stdin.isatty():
        return key
    import getpass

    typed = getpass.getpass("Paste your Groq API key (hidden, not saved) or press Enter to skip: ").strip()
    return typed or None


def detect_provider(api_key: str) -> str:
    """'groq' for gsk_ keys, 'openai' for sk- keys, otherwise 'gemini'.
    The LLM_PROVIDER environment variable (groq/gemini/openai) overrides this."""
    forced = os.getenv("LLM_PROVIDER", "").strip().lower()
    if forced in PROVIDER_SETTINGS:
        return forced
    if api_key.startswith("gsk_"):
        return "groq"
    if api_key.startswith("sk-"):
        return "openai"
    return "gemini"


def mask_key(key: str) -> str:
    """Show only the first 5 and last 4 characters."""
    return f"{key[:5]}...{key[-4:]}" if key and len(key) >= 12 else "****"


def create_client(api_key: str | None = None, provider: str | None = None,
                  timeout: float = REQUEST_TIMEOUT) -> OpenAI:
    """OpenAI-library client pointed at Groq (or Gemini/OpenAI)."""
    key = api_key or load_api_key()
    if not key:
        raise MissingAPIKeyError("No API key found. Create a free key at https://console.groq.com/keys "
                                 "and save it as GROQ_API_KEY (Colab Secret, environment variable or .env).")
    provider = provider or detect_provider(key)
    return OpenAI(api_key=key, base_url=PROVIDER_SETTINGS[provider]["base_url"],
                  timeout=timeout, max_retries=0)


# ======================================================================
# SECTION 3: NATIVE PYTHON FUNCTIONS (the agent's tools)
# ======================================================================
class MarksError(ValueError):
    """Raised when the marks given to a function are not valid."""


def _num(value: float):
    """85.0 -> 85, 83.333 -> 83.33 (nicer output)."""
    return int(value) if float(value).is_integer() else round(value, 2)


def validate_marks(marks, max_marks: float = 100) -> dict[str, float]:
    """Check the marks and return them as {subject: score}.

    Accepts [{"subject": "Python", "score": 85}, ...] (what the LLM sends) or
    {"Python": 85, ...}. Raises MarksError with a clear message for bad input.
    """
    try:
        max_marks = float(max_marks)
    except (TypeError, ValueError):
        raise MarksError(f"Maximum marks '{max_marks}' is not a number.") from None
    if max_marks <= 0:
        raise MarksError("Maximum marks must be greater than 0.")

    if isinstance(marks, dict):
        items = [{"subject": k, "score": v} for k, v in marks.items()]
    elif isinstance(marks, list):
        items = marks
    else:
        raise MarksError("Marks must be a list of {subject, score} items.")
    if not items:
        raise MarksError("No marks were given.")

    clean: dict[str, float] = {}
    for item in items:
        if not isinstance(item, dict) or "subject" not in item or "score" not in item:
            raise MarksError("Each mark needs a 'subject' and a 'score'.")
        subject = str(item["subject"]).strip()
        if not subject:
            raise MarksError("A subject name is empty.")
        raw = item["score"]
        if isinstance(raw, bool):
            raise MarksError(f"The mark for {subject} is not a number.")
        try:
            score = float(raw)
        except (TypeError, ValueError):
            raise MarksError(f"The mark for {subject} ('{raw}') is not a number.") from None
        if score != score:  # NaN
            raise MarksError(f"The mark for {subject} is not a number.")
        if not 0 <= score <= max_marks:
            raise MarksError(f"The mark for {subject} ({_num(score)}) must be between 0 and {_num(max_marks)}.")
        if subject.lower() in (s.lower() for s in clean):
            raise MarksError(f"{subject} appears more than once.")
        clean[subject] = score
    return clean


def calculate_mean(marks) -> dict:
    """Average (mean) marks across all subjects."""
    data = validate_marks(marks)
    return {"average_marks": _num(round(sum(data.values()) / len(data), 2)),
            "number_of_subjects": len(data)}


def identify_weak_subject(marks) -> dict:
    """Subject(s) with the lowest marks."""
    data = validate_marks(marks)
    lowest = min(data.values())
    weakest = [s for s, v in data.items() if v == lowest]
    return {"weakest_subject": ", ".join(weakest), "lowest_marks": _num(lowest),
            "tie": len(weakest) > 1}


def calculate_percentage(marks, max_marks_per_subject: float = 100) -> dict:
    """Total marks and overall percentage (each subject out of max_marks_per_subject)."""
    data = validate_marks(marks, max_marks_per_subject)
    total = sum(data.values())
    maximum = float(max_marks_per_subject) * len(data)
    return {"total_obtained": _num(total), "total_maximum": _num(maximum),
            "percentage": _num(round(total / maximum * 100, 2))}


# ======================================================================
# SECTION 4: JSON SCHEMAS + TOOL EXECUTOR
# ======================================================================
# The LLM only sees these descriptions (not the Python code). Good names and
# descriptions are what let it choose the right function.
MARKS_SCHEMA = {
    "type": "array",
    "description": "Every subject with the marks the student gave, exactly as written.",
    "items": {
        "type": "object",
        "properties": {
            "subject": {"type": "string", "description": "Subject name, e.g. Python"},
            "score": {"type": "number", "description": "Marks obtained in the subject"},
        },
        "required": ["subject", "score"],
    },
}

TOOLS = [
    {"type": "function", "function": {
        "name": "calculate_mean",
        "description": "Calculate the average (mean) marks of the student across all subjects.",
        "parameters": {"type": "object", "properties": {"marks": MARKS_SCHEMA}, "required": ["marks"]},
    }},
    {"type": "function", "function": {
        "name": "identify_weak_subject",
        "description": "Find the weakest subject, i.e. the subject with the lowest marks.",
        "parameters": {"type": "object", "properties": {"marks": MARKS_SCHEMA}, "required": ["marks"]},
    }},
    {"type": "function", "function": {
        "name": "calculate_percentage",
        "description": ("Calculate total marks and overall percentage. Use max_marks_per_subject "
                        "when the marks are out of something other than 100."),
        "parameters": {"type": "object", "properties": {
            "marks": MARKS_SCHEMA,
            "max_marks_per_subject": {"type": "number",
                                      "description": "Maximum marks of each subject (default 100)"},
        }, "required": ["marks"]},
    }},
]

FUNCTIONS = {
    "calculate_mean": calculate_mean,
    "identify_weak_subject": identify_weak_subject,
    "calculate_percentage": calculate_percentage,
}


def execute_tool(name: str, arguments_json: str | None) -> dict:
    """Run the Python function the LLM selected. Always returns a dict (never crashes):
    the real result, or {"error": "..."} that is sent back to the LLM to explain."""
    if name not in FUNCTIONS:
        return {"error": f"Unknown function '{name}'."}
    try:
        args = json.loads(arguments_json or "{}")
    except json.JSONDecodeError:
        return {"error": "The function arguments were not valid JSON."}
    if not isinstance(args, dict):
        return {"error": "The function arguments must be a JSON object."}
    try:
        return FUNCTIONS[name](**args)
    except MarksError as err:
        return {"error": str(err)}
    except TypeError as err:  # missing or unexpected argument names
        return {"error": f"Wrong arguments for {name}: {err}"}


# ======================================================================
# SECTION 5: THE AGENT (function-calling loop + exception handling)
# ======================================================================
class AgentError(Exception):
    """A friendly, user-facing error after an API call finally fails."""


@dataclass
class ToolCallRecord:
    name: str
    arguments: object
    result: dict


@dataclass
class AgentResult:
    answer: str
    tool_calls: list = field(default_factory=list)
    tokens: int = 0
    seconds: float = 0.0
    error: str | None = None

    @property
    def functions_used(self) -> list[str]:
        return [c.name for c in self.tool_calls]


def _error_text(err) -> str:
    """Everything the provider said about an error (message + body) for keyword checks."""
    parts = [str(getattr(err, "message", err)), str(getattr(err, "body", "") or "")]
    try:
        parts.append(err.response.text)
    except Exception:
        pass
    return " ".join(parts)


def _error_detail(err) -> str:
    status = getattr(err, "status_code", None)
    body = getattr(err, "body", None)
    if isinstance(body, list) and body:
        body = body[0]
    message = ""
    if isinstance(body, dict):
        inner = body.get("error", body)
        message = inner.get("message", "") if isinstance(inner, dict) else ""
    message = " ".join((message or str(getattr(err, "message", err))).split())[:120]
    return f"{status}: {message}" if status else message


_last_call_time = [0.0]  # shared by all agents: keeps calls spaced for free-tier limits


class StudentPerformanceAgent:
    """An agent that selects and runs Python functions through LLM function calling."""

    def __init__(self, client, provider: str = "groq", model: str | None = None,
                 temperature: float = TEMPERATURE, max_retries: int = MAX_RETRIES,
                 sleep_fn=time.sleep):
        settings = PROVIDER_SETTINGS[provider]
        self.client = client
        self.provider = provider
        self.model = model or settings["model"]
        self.settings = settings
        self.temperature = temperature
        self.max_retries = max_retries
        self._sleep = sleep_fn

    # ---------------- one API call with retries ----------------
    def _wait_turn(self) -> None:
        gap = time.monotonic() - _last_call_time[0]
        if gap < self.settings["min_interval"]:
            self._sleep(self.settings["min_interval"] - gap)
        _last_call_time[0] = time.monotonic()

    def _create(self, messages: list[dict], tools_allowed: bool = True):
        params = {"model": self.model, "messages": messages, "temperature": self.temperature,
                  "tools": TOOLS, "tool_choice": "auto" if tools_allowed else "none"}
        reason = "unknown error"
        format_retry_done = False
        attempt = 0
        while attempt < max(1, self.max_retries):
            attempt += 1
            self._wait_turn()
            try:
                return self.client.chat.completions.create(**params)
            except openai.AuthenticationError:
                raise AgentError("Authentication failed: the API key is invalid. Check GROQ_API_KEY.") from None
            except openai.PermissionDeniedError:
                raise AgentError(f"Permission denied for model '{self.model}'.") from None
            except openai.NotFoundError:
                raise AgentError(f"Model '{self.model}' was not found. Choose another model.") from None
            except openai.BadRequestError as err:
                text = _error_text(err).lower()
                if "api key" in text or "api_key" in text:
                    raise AgentError("Authentication failed: the API key is invalid. Check GROQ_API_KEY.") from None
                if "decommissioned" in text or "model_not_found" in text or "does not exist" in text:
                    raise AgentError(f"Model '{self.model}' is no longer available (decommissioned or "
                                     "not found). Choose another model.") from None
                if ("tool_use_failed" in text or "failed to call a function" in text
                        or "tool call validation" in text) and not format_retry_done:
                    # The model produced a badly formatted tool call: try once more, more strictly.
                    format_retry_done = True
                    params["temperature"] = 0.0
                    attempt -= 1
                    print(f"[retry] the model formatted a function call wrongly ({_error_detail(err)}); trying again")
                    continue
                if "tool_use_failed" in text or "tool call validation" in text:
                    raise AgentError("The AI model could not format the function call for these inputs. "
                                     "Please check that every mark is a number and try again.") from None
                raise AgentError(f"Bad request: {_error_detail(err)}") from None
            except openai.RateLimitError as err:
                reason = f"rate limit ({_error_detail(err)})"
            except (openai.APITimeoutError, openai.APIConnectionError):
                reason = "network problem or timeout"
            except openai.InternalServerError as err:
                reason = f"server busy/error ({_error_detail(err)})"
            except openai.APIError as err:
                raise AgentError(f"API error: {_error_detail(err)}") from None
            if attempt < self.max_retries:
                wait = 2 ** (attempt - 1)
                if reason.startswith("rate limit"):
                    wait = max(wait, self.settings["rate_limit_wait"] * attempt)
                elif reason.startswith("server"):
                    wait = max(wait, self.settings["server_error_wait"] * attempt)
                print(f"[retry] {reason}; waiting {wait}s (attempt {attempt}/{self.max_retries})")
                self._sleep(wait)
        raise AgentError(f"Request failed after {self.max_retries} attempts: {reason}. Try again in a moment.")

    # ---------------- the agent loop ----------------
    def run(self, query: str) -> AgentResult:
        """Answer one question, calling Python functions whenever the LLM asks for them."""
        start = time.time()
        if not isinstance(query, str) or not query.strip():
            return AgentResult(answer="⚠️ Please type a question about your marks.", error="empty input")
        if len(query) > MAX_QUERY_CHARS:
            return AgentResult(answer=f"⚠️ The question is too long (max {MAX_QUERY_CHARS} characters).",
                               error="input too long")

        messages = [{"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": query.strip()}]
        result = AgentResult(answer="")
        try:
            for _ in range(MAX_TOOL_ROUNDS):
                response = self._create(messages)
                usage = getattr(response, "usage", None)
                result.tokens += (getattr(usage, "total_tokens", 0) or 0) if usage else 0
                message = response.choices[0].message
                tool_calls = message.tool_calls or []

                if not tool_calls:  # no function needed -> this is the final answer
                    result.answer = (message.content or "").strip() or "(empty reply)"
                    break

                # 1) Remember the LLM's request to call functions
                messages.append({"role": "assistant", "content": message.content or "",
                                 "tool_calls": [{"id": c.id, "type": "function",
                                                 "function": {"name": c.function.name,
                                                              "arguments": c.function.arguments}}
                                                for c in tool_calls]})
                # 2) Run each selected Python function and send back its REAL result
                for call in tool_calls:
                    output = execute_tool(call.function.name, call.function.arguments)
                    try:
                        shown_args = json.loads(call.function.arguments or "{}")
                    except json.JSONDecodeError:
                        shown_args = call.function.arguments
                    result.tool_calls.append(ToolCallRecord(call.function.name, shown_args, output))
                    messages.append({"role": "tool", "tool_call_id": call.id,
                                     "content": json.dumps(output)})
            else:
                # Safety stop: ask for a final answer without more tools.
                response = self._create(messages, tools_allowed=False)
                result.answer = (response.choices[0].message.content or "").strip()
        except AgentError as err:
            result.answer, result.error = f"⚠️ {err}", str(err)
        result.seconds = round(time.time() - start, 1)
        return result


# ---------------- choosing a model that is working right now ----------------
def find_working_model(client, provider: str, preferred: str | None = None,
                       sleep_fn=time.sleep) -> str:
    """Send one short test message. If the preferred model is busy or unavailable,
    try the provider's backup models."""
    settings = PROVIDER_SETTINGS[provider]
    preferred = preferred or settings["model"]
    candidates = list(dict.fromkeys([preferred, settings["model"], *settings["backup_models"]]))
    try:  # skip models this key cannot use (e.g. decommissioned ones)
        available = set(list_models(client))
        usable = [m for m in candidates if m in available]
        skipped = [m for m in candidates if m not in available]
        if skipped:
            print(f"   not offered to this key (skipped): {', '.join(skipped)}")
        candidates = usable or candidates
    except Exception:
        pass  # if the model list is unavailable, simply try the candidates in order
    print("Checking that the model answers...")
    for name in candidates:
        probe = StudentPerformanceAgent(client, provider, name, max_retries=1, sleep_fn=sleep_fn)
        try:
            probe._create([{"role": "user", "content": "Reply with the single word: ready"}],
                          tools_allowed=False)
        except AgentError as err:
            if "Authentication" in str(err):
                raise
            print(f"   {name}: not available ({err})")
            continue
        print(f"-> using {name}" + ("" if name == preferred else f" ({preferred} is not available)"))
        return name
    raise AgentError("No model answered. The free servers may be busy - try again in a few minutes.")


def list_models(client) -> list[str]:
    """Model names this key can use."""
    return sorted(m.id.removeprefix("models/") for m in client.models.list())


# ======================================================================
# SECTION 6: INTERACTIVE COMMAND-LINE AGENT
# ======================================================================
def show_result(result: AgentResult) -> None:
    for call in result.tool_calls:
        print(f"  🔧 {call.name}({json.dumps(call.arguments)})\n     -> {json.dumps(call.result)}")
    print(f"\nAgent: {result.answer}\n  ({result.seconds}s, {result.tokens} tokens)")


def build_agent() -> StudentPerformanceAgent | None:
    key = ask_key_if_missing(load_api_key())
    if not key:
        print("[error] No API key. Get a free key at https://console.groq.com/keys")
        return None
    provider = detect_provider(key)
    client = create_client(key, provider)
    print(f"API key loaded ({mask_key(key)}). Provider: {provider}")
    try:
        model = find_working_model(client, provider)
    except AgentError as err:
        print(f"[error] {err}")
        return None
    return StudentPerformanceAgent(client, provider, model)


def main() -> None:
    if "--list-models" in sys.argv:
        key = ask_key_if_missing(load_api_key())
        if not key:
            print("No API key given - cannot list models.")
        if key:
            provider = detect_provider(key)
            try:
                names = list_models(create_client(key, provider))
                print(f"Models your {provider} key can use:")
                for n in names:
                    print("  " + ("* " if n == PROVIDER_SETTINGS[provider]["model"] else "  ") + n)
            except openai.APIError as err:
                print(f"Could not list models: {_error_detail(err)}")
        return

    print("=" * 64)
    print(" Student Performance Agent  (type 'exit' to quit)")
    print(" Example: My marks in Python, Statistics and ML are 85, 65 and 90.")
    print("          (or just: Python: 85, Statistics: 65, ML: 90)")
    print("          Calculate my average and identify my weakest subject.")
    print("=" * 64)
    agent = build_agent()
    if agent is None:
        return
    while True:
        try:
            query = input("\nYou: ").strip()
        except (KeyboardInterrupt, EOFError):
            break
        if query.lower() in ("exit", "quit", "/exit"):
            break
        if query:
            show_result(agent.run(query))
    print("Goodbye!")


if __name__ == "__main__":
    try:
        main()
    except Exception as err:  # last safety net
        print(f"Unexpected error: {err}")
        sys.exit(1)
