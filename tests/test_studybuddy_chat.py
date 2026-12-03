"""
Unit tests for studybuddy_chat.py
---------------------------------
These tests use a FAKE OpenAI client, so they run offline, cost nothing and need
no API key. They check memory, single-turn vs multi-turn behaviour and every
exception-handling path.

Run:  python -m pytest -v          (from the repository root folder)
"""

import os
import sys
from types import SimpleNamespace

import openai
import pytest

# Make the parent folder importable when running pytest from any directory.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import studybuddy_chat as sb  # noqa: E402


# ---------------------------------------------------------------- helpers
def make_openai_error(cls, message="error", code=None):
    """Create an OpenAI exception without a real HTTP response (works across SDK versions)."""
    err = cls.__new__(cls)
    Exception.__init__(err, message)
    err.message = message
    err.code = code
    return err


def fake_response(text, finish_reason="stop", tokens=10):
    message = SimpleNamespace(content=text)
    choice = SimpleNamespace(message=message, finish_reason=finish_reason)
    usage = SimpleNamespace(total_tokens=tokens)
    return SimpleNamespace(choices=[choice], usage=usage)


class FakeClient:
    """Mimics client.chat.completions.create(). `outcomes` is a list of
    replies (str) or exceptions, returned/raised one per call."""

    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = []  # the messages sent in each call
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, model, messages, **kwargs):
        self.calls.append([dict(m) for m in messages])
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return fake_response(outcome)


def make_bot(outcomes, **kwargs):
    client = FakeClient(outcomes)
    bot = sb.StudyBuddyChat(client, sleep_fn=lambda s: None, **kwargs)  # no real waiting
    return bot, client


# ---------------------------------------------------------------- API key handling
def test_load_api_key_from_environment(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "  sk-test-1234567890  ")
    assert sb.load_api_key() == "sk-test-1234567890"


