"""Semantic Kernel service wrapper: one object that owns the kernel, registers the plugins and runs
individual functions or whole function chains, with validation, error handling, tracing and saved outputs.

    wrapper = EDAServiceWrapper()
    wrapper.list_functions()                                    # what the kernel can do
    df = await wrapper.run_function("DataLoader", "load_dataset", source="penguins")   # one function
    result = await wrapper.run_chain("full_eda", "penguins")    # a whole chain
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

import pandas as pd
from semantic_kernel import Kernel
from semantic_kernel.exceptions import KernelInvokeException
from semantic_kernel.filters import FilterTypes, FunctionInvocationContext
from semantic_kernel.functions import KernelArguments

from chains import CHAINS, Chain
from plugins import BUILTIN_DATASETS, PLUGINS, EDAInputError
from plugins.common import OUTPUT_DIR, relativize, short_path, to_jsonable

logging.getLogger("semantic_kernel").setLevel(logging.CRITICAL)  # errors are reported by the wrapper instead


class EDAExecutionError(RuntimeError):
    """A function failed for a reason other than bad input (a bug or an unavailable service)."""


@dataclass
class StepRecord:
    number: int
    function: str            # "Plugin.function"
    inputs: dict             # parameter -> context name it came from
    output: str              # context name of the result
    status: str = "pending"  # completed | failed | skipped
    seconds: float = 0.0
    result: str = ""         # short description of the output
    error: str | None = None
    saved_as: list = field(default_factory=list)


@dataclass
class ChainResult:
    chain: str
    source: str
    status: str
    steps: list[StepRecord]
    context: dict
    output_dir: Path
    seconds: float
    error: str | None = None

    @property
    def insights(self) -> dict | None:
        return self.context.get("insights")

    @property
    def report(self) -> dict | None:
        return self.context.get("report")

    def to_dict(self) -> dict:
        """JSON-friendly summary (no DataFrames)."""
        return {
            "chain": self.chain, "source": self.source, "status": self.status, "error": self.error,
            "seconds": round(self.seconds, 3), "output_dir": short_path(self.output_dir),
            "steps": [asdict(s) for s in self.steps],
            "headline": (self.insights or {}).get("headline"),
            "insights": [i["text"] for i in (self.insights or {}).get("insights", [])],
            "recommendations": (self.insights or {}).get("recommendations", []),
            "ai_summary": self.context.get("ai_summary"),
            "report": short_path(self.report["html_path"]) if self.report else None,
        }


def describe(value: Any) -> str:
    """One line that says what a function returned (used for the intermediate results)."""
    if isinstance(value, pd.DataFrame):
        cols = ", ".join(map(str, value.columns[:6])) + (", ..." if value.shape[1] > 6 else "")
        return f"DataFrame {len(value):,} rows x {value.shape[1]} columns [{cols}]"
    if isinstance(value, dict) and "summary" in value:
        return str(value["summary"])
    text = str(value).strip().replace("\n", " ")
    return text[:160] + ("..." if len(text) > 160 else "")


class EDAServiceWrapper:
    """Wraps a Semantic Kernel instance and manages the execution of plugin functions and chains."""

    def __init__(self, output_root: Path | str = OUTPUT_DIR, enable_ai: bool = False, save_outputs: bool = True):
        self.kernel = Kernel()
        for plugin_name, plugin_class in PLUGINS.items():
            self.kernel.add_plugin(plugin_class(), plugin_name=plugin_name)
        self.kernel.add_filter(FilterTypes.FUNCTION_INVOCATION, self._invocation_filter)
        self.output_root = Path(output_root)
        self.save_outputs = save_outputs
        self.call_log: list[dict] = []    # every kernel call, recorded by the filter
        self.ai_status = "off (start with --ai to use a local LLM)"
        if enable_ai:
            from plugins.ai_narrative import add_ai_summary_function
            self.ai_status = "on: " + add_ai_summary_function(self.kernel)

    # ------------------------------------------------------------------ Semantic Kernel filter
    async def _invocation_filter(self, context: FunctionInvocationContext, next):
        """Runs around EVERY kernel function call: measures time and records success or failure."""
        start = time.perf_counter()
        entry = {"function": f"{context.function.plugin_name}.{context.function.name}",
                 "arguments": sorted(context.arguments.keys()) if context.arguments else []}
        try:
            await next(context)
            entry["status"] = "ok"
        except Exception as err:
            entry["status"] = f"error: {type(err).__name__}"
            raise
        finally:
            entry["seconds"] = round(time.perf_counter() - start, 4)
            self.call_log.append(entry)

    # ------------------------------------------------------------------ discovery
    def list_functions(self) -> list[dict]:
        """Every registered function with its description and parameters (read from the kernel itself)."""
        result = []
        for plugin_name, plugin in self.kernel.plugins.items():
            for name, fn in plugin.functions.items():
                result.append({
                    "plugin": plugin_name, "function": name, "kind": "semantic (LLM)" if fn.is_prompt else "native",
                    "description": fn.description,
                    "parameters": [{"name": p.name, "type": p.type_, "required": p.is_required,
                                    "default": p.default_value, "description": p.description}
                                   for p in fn.parameters],
                })
        return result

    @staticmethod
    def list_chains() -> dict:
        return {name: {"description": c.description,
                       "steps": [{"function": f"{s.plugin}.{s.function}", "inputs": s.inputs, "output": s.output,
                                  "purpose": s.purpose, "optional": s.optional} for s in c.steps]}
                for name, c in CHAINS.items()}

    # ------------------------------------------------------------------ one function
    async def run_function(self, plugin: str, function: str, **arguments) -> Any:
        """Execute ONE kernel function. Raises EDAInputError (bad input) or EDAExecutionError (other failure)."""
        if plugin not in self.kernel.plugins:
            raise EDAInputError(f"Unknown plugin '{plugin}'. Available: {', '.join(self.kernel.plugins)}.")
        if function not in self.kernel.plugins[plugin].functions:
            raise EDAInputError(f"Unknown function '{plugin}.{function}'. Available: "
                                f"{', '.join(self.kernel.plugins[plugin].functions)}.")
        try:
            result = await self.kernel.invoke(plugin_name=plugin, function_name=function,
                                              arguments=KernelArguments(**arguments))
        except KernelInvokeException as err:
            cause = err.__cause__ or err
            if isinstance(cause, EDAInputError):
                raise cause from None
            message = str(cause).splitlines()[0] if str(cause) else type(cause).__name__
            if "Parameter" in message and "required" in message:
                raise EDAInputError(f"{plugin}.{function}: {message}") from None
            raise EDAExecutionError(f"{plugin}.{function} failed: {type(cause).__name__}: {message}") from cause
        if self.kernel.plugins[plugin].functions[function].is_prompt:
            return str(result).strip()   # semantic functions return a chat message; keep its text
        return result.value

    def run_function_sync(self, plugin: str, function: str, **arguments) -> Any:
        return asyncio.run(self.run_function(plugin, function, **arguments))

    # ------------------------------------------------------------------ a chain
    async def run_chain(self, chain: str = "full_eda", source: str = "", *, output_dir: Path | str | None = None,
                        missing_strategy: str = "auto", outlier_action: str = "flag",
                        valid_ranges: dict | None = None,
                        on_step: Callable[[StepRecord, Chain], None] | None = None) -> ChainResult:
        """Execute every step of a chain in order. The output of each step is stored in the context and
        becomes the input of the next steps. Stops at the first failed (non-optional) step."""
        if chain not in CHAINS:
            raise EDAInputError(f"Unknown chain '{chain}'. Available: {', '.join(CHAINS)}.")
        definition = CHAINS[chain]
        source = str(source or "").strip()
        name = source.lower() if source.lower() in BUILTIN_DATASETS else Path(source).stem or "data"
        if valid_ranges is None and source.lower() in BUILTIN_DATASETS:
            valid_ranges = BUILTIN_DATASETS[source.lower()]["valid_ranges"]   # domain rules of the sample data
        out = Path(output_dir) if output_dir else self.output_root / re.sub(r"[^\w.-]+", "_", name) / chain
        context: dict[str, Any] = {
            "source": source, "output_dir": str(out), "chain_name": chain,
            # {} instead of None: Semantic Kernel cannot convert None into the dict parameter of clean_dataset
            "missing_strategy": missing_strategy, "outlier_action": outlier_action, "valid_ranges": valid_ranges or {},
        }
        if self.save_outputs:
            out.mkdir(parents=True, exist_ok=True)

        records, status, error, started = [], "completed", None, time.perf_counter()
        for number, step in enumerate(definition.steps, start=1):
            record = StepRecord(number, f"{step.plugin}.{step.function}", dict(step.inputs), step.output)
            records.append(record)
            t0 = time.perf_counter()
            try:
                if step.plugin not in self.kernel.plugins and step.optional:
                    raise EDAInputError(f"'{step.plugin}' is switched off. Run with --ai (and a local Ollama model) "
                                        "to include this step.")
                arguments = self._collect_inputs(step, context)
                value = await self.run_function(step.plugin, step.function, **arguments)
            except (EDAInputError, EDAExecutionError) as err:
                record.seconds = round(time.perf_counter() - t0, 3)
                record.error = str(err)
                if step.optional:
                    record.status = "skipped"
                    status = "completed_with_warnings"
                    if on_step:
                        on_step(record, definition)
                    continue
                record.status, status, error = "failed", "failed", f"Step {number} ({record.function}): {err}"
                if on_step:
                    on_step(record, definition)
                break
            context[step.output] = value                      # <- output becomes available to the next steps
            record.seconds = round(time.perf_counter() - t0, 3)
            record.status = "completed"
            record.result = describe(value)
            if self.save_outputs:
                record.saved_as = self._save(out, number, step.output, value)
            if on_step:
                on_step(record, definition)

        result = ChainResult(chain, source, status, records, context, out, time.perf_counter() - started, error)
        if self.save_outputs:
            self._write_trace(result)
        return result

    def run_chain_sync(self, chain: str = "full_eda", source: str = "", **options) -> ChainResult:
        return asyncio.run(self.run_chain(chain, source, **options))

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _lookup(context: dict, name: str):
        """'cleaned.data' -> context['cleaned']['data']."""
        value = context
        for part in name.split("."):
            if isinstance(value, dict) and part in value:
                value = value[part]
            else:
                raise KeyError(name)
        return value

    def _collect_inputs(self, step, context) -> dict:
        arguments = {}
        for parameter, name in step.inputs.items():
            optional = name.startswith("?")
            try:
                arguments[parameter] = self._lookup(context, name.lstrip("?"))
            except KeyError:
                if optional:
                    continue
                raise EDAInputError(f"{step.plugin}.{step.function} needs '{name}', but no earlier step "
                                    "produced it. Check the order of the chain.") from None
        return arguments

    @staticmethod
    def _save(folder: Path, number: int, name: str, value: Any) -> list[str]:
        """Save an intermediate result: DataFrames as CSV, dicts as JSON, text as .txt."""
        stem, saved = f"{number:02d}_{name}", []
        frame = value if isinstance(value, pd.DataFrame) else value.get("data") if isinstance(value, dict) else None
        if isinstance(frame, pd.DataFrame):
            raw = isinstance(value, pd.DataFrame)          # the raw data: a preview is enough
            path = folder / (f"{stem}_preview.csv" if raw else f"{stem}.csv")
            (frame.head(20) if raw else frame).to_csv(path, index=False)
            saved.append(path.name)
        if isinstance(value, dict):
            rest = {k: v for k, v in value.items() if not isinstance(v, pd.DataFrame)}
            (folder / f"{stem}.json").write_text(json.dumps(relativize(to_jsonable(rest)), indent=2, ensure_ascii=False),
                                                 encoding="utf-8")
            saved.append(f"{stem}.json")
        elif isinstance(value, str):
            (folder / f"{stem}.txt").write_text(value, encoding="utf-8")
            saved.append(f"{stem}.txt")
        return saved

    @staticmethod
    def _write_trace(result: ChainResult):
        (result.output_dir / "trace.json").write_text(json.dumps(relativize(to_jsonable(result.to_dict())), indent=2,
                                                                 ensure_ascii=False), encoding="utf-8")
        lines = [f"# Chain `{result.chain}` on `{result.source}`: {result.status}", "",
                 f"Total time: {result.seconds:.2f} s", "",
                 "| # | Function | Inputs (from) | Output | Status | Time (s) | Result |", "|---|---|---|---|---|---|---|"]
        for s in result.steps:
            inputs = ", ".join(f"{k} <- {v}" for k, v in s.inputs.items())
            outcome = s.result if s.status == "completed" else (s.error or "")
            lines.append(f"| {s.number} | `{s.function}` | {inputs} | `{s.output}` | {s.status} | {s.seconds} | "
                         f"{outcome.replace('|', '/')} |")
        if result.error:
            lines += ["", f"**Error:** {result.error}"]
        (result.output_dir / "chain_trace.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
