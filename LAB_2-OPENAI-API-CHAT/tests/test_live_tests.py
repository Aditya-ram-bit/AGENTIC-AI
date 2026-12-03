"""
Offline test of run_live_tests.py: the whole live-test flow runs against a fake
OpenAI client, so we know the report is produced correctly before spending credit.
Run:  python -m pytest -v
"""

import os
import sys
from types import SimpleNamespace

import openai

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import run_live_tests as lt  # noqa: E402
from test_studybuddy_chat import make_openai_error  # noqa: E402


class SmartFakeClient:
    """Echoes every user message it was sent, so memory is visible in the reply."""

    def __init__(self, api_key="good-key", timeout=30, max_retries=0, base_url=None):
        self.api_key, self.timeout = api_key, timeout
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, model, messages, **kwargs):
        if "invalid" in self.api_key:
            # Gemini reports a wrong key as "400 Bad Request: API key not valid"
            raise make_openai_error(openai.BadRequestError, "API key not valid. Please pass a valid API key.")
        if self.timeout < 0.01:
            raise make_openai_error(openai.APITimeoutError)
        if model == "model-that-does-not-exist":
            raise make_openai_error(openai.NotFoundError)
        seen = " | ".join(m["content"] for m in messages if m["role"] == "user")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=f"I saw: {seen}"),
                                     finish_reason="stop")],
            usage=SimpleNamespace(total_tokens=5))


def test_full_live_test_flow_produces_report(tmp_path, monkeypatch):
    monkeypatch.setattr(lt.sb, "OpenAI", SmartFakeClient)
    monkeypatch.setattr(lt, "RESULTS_DIR", tmp_path)
    bot = lt.sb.StudyBuddyChat(SmartFakeClient(), provider="gemini", sleep_fn=lambda s: None)

    data = {"run_time": "now", "model": "fake"}
    data["single_turn"] = lt.test_single_turn(bot)
    data["multi_turn"] = lt.test_multi_turn(bot)
    data["exceptions"] = lt.test_exceptions(bot, "good-key", sleep_fn=lambda s: None)
    data["batch"] = lt.test_batch(bot)
    data["total_tokens"] = bot.total_tokens

    assert data["single_turn"]["no_memory_pass"] is True
    assert all(data["multi_turn"]["checks"].values())
    assert [c["pass"] for c in data["exceptions"]] == [True] * 5
    assert len(data["batch"]) == 7

    report = lt.build_report(data)
    assert "**Automatic checks passed:** 10/10" in report
    path = lt.save(data, report)
    assert path.exists() and (tmp_path / "lab2_results.json").exists()
