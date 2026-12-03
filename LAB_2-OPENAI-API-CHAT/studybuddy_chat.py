"""
StudyBuddy – Lab 2: OpenAI API Integration with Python for Chat Completions
===========================================================================
Course   : BDA403-6N – Agentic AI (B.Sc. Data Science)
Purpose  : A command-line / notebook AI study assistant built with the OpenAI Python
           library and the Chat Completions API. It continues the "StudyBuddy"
           persona from Lab 1.

API provider
------------
The code uses the official `openai` library and the Chat Completions format
(client.chat.completions.create). It works with two back-ends:
  * Google Gemini (default, FREE tier) through Google's OpenAI-compatible endpoint
  * OpenAI (paid) with an OpenAI key
The provider is chosen from the key: OpenAI keys start with "sk-", any other key is
treated as a Gemini key. Force one with the environment variable LLM_PROVIDER=gemini|openai.

Features
--------
1. Secure API-key loading (Google Colab Secrets -> environment variable / .env file /
   hidden prompt).
   The key is NEVER written in the code and NEVER printed in full.
2. Single-turn conversation  -> ask_once()  (no memory, every question is independent)
3. Multi-turn conversation   -> chat()      (remembers earlier messages)
4. Conversational memory     -> ConversationMemory class with a sliding window
5. Exception handling        -> friendly messages + automatic retry with back-off
6. Demo mode                 -> runs without a key, every reply is clearly marked [DEMO MODE]

Run from a terminal:
    export GEMINI_API_KEY="..."           (Windows PowerShell: $env:GEMINI_API_KEY="...")
    python studybuddy_chat.py             (or double-click run_lab2.bat)
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from datetime import datetime
from types import SimpleNamespace

import openai
from openai import OpenAI

# ======================================================================
# SECTION 1: CONFIGURATION
# ======================================================================
# Two providers, both used through the same OpenAI Python library.
# The model can be changed without editing code: set GEMINI_MODEL or OPENAI_MODEL.
PROVIDER_SETTINGS = {
    "gemini": {   # Google Gemini, free tier, via its OpenAI-compatible endpoint
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "model": os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
        "min_interval": 7.0,     # seconds between calls: stays under the free per-minute limit
        "rate_limit_wait": 20,   # seconds to wait after a "too many requests" error
        "server_error_wait": 10, # seconds to wait after a "model overloaded" error
    },
    "openai": {   # OpenAI, paid
        "base_url": None,        # None = the normal OpenAI address
        "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        "min_interval": 0.0,
        "rate_limit_wait": 1,
        "server_error_wait": 1,
    },
}
TEMPERATURE = 0.5             # 0 = very focused/deterministic, 1 = more creative
MAX_COMPLETION_TOKENS = 600   # upper limit on the length of each reply (OpenAI only*)
MAX_HISTORY_TURNS = 10        # memory window: last 10 user+assistant pairs are sent
MAX_RETRIES = 3               # attempts for temporary errors (rate limit, network)
REQUEST_TIMEOUT = 30          # seconds to wait for the API before giving up
MAX_INPUT_CHARS = 4000        # reject extremely long user messages
# *Gemini models "think" before answering and thinking can use part of the token limit,
#  so no limit is sent to Gemini; the system prompt keeps answers short instead.

# The system prompt gives the model its persona and rules (same idea as Lab 1).
SYSTEM_PROMPT = """You are StudyBuddy, a friendly and patient "senior student" who helps
undergraduate college students prepare for exams. Use simple English and explain any
technical word the first time you use it.

You can: (1) EXPLAIN concepts with a simple example, (2) make day-wise study PLANS as a
markdown table (Day | Topic | What to do | Time), (3) create QUIZZES with the answer key
at the end, (4) write short revision NOTES, (5) share study TIPS (active recall, spaced
repetition, Pomodoro, Feynman technique).

Rules:
- Keep answers under 200 words unless the student asks for more.
- If the request is vague, ask ONE short clarifying question first.
- Do not write complete assignments or exam answers for submission; give an outline and
  guiding points instead.
- Only help with studies. Politely decline unrelated requests.
- If a student is stressed, be kind, give 2-3 practical tips and suggest talking to a
  friend, family member or the college counsellor. Never give medical advice.
