"""Optional extension: a SEMANTIC function (prompt + LLM) that writes a short summary of the insights.

Everything else in this lab is native Python. This step only runs when it is switched on (--ai) and
a local model is available. Default: Ollama on this computer (free, no API key), e.g.
    ollama pull llama3.2      (then keep Ollama running)
Any OpenAI-compatible server also works, set with environment variables:
    LLM_BASE_URL   default http://localhost:11434/v1   (Ollama)
    LLM_MODEL      default llama3.2
    LLM_API_KEY    default "ollama" (Ollama ignores it)
If the model cannot be reached, the chain skips this step and still writes the full report.
"""
from __future__ import annotations

import os

SUMMARY_PROMPT = """You are a data analyst. Below are the findings of an automated exploratory data analysis
of the dataset "{{$dataset}}".
Write a short summary (4 to 6 sentences) for a non-technical reader: what the data contains, how good its
quality was, the most important patterns, and one recommended next step.
Use ONLY the facts listed below. Do not invent numbers.

Findings:
{{$insights}}
"""


def ai_settings() -> dict:
    return {
        "base_url": os.getenv("LLM_BASE_URL", "http://localhost:11434/v1"),
        "model": os.getenv("LLM_MODEL", "llama3.2"),
        "api_key": os.getenv("LLM_API_KEY", "ollama"),
    }


def add_ai_summary_function(kernel) -> str:
    """Register the LLM service and the semantic function 'AIAnalyst.write_summary' in the kernel."""
    from openai import AsyncOpenAI
    from semantic_kernel.connectors.ai.open_ai import OpenAIChatCompletion, OpenAIChatPromptExecutionSettings

    cfg = ai_settings()
    client = AsyncOpenAI(base_url=cfg["base_url"], api_key=cfg["api_key"], timeout=90, max_retries=0)
    kernel.add_service(OpenAIChatCompletion(ai_model_id=cfg["model"], async_client=client, service_id="local_llm"))
    kernel.add_function(
        plugin_name="AIAnalyst",
        function_name="write_summary",
        description="Semantic function: a local LLM writes a short plain-language summary of the EDA insights.",
        prompt=SUMMARY_PROMPT,
        prompt_execution_settings=OpenAIChatPromptExecutionSettings(service_id="local_llm", temperature=0.2,
                                                                    max_tokens=400),
    )
    return f"model '{cfg['model']}' at {cfg['base_url']}"
