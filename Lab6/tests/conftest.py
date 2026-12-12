"""Shared test setup: a fake Groq server, a temporary working folder, no real key."""
import os
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB), str(LAB / "tests")]
os.environ["LAB6_PAUSE_SECONDS"] = "0"

import fake_llm  # noqa: E402


@pytest.fixture(scope="session")
def fake_server():
    server = fake_llm.start()
    yield f"http://127.0.0.1:{server.server_port}/openai/v1"
    server.shutdown()


@pytest.fixture
def groq_env(fake_server, tmp_path, monkeypatch):
    """Point the crew at the fake server and run inside an empty temporary folder."""
    for name in ("LLM_PROVIDER", "GROQ_MODEL", "GEMINI_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_key")
    monkeypatch.setenv("GROQ_BASE_URL", fake_server)
    monkeypatch.setattr("llm_setup.HERE", tmp_path)  # do not read the real Lab6/.env
    import lab6_crew
    monkeypatch.chdir(tmp_path)
    (tmp_path / "outputs").mkdir()
    for name in ("job_post.txt", "riya_profile.txt"):
        (tmp_path / name).write_text((LAB / "data" / name).read_text(encoding="utf-8"), encoding="utf-8")
    fake_llm.REQUESTS.clear()
    return tmp_path
