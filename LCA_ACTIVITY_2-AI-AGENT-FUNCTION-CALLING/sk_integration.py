"""
Activity 4 – Semantic Kernel integration for the Student Performance Agent
=========================================================================
* NATIVE functions  = normal Python code (exact maths, no AI, no API key needed)
* SEMANTIC function = a prompt template run by an LLM (natural-language interpretation)
Semantic Kernel (SK) registers both in one Kernel, so they can be invoked the same way
(kernel.invoke) and chained: native results -> semantic interpretation -> final report.

Run:  python sk_integration.py "Python: 85, Statistics: 65, Machine Learning: 90"
      (or option 4 in run_lca2.bat). Without an API key only the native part runs.
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
from typing import Annotated

from openai import AsyncOpenAI
from semantic_kernel import Kernel
from semantic_kernel.connectors.ai.open_ai import (OpenAIChatCompletion,
                                                   OpenAIChatPromptExecutionSettings)
from semantic_kernel.functions import KernelArguments, kernel_function

import student_agent as sa

SAMPLE_MARKS = "Python: 85, Statistics: 65, Machine Learning: 90"


# ======================================================================
# SECTION 1: NATIVE FUNCTIONS AS A SEMANTIC KERNEL PLUGIN
# ======================================================================
def parse_marks_text(text: str) -> list[dict]:
    """'Python: 85, Statistics: 65' -> [{'subject': 'Python', 'score': '85'}, ...]
    Accepts ':' or '=' between subject and mark, and ',' or ';' between subjects.
    The score is kept as text here; validate_marks() checks it properly."""
    items = []
    for part in re.split(r"[,;\n]+", text or ""):
        part = part.strip()
        if not part:
            continue
        match = (re.match(r"^(.*?)[\s]*[:=][\s]*(.+)$", part)          # "Maths: 56" / "Maths=56"
                 or re.match(r"^(.*?[^\s\d-])\s+(-?\d+(?:\.\d+)?)$", part))  # "Maths 56"
        if not match or not match.group(1).strip():
            raise sa.MarksError(f"Could not read '{part}'. Use the format 'Subject: mark', e.g. 'Maths: 56'.")
        items.append({"subject": match.group(1).strip(), "score": match.group(2).strip()})
    return items


def _safe(function, *args) -> str:
    """Run a native function and return JSON text (errors become {"error": ...})."""
    try:
        return json.dumps(function(*args))
    except sa.MarksError as err:
        return json.dumps({"error": str(err)})


class StudentPerformancePlugin:
    """The three native Python functions from student_agent.py, exposed to Semantic Kernel."""

    @kernel_function(name="calculate_mean", description="Calculate the average marks across all subjects.")
    def calculate_mean(self, marks: Annotated[str, "Marks as 'Subject: mark' pairs separated by commas"]
                       ) -> Annotated[str, "JSON with average_marks"]:
        return _safe(lambda m: sa.calculate_mean(parse_marks_text(m)), marks)

    @kernel_function(name="identify_weak_subject", description="Find the subject with the lowest marks.")
    def identify_weak_subject(self, marks: Annotated[str, "Marks as 'Subject: mark' pairs separated by commas"]
                              ) -> Annotated[str, "JSON with weakest_subject and lowest_marks"]:
        return _safe(lambda m: sa.identify_weak_subject(parse_marks_text(m)), marks)

    @kernel_function(name="calculate_percentage", description="Calculate total marks and overall percentage.")
    def calculate_percentage(self, marks: Annotated[str, "Marks as 'Subject: mark' pairs separated by commas"],
                             max_marks_per_subject: Annotated[str, "Maximum marks per subject"] = "100"
                             ) -> Annotated[str, "JSON with total and percentage"]:
        return _safe(lambda m, x: sa.calculate_percentage(parse_marks_text(m), x), marks, max_marks_per_subject)


# ======================================================================
# SECTION 2: SEMANTIC FUNCTION (prompt template run by the LLM)
# ======================================================================
INTERPRET_PROMPT = """You are a friendly academic advisor. Python functions have already analysed a student's marks.

Marks: {{$marks}}
Average marks: {{$average}}
Weakest subject: {{$weakest_subject}} ({{$lowest_marks}} marks)
Overall percentage: {{$percentage}}%