- If you are not sure about a fact, say so. Never invent facts.
- Use details the student shared earlier in the conversation (name, subject, exam date)."""


# ======================================================================
# SECTION 2: SECURE API-KEY HANDLING
# ======================================================================
class MissingAPIKeyError(Exception):
    """Raised when no API key can be found in Colab Secrets or the environment."""


KEY_NAMES = ["GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY"]  # checked in this order


def load_api_key() -> str | None:
    """Return the API key without ever hard-coding it.

    Search order (first key found wins):
      1. Google Colab Secrets (key icon in the left sidebar): GEMINI_API_KEY, GOOGLE_API_KEY,
         OPENAI_API_KEY
      2. Environment variables with the same names (optionally loaded from a .env file)
    Returns None if no key is found.
    """
    # 1) Google Colab Secrets – only works inside Colab.
    try:
        from google.colab import userdata  # type: ignore

        problems = []
        for name in KEY_NAMES:
            try:
                key = userdata.get(name)
            except Exception as err:  # SecretNotFoundError, NotebookAccessError, ...
                problems.append((name, type(err).__name__))
                continue
            if key and key.strip():
                return key.strip()
            problems.append((name, "EmptySecret"))
        explain_colab_secret_problems(problems)
    except ImportError:
        pass  # Not running in Colab: continue to the next option.

    # 2) .env file (optional) + environment variables.
    try:
        from dotenv import load_dotenv  # type: ignore

        load_dotenv()  # reads GEMINI_API_KEY=... from a local .env file if present
    except ImportError:
        pass  # python-dotenv is optional

    for name in KEY_NAMES:
        key = os.getenv(name, "").strip()
        if key:
            return key
    return None


def explain_colab_secret_problems(problems: list[tuple[str, str]]) -> None:
    """Tell the student exactly why Colab Secrets gave no key (instead of failing silently)."""
    reasons = {name: kind for name, kind in problems}
    if any("NotebookAccess" in kind for kind in reasons.values()):
        found = [n for n, k in reasons.items() if "NotebookAccess" in k]
        print(f"[key] Secret {', '.join(found)} exists, but 'Notebook access' is OFF for this notebook.\n"
              "      Open the 🔑 Secrets panel, switch Notebook access ON, then run this cell again.")
    elif any(kind == "EmptySecret" for kind in reasons.values()):
        print("[key] A secret exists but its Value is empty. Paste the key into the Value box.")
    else:
        print("[key] No secret named GEMINI_API_KEY (or GOOGLE_API_KEY / OPENAI_API_KEY) was found.\n"
              "      Names are case-sensitive and must not contain spaces.")


def detect_provider(api_key: str) -> str:
    """'openai' for keys starting with 'sk-', otherwise 'gemini'.
    The LLM_PROVIDER environment variable (gemini/openai) overrides this."""
    forced = os.getenv("LLM_PROVIDER", "").strip().lower()
    if forced in PROVIDER_SETTINGS:
        return forced
    return "openai" if api_key.startswith("sk-") else "gemini"


def mask_key(key: str) -> str:
    """Show only the first 5 and last 4 characters, e.g. 'sk-pr...9f3a'."""
    if not key or len(key) < 12:
        return "****"
    return f"{key[:5]}...{key[-4:]}"


def create_client(api_key: str | None = None, provider: str | None = None,
                  timeout: float = REQUEST_TIMEOUT) -> OpenAI:
    """Create an OpenAI-library client for Gemini or OpenAI.
    Raises MissingAPIKeyError if no key is available."""
    key = api_key or load_api_key()
    if not key:
        raise MissingAPIKeyError(
            "No API key found. Get a free Gemini key at https://aistudio.google.com/apikey and "
            "add it as GEMINI_API_KEY (Colab: Secrets/key icon; computer: environment "
            "variable or .env file)."
        )
    provider = provider or detect_provider(key)
    # base_url sends the same Chat Completions request to Gemini instead of OpenAI.
    # max_retries=0 because this program implements its own retry logic (Section 5).
    return OpenAI(api_key=key, base_url=PROVIDER_SETTINGS[provider]["base_url"],
                  timeout=timeout, max_retries=0)


# ======================================================================
# SECTION 3: CONVERSATIONAL MEMORY
# ======================================================================
class ConversationMemory:
    """Stores the conversation so the model can "remember" earlier messages.

    The Chat Completions API is STATELESS: it does not remember anything between
    calls. Memory works by sending the earlier messages again with every request.
    To control cost and stay inside the context limit, only the last
    `max_turns` user+assistant pairs are sent (a sliding window). The system prompt
    is always kept at the start.
    """

    def __init__(self, system_prompt: str = SYSTEM_PROMPT, max_turns: int = MAX_HISTORY_TURNS):
        self.system_message = {"role": "system", "content": system_prompt}
        self.max_turns = max_turns
        self.history: list[dict] = []  # full list of user/assistant messages

    def add_user(self, content: str) -> None:
        self.history.append({"role": "user", "content": content})

    def add_assistant(self, content: str) -> None:
        self.history.append({"role": "assistant", "content": content})

    def remove_last_user(self) -> None:
        """Undo the last user message (used when the API call fails)."""
        if self.history and self.history[-1]["role"] == "user":
            self.history.pop()

    def get_messages(self) -> list[dict]:
        """Messages to send to the API: system prompt + the most recent turns."""
        window = self.history[-self.max_turns * 2:] if self.max_turns > 0 else []
        return [self.system_message] + window

    def clear(self) -> None:
        self.history = []

    def turn_count(self) -> int:
        """Number of completed user->assistant exchanges."""
        return sum(1 for m in self.history if m["role"] == "assistant")

    def save(self, path: str) -> None:
        """Save the conversation to a JSON file (useful for documentation)."""
        data = {
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "system_prompt": self.system_message["content"],
            "history": self.history,
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def load(self, path: str) -> None:
        """Load a conversation saved earlier with save()."""
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self.system_message = {"role": "system", "content": data["system_prompt"]}
        self.history = data["history"]


# ======================================================================
# SECTION 4: DEMO CLIENT (no API key needed)
# ======================================================================
class DemoClient:
    """A tiny stand-in for the OpenAI client, used only when no API key is set.

    It lets the program flow (memory, commands, error handling) be demonstrated
    offline. Its replies are NOT AI answers and always start with [DEMO MODE].
    """

    def __init__(self):
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    @staticmethod
    def _create(model, messages, **kwargs):
        user_msgs = [m["content"] for m in messages if m["role"] == "user"]
        reply = (f"[DEMO MODE - no API call was made] You asked: '{user_msgs[-1]}'. "
                 f"I can see {len(user_msgs) - 1} earlier question(s) in my memory.")
        if len(user_msgs) > 1:
            reply += f" Your first question was: '{user_msgs[0]}'."
        message = SimpleNamespace(content=reply)
        choice = SimpleNamespace(message=message, finish_reason="stop")
        usage = SimpleNamespace(prompt_tokens=0, completion_tokens=0, total_tokens=0)
        return SimpleNamespace(choices=[choice], usage=usage, model="demo")


# ======================================================================
# SECTION 5: THE CHAT ASSISTANT (single-turn, multi-turn, exception handling)
# ======================================================================
class ChatError(Exception):
    """A friendly, user-facing error raised after the API call finally fails."""


AUTH_ERROR_MESSAGE = ("Authentication failed: the API key is invalid or revoked. "
                      "Check the GEMINI_API_KEY / OPENAI_API_KEY secret.")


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


_last_call_time = [0.0]  # shared by all assistants, used to space out API calls


class StudyBuddyChat:
    """StudyBuddy assistant built on the Chat Completions API (Gemini or OpenAI)."""

    def __init__(self, client, provider: str = "openai", model: str | None = None,
                 system_prompt: str = SYSTEM_PROMPT,
                 max_turns: int = MAX_HISTORY_TURNS, temperature: float = TEMPERATURE,
                 max_tokens: int = MAX_COMPLETION_TOKENS, max_retries: int = MAX_RETRIES,
                 sleep_fn=time.sleep):
        settings = PROVIDER_SETTINGS[provider]
        self.client = client
        self.provider = provider
        self.model = model or settings["model"]
        self.min_interval = settings["min_interval"]
        self.rate_limit_wait = settings["rate_limit_wait"]
        self.server_error_wait = settings["server_error_wait"]
        self.system_prompt = system_prompt
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.max_retries = max_retries
        self.memory = ConversationMemory(system_prompt, max_turns)
        self.total_tokens = 0          # running total of tokens used (cost awareness)
        self.last_error: str | None = None
        self._sleep = sleep_fn         # replaced by a no-op in unit tests

    # ---------------- low-level API call with exception handling ----------------
    def _call_api(self, messages: list[dict]) -> str:
        """Send messages to the API and return the reply text.

        Temporary problems (rate limit, timeout, network, server error) are retried
        with exponential back-off: wait 1 s, 2 s, 4 s ...
        Permanent problems (wrong key, wrong model, bad request) fail immediately.
        """
        params = {"model": self.model, "messages": messages, "temperature": self.temperature}
        if self.provider == "openai":
            params["max_completion_tokens"] = self.max_tokens

        reason = "unknown error"
        for attempt in range(1, max(1, self.max_retries) + 1):
            self._wait_for_rate_limit()
            try:
                response = self.client.chat.completions.create(**params)
                # Track token usage (each API call costs tokens = money).
                if getattr(response, "usage", None):
                    self.total_tokens += response.usage.total_tokens or 0

                choice = response.choices[0]
                text = (choice.message.content or "").strip()
                if not text:
                    raise ChatError("The model returned an empty reply. Please rephrase your question.")
                if choice.finish_reason == "length":
                    text += "\n\n(Reply cut short because of the length limit. Type 'continue' for more.)"
                return text

            # ---- Permanent errors: retrying will not help ----
            except openai.AuthenticationError:
                raise ChatError(AUTH_ERROR_MESSAGE) from None
            except openai.PermissionDeniedError:
                raise ChatError("Permission denied: this key cannot use the requested model.") from None
            except openai.NotFoundError:
                raise ChatError(f"Model '{self.model}' was not found. Check the model name.") from None
            except openai.BadRequestError as err:
                detail = _error_text(err)
                if "api key" in detail.lower() or "api_key" in detail.lower():
                    raise ChatError(AUTH_ERROR_MESSAGE) from None  # Gemini reports bad keys as 400
                if "model" in detail.lower() and "not found" in detail.lower():
                    raise ChatError(f"Model '{self.model}' was not found. Check the model name.") from None
                raise ChatError(f"Bad request (e.g. message too long or invalid setting): "
                                f"{_error_detail(err)}") from None

            # ---- Rate limit: retry, unless the account has no credit left ----
            except openai.RateLimitError as err:
                if getattr(err, "code", None) == "insufficient_quota":
                    raise ChatError("Your OpenAI account has no credit/quota left. "
                                    "Add billing credit or use another key.") from None
                reason = f"rate limit reached ({_error_detail(err)})"

            # ---- Temporary errors: retry ----
            except (openai.APITimeoutError, openai.APIConnectionError):
                reason = "network problem or timeout"
            except openai.InternalServerError as err:
                reason = f"server busy/error at the API provider ({_error_detail(err)})"
            except openai.APIError as err:  # any other API error
                raise ChatError(f"Unexpected API error: {getattr(err, 'message', err)}") from None

            # Reaching here means a temporary error happened.
            if attempt < self.max_retries:
                wait = 2 ** (attempt - 1)
                if reason.startswith("rate limit"):
                    wait = max(wait, self.rate_limit_wait * attempt)
                elif reason.startswith("server"):
                    wait = max(wait, self.server_error_wait * attempt)
                print(f"[retry] {reason}; attempt {attempt}/{self.max_retries} failed. "
                      f"Retrying in {wait}s...")
                self._sleep(wait)

        raise ChatError(f"Request failed after {self.max_retries} attempts ({reason}). "
                        "Please try again in a moment.")

    def _wait_for_rate_limit(self) -> None:
        """Free tiers allow only a few requests per minute, so keep a minimum gap
        between calls (7 s for Gemini, none for OpenAI)."""
        gap = time.monotonic() - _last_call_time[0]
        if self.min_interval and gap < self.min_interval:
            self._sleep(self.min_interval - gap)
        _last_call_time[0] = time.monotonic()

    # ---------------- input validation ----------------
    @staticmethod
    def _validate(user_message) -> str:
        if not isinstance(user_message, str) or not user_message.strip():
            raise ChatError("Please type a question - the message was empty.")
        if len(user_message) > MAX_INPUT_CHARS:
            raise ChatError(f"Message too long ({len(user_message)} characters). "
                            f"Please keep it under {MAX_INPUT_CHARS}.")
        return user_message.strip()

    # ---------------- 1) SINGLE-TURN ----------------
    def ask_once(self, question: str) -> str:
        """Single-turn: send ONE question with the system prompt and NO history.

        Every call is independent - the assistant will not remember it later.
        """
        self.last_error = None
        try:
            question = self._validate(question)
            messages = [{"role": "system", "content": self.system_prompt},
                        {"role": "user", "content": question}]
            return self._call_api(messages)
        except ChatError as err:
            self.last_error = str(err)
            return f"⚠️ {err}"

    # ---------------- 2) MULTI-TURN WITH MEMORY ----------------
    def chat(self, user_message: str) -> str:
        """Multi-turn: the question is added to memory and the whole recent
        conversation is sent, so the assistant can refer to earlier messages."""
        self.last_error = None
        try:
            user_message = self._validate(user_message)
            self.memory.add_user(user_message)
            reply = self._call_api(self.memory.get_messages())
            self.memory.add_assistant(reply)
            return reply
        except ChatError as err:
            # Roll back so a failed question does not stay in memory without an answer.
            self.memory.remove_last_user()
            self.last_error = str(err)
            return f"⚠️ {err}"

    def reset(self) -> None:
        """Forget the conversation (start a new chat)."""
        self.memory.clear()


# ---------------- choosing a model that is working right now ----------------
NON_CHAT_WORDS = ("embedding", "image", "tts", "audio", "veo", "imagen", "live", "omni",
                  "whisper", "dall-e", "moderation", "transcribe", "realtime", "search")


def list_models(client) -> list[str]:
    """Names of the chat models this API key can use (asks the provider's model list)."""
    names = {m.id.removeprefix("models/") for m in client.models.list()}
    return sorted(n for n in names if not any(w in n.lower() for w in NON_CHAT_WORDS))


def candidate_models(client, provider: str, preferred: str) -> list[str]:
    """The preferred model first, then other Gemini 'flash' models as back-ups."""
    if provider != "gemini":
        return [preferred]
    try:
        names = [n for n in list_models(client) if "flash" in n and n != preferred]
    except Exception:
        names = []

    def version(name):
        found = re.search(r"\d+(?:\.\d+)?", name)
        return float(found.group()) if found else 0.0

    is_test = lambda n: "preview" in n or "exp" in n  # noqa: E731
    stable = sorted([n for n in names if not is_test(n) and "lite" not in n], key=version, reverse=True)
    lite = sorted([n for n in names if not is_test(n) and "lite" in n], key=version, reverse=True)
    previews = sorted([n for n in names if is_test(n)], key=version, reverse=True)
    return ([preferred] + stable + lite + previews)[:8]


def find_working_model(client, provider: str, preferred: str | None = None,
                       sleep_fn=time.sleep) -> str:
    """Send one short test message. Free models are sometimes overloaded, so if the
    preferred model does not answer, try the next one in candidate_models()."""
    preferred = preferred or PROVIDER_SETTINGS[provider]["model"]
    print("Checking that the model answers...")
    for name in candidate_models(client, provider, preferred):
        probe = StudyBuddyChat(client, provider=provider, model=name, max_retries=1, sleep_fn=sleep_fn)
        probe.ask_once("Reply with the single word: ready")
        if probe.last_error is None:
            if name != preferred:
                print(f"-> {preferred} is busy or unavailable right now, so using {name} instead.")
            else:
                print(f"-> {name} is working.")
            return name
        if probe.last_error == AUTH_ERROR_MESSAGE or "credit" in probe.last_error:
            raise ChatError(probe.last_error)  # the key is the problem, not the model
        print(f"   {name}: not available ({probe.last_error})")
    raise ChatError("No model answered. The free servers may be busy - wait a few minutes and "
                    "try again, or set GEMINI_MODEL to a model from option 4 / --list-models.")


# ======================================================================
# SECTION 6: INTERACTIVE COMMAND-LINE APP
# ======================================================================
HELP_TEXT = """Commands:
  /help     show this help
  /history  show the conversation so far
  /reset    forget the conversation and start again
  /save     save the conversation to a JSON file
  /tokens   show total tokens used
  /exit     quit"""


def ask_key_if_missing(key: str | None) -> str | None:
    """If no key was found and a person is at the keyboard, ask for it with hidden
    input (getpass). The key is only kept in memory for this run, never saved."""
    if key or not sys.stdin.isatty():
        return key
    import getpass

    typed = getpass.getpass("Paste your Gemini (or OpenAI) API key - typing is hidden, "
                            "not saved - or press Enter for demo mode: ").strip()
    return typed or None


def show_models() -> None:
    """Print the models available for the key (option 4 in run_lab2.bat)."""
    key = ask_key_if_missing(load_api_key())
    if not key:
        print("No API key - cannot list models.")
        return
    provider = detect_provider(key)
    try:
        names = list_models(create_client(key, provider=provider))
    except openai.APIError as err:
        print(f"Could not list models: {getattr(err, 'message', err)}")
        return
    current = PROVIDER_SETTINGS[provider]["model"]
    print(f"\nChat models your {provider} key can use ({len(names)}):")
    for name in names:
        print(f"  {'*' if name == current else ' '} {name}")
    print(f"\n* = model used now ({current}).")
    env_name = "GEMINI_MODEL" if provider == "gemini" else "OPENAI_MODEL"
    print(f"To use another one, add the line {env_name}=<name> to a .env file in this folder.")
    print("Free-tier limits per model: https://aistudio.google.com/rate-limit")


def build_assistant() -> StudyBuddyChat:
    """Create the assistant with a real client, or fall back to demo mode."""
    key = ask_key_if_missing(load_api_key())
    try:
        client = create_client(key)
        provider = detect_provider(key)
        print(f"API key loaded ({mask_key(key)}). Provider: {provider}")
        model = find_working_model(client, provider)
        return StudyBuddyChat(client, provider=provider, model=model)
    except ChatError as err:
        print(f"[warning] {err}\n[warning] Starting in DEMO MODE (no real AI replies).")
        return StudyBuddyChat(DemoClient(), model="demo")
    except MissingAPIKeyError as err:
        print(f"[warning] {err}\n[warning] Starting in DEMO MODE (no real AI replies).")
        return StudyBuddyChat(DemoClient(), model="demo")


def main() -> None:
    if "--list-models" in sys.argv:
        show_models()
        return
    print("=" * 60)
    print(" StudyBuddy - your exam prep assistant (type /help) ")
    print("=" * 60)
    bot = build_assistant()

    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (KeyboardInterrupt, EOFError):  # Ctrl+C or Ctrl+D
            print("\nGoodbye! All the best for your exams.")
            break

        command = user_input.lower()
        if command in ("/exit", "/quit", "exit", "quit"):
            print("Goodbye! All the best for your exams.")
            break
        if command == "/help":
            print(HELP_TEXT)
            continue
        if command == "/reset":
            bot.reset()
            print("Memory cleared. Let's start fresh!")
            continue
        if command == "/history":
            if not bot.memory.history:
                print("(no messages yet)")
            for m in bot.memory.history:
                print(f"{m['role'].upper():>9}: {m['content']}")
            continue
        if command == "/tokens":
            print(f"Total tokens used: {bot.total_tokens}")
            continue
        if command == "/save":
            path = f"conversation_{datetime.now():%Y%m%d_%H%M%S}.json"
            try:
                bot.memory.save(path)
                print(f"Saved to {path}")
            except OSError as err:  # file-system problems
                print(f"Could not save: {err}")
            continue

        print(f"\nStudyBuddy: {bot.chat(user_input)}")


if __name__ == "__main__":
    try:
        main()
    except Exception as err:  # last safety net so the app never shows a raw traceback
        print(f"Unexpected error: {err}")
        sys.exit(1)
