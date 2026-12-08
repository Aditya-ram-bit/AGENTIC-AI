"""LLM service configuration for AutoGen: a free-tier API (Groq or Gemini) or a local model (Ollama).

The key is NEVER written in the code. It is read from (in this order): environment variables, the .env file
in this folder, Google Colab Secrets, or a hidden prompt. All providers are reached through their
OpenAI-compatible endpoint with AutoGen's OpenAIChatCompletionClient.
"""
from __future__ import annotations

import asyncio
import os
import re
import time
from pathlib import Path

from autogen_core.models import ModelInfo
from autogen_ext.models.openai import OpenAIChatCompletionClient

LAB_DIR = Path(__file__).resolve().parent

PROVIDERS = {
    "groq": {"key": "GROQ_API_KEY", "base_url": "https://api.groq.com/openai/v1", "model_env": "GROQ_MODEL",
             "models": ["qwen/qwen3.8-27b", "openai/gpt-oss-120b", "openai/gpt-oss-20b", "llama-3.3-70b-versatile"],
             "min_interval": 2.5},
    "gemini": {"key": "GEMINI_API_KEY", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
               "model_env": "GEMINI_MODEL", "models": ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-2.5-flash"],
               "min_interval": 4.5},
    "openai": {"key": "OPENAI_API_KEY", "base_url": None, "model_env": "OPENAI_MODEL", "models": ["gpt-4o-mini"],
               "min_interval": 0.5},
    "ollama": {"key": None, "base_url": "http://localhost:11434/v1", "model_env": "OLLAMA_MODEL",
               "models": ["qwen2.5", "llama3.2"], "min_interval": 0.0},
}

# Capabilities AutoGen needs to know for models it does not recognise (all of the above support tool calling).
MODEL_INFO = ModelInfo(vision=False, function_calling=True, json_output=True, family="unknown",
                       structured_output=False, multiple_system_messages=False)


class ConfigError(RuntimeError):
    """No usable LLM configuration (missing key, unknown provider)."""


def _read_dotenv() -> dict:
    path = LAB_DIR / ".env"
    if not path.exists():
        return {}
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def _colab_secret(name: str) -> str | None:
    try:
        from google.colab import userdata  # type: ignore
        return userdata.get(name)
    except Exception:  # noqa: BLE001 - not in Colab, or secret missing
        return None


def find_key(name: str) -> str | None:
    value = os.getenv(name) or _read_dotenv().get(name) or _colab_secret(name)
    if value and "your" not in value.lower():          # ignore the placeholder in .env.example
        return value.strip()
    return None


def detect_provider(key: str) -> str:
    return "groq" if key.startswith("gsk_") else "openai" if key.startswith("sk-") else "gemini"


def mask(key: str | None) -> str:
    return "none" if not key else f"{key[:4]}...{key[-4:]}"


def resolve(provider: str | None = None, ask: bool = True) -> dict:
    """Decide provider, key, base URL and model. Raises ConfigError with a clear message if impossible."""
    provider = (provider or os.getenv("LLM_PROVIDER") or "").lower() or None
    if provider and provider not in PROVIDERS:
        raise ConfigError(f"Unknown provider '{provider}'. Use one of: {', '.join(PROVIDERS)}.")
    key = None
    if provider == "ollama":
        key = "ollama"
    elif provider:
        key = find_key(PROVIDERS[provider]["key"])
    else:
        for name in ("groq", "gemini", "openai"):
            key = find_key(PROVIDERS[name]["key"])
            if key:
                provider = name
                break
    if not key and ask:
        try:
            import getpass
            key = getpass.getpass("Paste a free Groq key (gsk_...) or Gemini key (hidden, Enter to cancel): ").strip()
        except (EOFError, KeyboardInterrupt, Exception):  # noqa: BLE001 - no terminal (e.g. tests)
            key = ""
        provider = detect_provider(key) if key else provider
    if not key:
        raise ConfigError("No API key found. Put GROQ_API_KEY=gsk_... in the .env file of this folder "
                          "(free key: https://console.groq.com/keys), or run a local model with Ollama and "
                          "set LLM_PROVIDER=ollama.")
    settings = PROVIDERS[provider]
    return {"provider": provider, "key": key, "base_url": settings["base_url"],
            "model": os.getenv(settings["model_env"]) or None, "candidates": settings["models"],
            "min_interval": settings["min_interval"]}


def choose_model(cfg: dict) -> str:
    """Use the model from the environment, else the first preferred model the key can access."""
    if cfg["model"]:
        return cfg["model"]
    try:
        from openai import OpenAI
        client = OpenAI(api_key=cfg["key"], base_url=cfg["base_url"], timeout=15, max_retries=1)
        offered = {m.id.removeprefix("models/") for m in client.models.list()}
        for model in cfg["candidates"]:
            if model in offered:
                return model
    except Exception:  # noqa: BLE001 - listing is optional (e.g. Ollama offline); fall back to the first choice
        pass
    return cfg["candidates"][0]


class PacedClient(OpenAIChatCompletionClient):
    """OpenAI-compatible client that (1) leaves a gap between calls, so free-tier rate limits are not hit,
    and (2) removes <think>...</think> reasoning that some models put in their answer."""

    def __init__(self, min_interval: float = 0.0, **kwargs):
        super().__init__(**kwargs)
        self._min_interval = min_interval
        self._last_call = 0.0
        self._lock = asyncio.Lock()

    async def create(self, *args, **kwargs):
        async with self._lock:
            wait = self._last_call + self._min_interval - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_call = time.monotonic()
        result = await super().create(*args, **kwargs)
        if isinstance(result.content, str) and "<think>" in result.content:
            result = result.model_copy(update={"content": re.sub(r"<think>.*?</think>", "", result.content,
                                                                 flags=re.S).strip()})
        return result


def create_client(provider: str | None = None, ask: bool = True) -> tuple[PacedClient, dict]:
    cfg = resolve(provider, ask)
    cfg["model"] = choose_model(cfg)
    kwargs = {"model": cfg["model"], "api_key": cfg["key"], "model_info": MODEL_INFO, "temperature": 0.2,
              "max_retries": 4, "timeout": 90}
    if cfg["base_url"]:
        kwargs["base_url"] = cfg["base_url"]
    client = PacedClient(min_interval=cfg["min_interval"], **kwargs)
    info = {"provider": cfg["provider"], "model": cfg["model"], "key": mask(cfg["key"] if cfg["provider"] != "ollama"
                                                                            else None)}
    return client, info