def test_missing_key_raises_clear_error(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(sb, "load_api_key", lambda: None)
    with pytest.raises(sb.MissingAPIKeyError):
        sb.create_client()


def test_mask_key_hides_secret():
    masked = sb.mask_key("sk-test-abcdefghijklmnop9f3a")
    assert masked == "sk-te...9f3a"
    assert "abcdefghijklmnop" not in masked


# ---------------------------------------------------------------- single-turn
def test_ask_once_does_not_use_memory():
    bot, client = make_bot(["Answer 1", "Answer 2"])
    assert bot.ask_once("What is a list?") == "Answer 1"
    bot.ask_once("What is a tuple?")
    # Each call has only system + user, and nothing is stored in memory.
    assert len(client.calls[1]) == 2
    assert client.calls[1][0]["role"] == "system"
    assert bot.memory.history == []


# ---------------------------------------------------------------- multi-turn + memory
def test_chat_remembers_previous_turns():
    bot, client = make_bot(["Hi Aditya!", "Your exam is on Friday."])
    bot.chat("My name is Aditya and my DBMS exam is on Friday.")
    bot.chat("When is my exam?")
    second_call = client.calls[1]
    roles = [m["role"] for m in second_call]
    assert roles == ["system", "user", "assistant", "user"]
    assert "Friday" in second_call[1]["content"]
    assert bot.memory.turn_count() == 2


def test_memory_window_keeps_system_prompt_and_last_turns():
    memory = sb.ConversationMemory("SYSTEM", max_turns=2)
    for i in range(5):
        memory.add_user(f"q{i}")
        memory.add_assistant(f"a{i}")
    msgs = memory.get_messages()
    assert msgs[0] == {"role": "system", "content": "SYSTEM"}
    assert [m["content"] for m in msgs[1:]] == ["q3", "a3", "q4", "a4"]
    assert len(memory.history) == 10  # full history is still kept for saving


def test_reset_clears_memory():
    bot, _ = make_bot(["ok"])
    bot.chat("hello")
    bot.reset()
    assert bot.memory.history == []


def test_save_and_load_conversation(tmp_path):
    memory = sb.ConversationMemory("SYSTEM")
    memory.add_user("hi")
    memory.add_assistant("hello")
    path = tmp_path / "conv.json"
    memory.save(str(path))
    other = sb.ConversationMemory("OTHER")
    other.load(str(path))
    assert other.history == memory.history
    assert other.system_message["content"] == "SYSTEM"


# ---------------------------------------------------------------- input validation
@pytest.mark.parametrize("bad_input", ["", "   ", None])
def test_empty_input_is_rejected_without_api_call(bad_input):
    bot, client = make_bot([])
    reply = bot.chat(bad_input)
    assert reply.startswith("⚠️")
    assert client.calls == []


def test_too_long_input_is_rejected():
    bot, client = make_bot([])
    reply = bot.chat("x" * (sb.MAX_INPUT_CHARS + 1))
    assert "too long" in reply
    assert client.calls == []


# ---------------------------------------------------------------- exception handling
def test_authentication_error_is_not_retried():
    bot, client = make_bot([make_openai_error(openai.AuthenticationError)])
    reply = bot.chat("hi")
    assert "Authentication failed" in reply
    assert len(client.calls) == 1
    assert bot.memory.history == []  # failed question rolled back


def test_model_not_found_error():
    bot, _ = make_bot([make_openai_error(openai.NotFoundError)], model="wrong-model")
    assert "wrong-model" in bot.ask_once("hi")


def test_rate_limit_is_retried_then_succeeds():
    bot, client = make_bot([make_openai_error(openai.RateLimitError), "Success!"])
    assert bot.chat("hi") == "Success!"
    assert len(client.calls) == 2
    assert bot.memory.turn_count() == 1


def test_insufficient_quota_is_not_retried():
    error = make_openai_error(openai.RateLimitError, code="insufficient_quota")
    bot, client = make_bot([error])
    assert "no credit" in bot.chat("hi")
    assert len(client.calls) == 1


def test_connection_error_retried_until_max_attempts():
    errors = [make_openai_error(openai.APIConnectionError) for _ in range(3)]
    bot, client = make_bot(errors, max_retries=3)
    reply = bot.chat("hi")
    assert "failed after 3 attempts" in reply
    assert len(client.calls) == 3
    assert bot.last_error is not None


def test_timeout_then_success():
    bot, _ = make_bot([make_openai_error(openai.APITimeoutError), "Recovered"])
    assert bot.ask_once("hi") == "Recovered"


def test_token_usage_is_tracked():
    bot, _ = make_bot(["a", "b"])
    bot.chat("one")
    bot.chat("two")
    assert bot.total_tokens == 20


# ---------------------------------------------------------------- demo mode
def test_demo_client_is_clearly_labelled_and_uses_memory():
    bot = sb.StudyBuddyChat(sb.DemoClient(), model="demo")
    bot.chat("first question")
    reply = bot.chat("second question")
    assert reply.startswith("[DEMO MODE")
    assert "first question" in reply


# ---------------------------------------------------------------- Gemini provider
def test_provider_is_detected_from_key(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    assert sb.detect_provider("sk-proj-something") == "openai"
    assert sb.detect_provider("AIzaSyExampleGeminiKey") == "gemini"
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    assert sb.detect_provider("AIzaSyExampleGeminiKey") == "openai"


def test_gemini_key_is_preferred_and_client_uses_gemini_address(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaSyExampleGeminiKey")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-other")
    assert sb.load_api_key() == "AIzaSyExampleGeminiKey"
    client = sb.create_client("AIzaSyExampleGeminiKey")
    assert "generativelanguage.googleapis.com" in str(client.base_url)


def test_gemini_call_has_no_token_limit_and_waits_between_calls():
    waits = []
    client = FakeClient(["one", "two"])
    bot = sb.StudyBuddyChat(client, provider="gemini", sleep_fn=waits.append)
    sb._last_call_time[0] = 0.0
    bot.ask_once("first")
    bot.ask_once("second")  # comes immediately after the first -> must wait
    assert bot.model == sb.PROVIDER_SETTINGS["gemini"]["model"]
    assert waits and waits[-1] > 6
    seen = []
    client.chat.completions.create = lambda **kw: (seen.append(kw), fake_response("ok"))[1]
    bot.ask_once("third")
    assert "max_completion_tokens" not in seen[0]


def test_gemini_bad_key_400_is_reported_as_authentication_error():
    error = make_openai_error(openai.BadRequestError, "API key not valid. Please pass a valid API key.")
    bot, client = make_bot([error])
    assert "Authentication failed" in bot.chat("hi")
    assert len(client.calls) == 1


def test_list_models_keeps_only_chat_models():
    models = [SimpleNamespace(id=i) for i in
              ["models/gemini-3.8-flash", "models/gemini-embedding-2", "models/gemini-2.5-flash-image",
               "models/gemini-3.5-flash-lite"]]
    client = SimpleNamespace(models=SimpleNamespace(list=lambda: models))
    assert sb.list_models(client) == ["gemini-3.5-flash-lite", "gemini-3.8-flash"]


# ---------------------------------------------------------------- busy model fallback
def test_busy_default_model_falls_back_to_another_flash_model():
    names = ["models/gemini-3.8-flash", "models/gemini-3.6-flash", "models/gemini-3.5-flash-lite",
             "models/gemini-embedding-2"]
    used = []

    def create(model, messages, **kw):
        used.append(model)
        if model == "gemini-3.8-flash":
            raise make_openai_error(openai.InternalServerError, "The model is overloaded.")
        return fake_response("ready")

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)),
                             models=SimpleNamespace(list=lambda: [SimpleNamespace(id=n) for n in names]))
    chosen = sb.find_working_model(client, "gemini", "gemini-3.8-flash", sleep_fn=lambda s: None)
    assert chosen == "gemini-3.6-flash"
    assert used == ["gemini-3.8-flash", "gemini-3.6-flash"]