Write a short performance interpretation for the student:
1. One sentence summarising the overall performance.
2. One sentence about the weakest subject compared with the others.
3. Two practical study tips for the weakest subject.
Use simple English, at most 120 words, and do not change any number."""


def build_kernel(api_key: str | None = None, provider: str | None = None,
                 model: str | None = None) -> Kernel:
    """Create the Kernel, register the native plugin and (if a key is given) the AI service
    and the semantic function."""
    kernel = Kernel()
    kernel.add_plugin(StudentPerformancePlugin(), plugin_name="StudentPerformance")

    if api_key:
        provider = provider or sa.detect_provider(api_key)
        settings = sa.PROVIDER_SETTINGS[provider]
        client = AsyncOpenAI(api_key=api_key, base_url=settings["base_url"], max_retries=2)
        kernel.add_service(OpenAIChatCompletion(ai_model_id=model or settings["model"],
                                                async_client=client, service_id="free_llm"))
        execution = OpenAIChatPromptExecutionSettings(service_id="free_llm", temperature=0.4)
        if provider != "gemini":  # Gemini "thinking" can use up a token limit
            execution.max_tokens = 400
        kernel.add_function(plugin_name="AcademicReport", function_name="interpret_results",
                            description="Interpret the numerical marks analysis in plain English.",
                            prompt=INTERPRET_PROMPT, prompt_execution_settings=execution)
    return kernel


# ======================================================================
# SECTION 3: NATIVE + SEMANTIC -> FINAL REPORT
# ======================================================================
async def generate_report(kernel: Kernel, marks_text: str, max_marks: str = "100") -> dict:
    """1) kernel.invoke the three native functions, 2) pass their results to the semantic
    function, 3) combine everything into one report."""
    args = KernelArguments(marks=marks_text)
    mean = json.loads(str(await kernel.invoke(plugin_name="StudentPerformance",
                                              function_name="calculate_mean", arguments=args)))
    weak = json.loads(str(await kernel.invoke(plugin_name="StudentPerformance",
                                              function_name="identify_weak_subject", arguments=args)))
    pct = json.loads(str(await kernel.invoke(plugin_name="StudentPerformance",
                                             function_name="calculate_percentage",
                                             arguments=KernelArguments(marks=marks_text,
                                                                       max_marks_per_subject=max_marks))))
    native = {"calculate_mean": mean, "identify_weak_subject": weak, "calculate_percentage": pct}

    errors = [r["error"] for r in native.values() if "error" in r]
    if errors:
        report = f"⚠️ The marks could not be analysed: {errors[0]}"
        return {"marks": marks_text, "native": native, "interpretation": None, "report": report}

    interpretation = None
    if "AcademicReport" in kernel.plugins:
        try:
            result = await kernel.invoke(plugin_name="AcademicReport", function_name="interpret_results",
                                         arguments=KernelArguments(
                                             marks=marks_text, average=mean["average_marks"],
                                             weakest_subject=weak["weakest_subject"],
                                             lowest_marks=weak["lowest_marks"],
                                             percentage=pct["percentage"]))
            interpretation = str(result).strip()
        except Exception as err:  # free API busy, bad key, network...
            interpretation = f"(Semantic function could not run: {type(err).__name__}: {err})"
    else:
        interpretation = "(No API key: semantic interpretation skipped. Native functions ran without AI.)"

    report = "\n".join([
        "STUDENT PERFORMANCE REPORT",
        f"Marks: {marks_text}",
        f"Average marks: {mean['average_marks']} ({mean['number_of_subjects']} "
        f"subject{'s' if mean['number_of_subjects'] != 1 else ''})",
        f"Weakest subject: {weak['weakest_subject']} ({weak['lowest_marks']} marks)",
        f"Total: {pct['total_obtained']}/{pct['total_maximum']}  ->  {pct['percentage']}%",
        "",
        "Interpretation (semantic function):",
        interpretation,
    ])
    return {"marks": marks_text, "native": native, "interpretation": interpretation, "report": report}


# ======================================================================
# SECTION 4: COMMAND LINE
# ======================================================================
async def main_async(marks_text: str) -> dict:
    key = sa.ask_key_if_missing(sa.load_api_key())
    model = provider = None
    if key:
        provider = sa.detect_provider(key)
        try:
            model = sa.find_working_model(sa.create_client(key, provider), provider)
        except sa.AgentError as err:
            print(f"[warning] {err} - continuing with native functions only.")
            key = None
    kernel = build_kernel(key, provider, model)
    print(f"Kernel plugins: {list(kernel.plugins.keys())}")
    result = await generate_report(kernel, marks_text)
    print("\nNative function results (kernel.invoke):")
    for name, value in result["native"].items():
        print(f"  {name}: {value}")
    print("\n" + result["report"])
    return result


if __name__ == "__main__":
    asyncio.run(main_async(sys.argv[1] if len(sys.argv) > 1 else SAMPLE_MARKS))
