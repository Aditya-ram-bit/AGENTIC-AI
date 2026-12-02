"""
StudyBuddy – Lab 2: OpenAI API Integration with Python for Chat Completions
===========================================================================
Course   : BDA403-6N – Agentic AI (B.Sc. Data Science)
Purpose  : A command-line / notebook AI study assistant built on the OpenAI
           Chat Completions API. It continues the "StudyBuddy" persona from Lab 1.

Features
--------
1. Secure API-key loading (Google Colab Secrets -> environment variable / .env file).
   The key is NEVER written in the code and NEVER printed in full.
2. Single-turn conversation  -> ask_once()  (no memory, every question is independent)
3. Multi-turn conversation   -> chat()      (remembers earlier messages)
4. Conversational memory     -> ConversationMemory class with a sliding window
5. Exception handling        -> friendly messages + automatic retry with back-off
6. Demo mode                 -> runs without a key, every reply is clearly marked [DEMO MODE]

Run from a terminal:
    export OPENAI_API_KEY="sk-..."        (Windows PowerShell: $env:OPENAI_API_KEY="sk-...")
    python studybuddy_chat.py
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime
from types import SimpleNamespace

import openai
from openai import OpenAI

# ======================================================================
# SECTION 1: CONFIGURATION
# ======================================================================
# Model can be changed without editing code: set the OPENAI_MODEL variable.
MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")  # cheap, fast, supports Chat Completions
TEMPERATURE = 0.5             # 0 = very focused/deterministic, 1 = more creative
MAX_COMPLETION_TOKENS = 600   # upper limit on the length of each reply
MAX_HISTORY_TURNS = 10        # memory window: last 10 user+assistant pairs are sent
MAX_RETRIES = 3               # attempts for temporary errors (rate limit, network)
REQUEST_TIMEOUT = 30          # seconds to wait for the API before giving up
MAX_INPUT_CHARS = 4000        # reject extremely long user messages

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


def load_api_key() -> str | None:
    """Return the OpenAI API key without ever hard-coding it.

    Search order:
      1. Google Colab Secrets (key icon in the left sidebar, name: OPENAI_API_KEY)
      2. Environment variable OPENAI_API_KEY (optionally loaded from a local .env file)
    Returns None if no key is found.
    """
    # 1) Google Colab Secrets – only works inside Colab.
    try:
        from google.colab import userdata  # type: ignore

        key = userdata.get("OPENAI_API_KEY")
        if key:
            return key.strip()
    except ImportError:
        pass  # Not running in Colab: continue to the next option.
    except Exception as err:  # e.g. secret missing or "Notebook access" switched off
        print(f"[info] Colab secret not available ({type(err).__name__}). "
              "Checking environment variables...")

    # 2) .env file (optional) + environment variable.
    try:
        from dotenv import load_dotenv  # type: ignore

        load_dotenv()  # reads OPENAI_API_KEY=... from a local .env file if present
    except ImportError:
        pass  # python-dotenv is optional

    key = os.getenv("OPENAI_API_KEY")
    return key.strip() if key else None


def mask_key(key: str) -> str:
    """Show only the first 5 and last 4 characters, e.g. 'sk-pr...9f3a'."""
    if not key or len(key) < 12:
        return "****"
    return f"{key[:5]}...{key[-4:]}"


def create_client(api_key: str | None = None) -> OpenAI:
    """Create the OpenAI client. Raises MissingAPIKeyError if no key is available."""
    key = api_key or load_api_key()
    if not key:
        raise MissingAPIKeyError(
            "OPENAI_API_KEY not found. In Colab add it under Secrets (key icon); "
            "on your computer set it as an environment variable or in a .env file."
        )
    # max_retries=0 because this program implements its own retry logic (Section 5).
    return OpenAI(api_key=key, timeout=REQUEST_TIMEOUT, max_retries=0)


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


class StudyBuddyChat:
    """StudyBuddy assistant built on the OpenAI Chat Completions API."""

    def __init__(self, client, model: str = MODEL, system_prompt: str = SYSTEM_PROMPT,
                 max_turns: int = MAX_HISTORY_TURNS, temperature: float = TEMPERATURE,
                 max_tokens: int = MAX_COMPLETION_TOKENS, max_retries: int = MAX_RETRIES,
                 sleep_fn=time.sleep):
        self.client = client
        self.model = model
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
        reason = "unknown error"
        for attempt in range(1, max(1, self.max_retries) + 1):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=self.temperature,
                    max_completion_tokens=self.max_tokens,
                )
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
                raise ChatError("Authentication failed: the API key is invalid or revoked. "
                                "Check the OPENAI_API_KEY secret.") from None
            except openai.PermissionDeniedError:
                raise ChatError("Permission denied: this key cannot use the requested model.") from None
            except openai.NotFoundError:
                raise ChatError(f"Model '{self.model}' was not found. Check the model name.") from None
            except openai.BadRequestError as err:
                raise ChatError(f"Bad request (e.g. message too long or invalid setting): "
                                f"{getattr(err, 'message', err)}") from None

            # ---- Rate limit: retry, unless the account has no credit left ----
            except openai.RateLimitError as err:
                if getattr(err, "code", None) == "insufficient_quota":
                    raise ChatError("Your OpenAI account has no credit/quota left. "
                                    "Add billing credit or use another key.") from None
                reason = "rate limit reached"

            # ---- Temporary errors: retry ----
            except (openai.APITimeoutError, openai.APIConnectionError):
                reason = "network problem or timeout"
            except openai.InternalServerError:
                reason = "OpenAI server error"
            except openai.APIError as err:  # any other API error
                raise ChatError(f"Unexpected API error: {getattr(err, 'message', err)}") from None

            # Reaching here means a temporary error happened.
            if attempt < self.max_retries:
                wait = 2 ** (attempt - 1)
                print(f"[retry] {reason}; attempt {attempt}/{self.max_retries} failed. "
                      f"Retrying in {wait}s...")
                self._sleep(wait)

        raise ChatError(f"Request failed after {self.max_retries} attempts ({reason}). "
                        "Please check your internet connection and try again.")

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

    typed = getpass.getpass("Paste your OpenAI API key (typing is hidden, not saved) "
                            "or press Enter for demo mode: ").strip()
    return typed or None


def build_assistant() -> StudyBuddyChat:
    """Create the assistant with a real client, or fall back to demo mode."""
    key = ask_key_if_missing(load_api_key())
    try:
        client = create_client(key)
        print(f"API key loaded ({mask_key(key)}). Model: {MODEL}")
        return StudyBuddyChat(client)
    except MissingAPIKeyError as err:
        print(f"[warning] {err}\n[warning] Starting in DEMO MODE (no real AI replies).")
        return StudyBuddyChat(DemoClient(), model="demo")


def main() -> None:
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
