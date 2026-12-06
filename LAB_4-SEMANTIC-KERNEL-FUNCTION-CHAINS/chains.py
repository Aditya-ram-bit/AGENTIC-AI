"""Function chains, written as data: which function runs, what it receives, and where its output goes.

Every step reads its inputs from the chain "context" (a dict) and stores its output there under a name,
so the output of one function becomes the input of the next one:

    source -> [load_dataset] -> raw_data -> [profile_dataset] -> profile -> [clean_dataset] -> cleaned -> ...

Input names may point inside an earlier output with a dot: "cleaned.data" = the 'data' item of 'cleaned'.
A "?" in front of an input name means it is optional (used when an optional step may have been skipped).
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Step:
    plugin: str
    function: str
    inputs: dict[str, str]          # function parameter -> name in the chain context
    output: str                     # name under which the result is stored in the context
    purpose: str = ""
    optional: bool = False          # if it fails, the chain continues without it


@dataclass(frozen=True)
class Chain:
    name: str
    description: str
    steps: tuple[Step, ...] = field(default_factory=tuple)


LOAD = Step("DataLoader", "load_dataset", {"source": "source"}, "raw_data",
            "read the file (or built-in dataset) and validate it")
PROFILE = Step("DataProfiler", "profile_dataset", {"data": "raw_data"}, "profile",
               "infer column types, find missing values, duplicates and other problems")
CLEAN = Step("DataCleaner", "clean_dataset",
             {"data": "raw_data", "profile": "profile", "missing_strategy": "missing_strategy",
              "outlier_action": "outlier_action", "valid_ranges": "valid_ranges"},
             "cleaned", "fix the problems found by the profile and log every change")
STATS = Step("StatisticsAnalyzer", "compute_statistics",
             {"data": "cleaned.data", "column_types": "cleaned.column_types"}, "statistics",
             "describe distributions, correlations and group differences")
INSIGHTS = Step("InsightGenerator", "generate_insights",
                {"profile": "profile", "cleaning": "cleaned", "statistics": "statistics"}, "insights",
                "turn the numbers into plain-language findings and recommendations")
REPORT = Step("ReportBuilder", "build_report",
              {"profile": "profile", "cleaning": "cleaned", "statistics": "statistics", "insights": "insights",
               "output_dir": "output_dir", "chain_name": "chain_name", "ai_summary": "?ai_summary"},
              "report", "draw the charts and write report.md and report.html")
AI_SUMMARY = Step("AIAnalyst", "write_summary", {"insights": "insights.text", "dataset": "profile.dataset"},
                  "ai_summary", "optional: a local LLM (Ollama) writes a short summary of the insights",
                  optional=True)

CHAINS = {
    "full_eda": Chain("full_eda", "Complete automated EDA: load -> profile -> clean -> statistics -> insights -> report",
                      (LOAD, PROFILE, CLEAN, STATS, INSIGHTS, REPORT)),
    "clean_data": Chain("clean_data", "Data preprocessing only: load -> profile -> clean (saves the cleaned CSV)",
                        (LOAD, PROFILE, CLEAN)),
    "quick_stats": Chain("quick_stats", "Statistics without a report: load -> profile -> clean -> statistics -> insights",
                         (LOAD, PROFILE, CLEAN, STATS, INSIGHTS)),
    "full_eda_ai": Chain("full_eda_ai", "Full EDA plus an optional summary written by a local LLM (Ollama)",
                         (LOAD, PROFILE, CLEAN, STATS, INSIGHTS, AI_SUMMARY, REPORT)),
}
