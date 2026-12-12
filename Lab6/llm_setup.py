"""
llm_setup.py - connects the crew to a free LLM.

The lab sheet uses Ollama (a model downloaded to the laptop). This lab uses the free
Groq API instead: nothing to download (llama3.2 is about 2 GB), much faster answers,
and it works on any laptop. The key is read from the .env file, never from the code.

Ollama and Gemini still work: put LLM_PROVIDER=ollama (or gemini) in .env.

    GROQ_API_KEY=gsk_...          # free key from https://console.groq.com/keys
    GROQ_MODEL=llama-3.3-70b-versatile   # optional, otherwise chosen automatically
"""

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv  # installed together with CrewAI
from crewai import LLM

HERE = Path(__file__).resolve().parent

# Groq models we try, best first. The first one your key can use is chosen.
# llama-3.3-70b follows CrewAI's "Thought / Action / Final Answer" format very reliably.
GROQ_MODELS = [
    "llama-3.3-70b-versatile",
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "llama-3.1-8b-instant",
]
GROQ_URL = "https://api.groq.com/openai/v1"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"

# Settings shared by every provider.
COMMON = {
    "temperature": 0.3,   # low = focused, repeatable answers
    "max_tokens": 3000,   # enough for a 14-day plan, protects the free-tier limits
    "timeout": 120,       # seconds to wait for one answer
}


class SetupError(Exception):
    """A configuration problem with a clear message for the user."""


def _key(name: str) -> str:
    """Read a key from the environment; ignore empty values and the .env.example placeholder."""
    value = os.getenv(name, "").strip()
    if not value or "your" in value.lower() or "paste" in value.lower():
        return ""
    return value


def groq_models(key: str) -> list[str]:
    """Ask Groq which models this key can use (GET /models)."""
    base = os.getenv("GROQ_BASE_URL", GROQ_URL).rstrip("/")
    request = urllib.request.Request(base + "/models", headers={"Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            data = json.load(response)
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise SetupError("Groq says the API key is invalid (401). Copy the key again "
                             "from https://console.groq.com/keys into .env") from e
        raise SetupError(f"Groq answered with HTTP {e.code} while listing models.") from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise SetupError(f"Cannot reach Groq ({e}). Check your internet connection.") from e
    return sorted(m["id"] for m in data.get("data", []))


def choose_provider() -> str:
    """LLM_PROVIDER from .env, otherwise the first provider that has a key, otherwise Ollama."""
    provider = os.getenv("LLM_PROVIDER", "").strip().lower()
    if provider:
        return provider
    if _key("GROQ_API_KEY"):
        return "groq"
    if _key("GEMINI_API_KEY"):
        return "gemini"
    return "ollama"


def make_llm() -> tuple[Callable[[], LLM], dict]:
    """Returns (new_llm, info). new_llm() creates a fresh CrewAI LLM object; info says which
    provider and model are used. Each agent gets its OWN LLM object, because CrewAI adds up
    usage_metrics per agent: one shared object would be counted once for every agent."""
    load_dotenv(HERE / ".env")
    provider = choose_provider()

    if provider == "groq":
        key = _key("GROQ_API_KEY")
        if not key:
            raise SetupError("No GROQ_API_KEY found. Create a free key at "
                             "https://console.groq.com/keys and put it in Lab6/.env "
                             "(or set LLM_PROVIDER=ollama to use a local model).")
        model = os.getenv("GROQ_MODEL", "").strip()
        if not model:
            available = groq_models(key)
            model = next((m for m in GROQ_MODELS if m in available), None)
            if model is None:
                raise SetupError("None of the usual Groq models is available for this key. "
                                 "Run: python lab6_crew.py --list-models and put one in GROQ_MODEL.")
        extra = {"base_url": os.environ["GROQ_BASE_URL"]} if os.getenv("GROQ_BASE_URL") else {}
        # "groq/<model>" makes CrewAI send the requests through LiteLLM to Groq.
        # num_retries: LiteLLM waits and tries again when the free tier says "too many requests".
        settings = dict(model=f"groq/{model}", api_key=key, num_retries=5, **COMMON, **extra)

    elif provider == "gemini":
        key = _key("GEMINI_API_KEY")
        if not key:
            raise SetupError("LLM_PROVIDER=gemini but no GEMINI_API_KEY in .env "
                             "(free key: https://aistudio.google.com/apikey).")
        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
        # Gemini's OpenAI-compatible address (the same trick as in Lab 2).
        settings = dict(model=f"openai/{model}", api_key=key, base_url=GEMINI_URL, **COMMON)

    elif provider == "ollama":
        # Exactly the setup from the lab sheet: ollama pull llama3.2
        model = os.getenv("OLLAMA_MODEL", "llama3.2").strip()
        base_url = os.getenv("OLLAMA_URL", "http://localhost:11434")
        settings = dict(model=f"ollama/{model}", base_url=base_url, **COMMON)

    else:
        raise SetupError(f"Unknown LLM_PROVIDER '{provider}'. Use groq, gemini or ollama.")

    def new_llm() -> LLM:
        return LLM(**settings)

    new_llm()  # build one now, so a wrong setting fails here and not in the middle of a run
    return new_llm, {"provider": provider, "model": model}