def test_bad_key_is_not_hidden_by_model_fallback():
    def create(model, messages, **kw):
        raise make_openai_error(openai.BadRequestError, "API key not valid.")

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)),
                             models=SimpleNamespace(list=lambda: []))
    with pytest.raises(sb.ChatError, match="Authentication failed"):
        sb.find_working_model(client, "gemini", "gemini-3.8-flash", sleep_fn=lambda s: None)


def test_server_error_shows_message_and_waits_longer_on_gemini():
    waits = []
    errors = [make_openai_error(openai.InternalServerError, "The model is overloaded.") for _ in range(3)]
    client = FakeClient(errors)
    bot = sb.StudyBuddyChat(client, provider="gemini", sleep_fn=waits.append)
    reply = bot.ask_once("hi")
    assert "The model is overloaded" in reply
    assert 10 in waits and 20 in waits


def test_gemini_bad_key_found_inside_error_body():
    # Real Gemini response seen in the live test: message is only "Error code: 400",
    # the reason is inside the body list.
    error = make_openai_error(openai.BadRequestError, "Error code: 400")
    error.body = [{"error": {"code": 400, "message": "API key not valid. Please pass a valid API key.",
                             "status": "INVALID_ARGUMENT"}}]
    bot, _ = make_bot([error])
    assert "Authentication failed" in bot.ask_once("hi")


def test_error_detail_reads_message_from_body():
    error = make_openai_error(openai.InternalServerError, "Error code: 503")
    error.status_code = 503
    error.body = [{"error": {"code": 503, "message": "The model is overloaded. Please try again later."}}]
    assert sb._error_detail(error) == "503: The model is overloaded. Please try again later."


# ---------------------------------------------------------------- Colab Secrets diagnostics
def _fake_colab(monkeypatch, secrets: dict, access_off=()):
    import types

    class SecretNotFoundError(Exception):
        pass

    class NotebookAccessError(Exception):
        pass

    def get(name):
        if name in access_off:
            raise NotebookAccessError(name)
        if name not in secrets:
            raise SecretNotFoundError(name)
        return secrets[name]

    colab = types.ModuleType("google.colab")
    colab.userdata = types.SimpleNamespace(get=get)
    google = types.ModuleType("google")
    google.colab = colab
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "google.colab", colab)
    for name in sb.KEY_NAMES:
        monkeypatch.delenv(name, raising=False)


def test_colab_secret_is_read(monkeypatch):
    _fake_colab(monkeypatch, {"GEMINI_API_KEY": " AIzaFromColab "})
    assert sb.load_api_key() == "AIzaFromColab"


def test_colab_google_api_key_name_also_works(monkeypatch):
    _fake_colab(monkeypatch, {"GOOGLE_API_KEY": "AIzaGoogleName"})
    assert sb.load_api_key() == "AIzaGoogleName"


def test_colab_notebook_access_off_is_explained(monkeypatch, capsys):
    _fake_colab(monkeypatch, {"GEMINI_API_KEY": "AIzaX"}, access_off=("GEMINI_API_KEY",))
    assert sb.load_api_key() is None
    assert "Notebook access' is OFF" in capsys.readouterr().out


def test_colab_missing_secret_is_explained(monkeypatch, capsys):
    _fake_colab(monkeypatch, {})
    assert sb.load_api_key() is None
    assert "No secret named GEMINI_API_KEY" in capsys.readouterr().out
