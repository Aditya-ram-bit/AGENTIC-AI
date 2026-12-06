"""Lab 4 - Automated EDA with a Semantic Kernel service wrapper and function chains.

    python main.py demo                         full chain on the 3 sample datasets + error-handling tests
    python main.py run <csv or name> [options]  full chain on any dataset (e.g. your own CSV file)
    python main.py steps <csv or name>          run the functions ONE BY ONE and show each intermediate result
    python main.py compare <csv or name>        manual execution vs automated function chain
    python main.py functions                    plugins and functions registered in the kernel
    python main.py chains                       the function chains and their steps
    python main.py api                          start the API (Lab 3 movie API + Lab 4 EDA endpoints)

Options for run: --chain full_eda|clean_data|quick_stats|full_eda_ai  --missing auto|median|mean|mode|drop
                 --outliers flag|cap|remove  --ai (adds a summary written by a local Ollama model)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

import pandas as pd

from chains import CHAINS
from plugins import BUILTIN_DATASETS, EDAInputError
from plugins.common import OUTPUT_DIR, fmt, short_path
from service_wrapper import EDAExecutionError, EDAServiceWrapper

LINE = "-" * 78


def banner(text: str):
    print(f"\n{'=' * 78}\n  {text}\n{'=' * 78}")


def print_step(record, chain):
    """Called by the wrapper after every step: shows the data flow and the intermediate result."""
    inputs = ", ".join(f"{k}={v.lstrip('?')}" for k, v in record.inputs.items())
    print(f"[{record.number}/{len(chain.steps)}] {record.function}  <- {inputs}")
    if record.status == "completed":
        print(f"      -> {record.output}: {record.result}  ({record.seconds:.3f} s)")
    elif record.status == "skipped":
        print(f"      -> SKIPPED (optional): {record.error}")
    else:
        print(f"      -> FAILED: {record.error}")


def print_result(result):
    print(LINE)
    if result.status == "failed":
        print(f"Chain '{result.chain}' FAILED after {result.seconds:.2f} s\n  {result.error}")
        print("  The error was caught by the service wrapper; nothing crashed.")
        return
    print(f"Chain '{result.chain}' {result.status.upper()} in {result.seconds:.2f} s")
    if result.insights:
        print(f"\nHEADLINE: {result.insights['headline']}\n\nTop insights:")
        for item in result.insights["insights"][:6]:
            print(f"  * {item['text']}")
        print("Recommendations:")
        for item in result.insights["recommendations"]:
            print(f"  * {item}")
    if result.context.get("ai_summary"):
        print(f"\nAI summary (local LLM):\n{result.context['ai_summary']}")
    if result.report:
        print(f"\nFinal report: {short_path(result.report['html_path'])}")
    elif "cleaned" in result.context:
        print(f"\nCleaned data: {short_path(result.output_dir / '03_cleaned.csv')}")
    print(f"Intermediate results: {short_path(result.output_dir)}")


# ---------------------------------------------------------------------------- commands
async def cmd_run(args):
    wrapper = EDAServiceWrapper(enable_ai=args.ai)
    chain = "full_eda_ai" if args.ai and args.chain == "full_eda" else args.chain
    builtin = args.source.lower() in BUILTIN_DATASETS
    out = None if builtin else OUTPUT_DIR / "my_runs" / Path(args.source.strip('"')).stem / chain
    banner(f"Chain '{chain}' on '{args.source}'  (AI: {wrapper.ai_status})")
    result = await wrapper.run_chain(chain, args.source, output_dir=out, missing_strategy=args.missing,
                                     outlier_action=args.outliers, on_step=print_step)
    print_result(result)
    return result


async def cmd_demo(_args):
    wrapper = EDAServiceWrapper()
    rows = []
    for dataset in BUILTIN_DATASETS:
        banner(f"DEMO: chain 'full_eda' on '{dataset}'")
        result = await wrapper.run_chain("full_eda", dataset, on_step=print_step)
        print_result(result)
        rows.append(("full_eda", dataset, result))

    banner("DEMO: other chains (reuse of the same functions)")
    for chain, dataset in (("clean_data", "students_messy"), ("quick_stats", "penguins")):
        result = await wrapper.run_chain(chain, dataset, on_step=print_step)
        print(f"   => {result.status} in {result.seconds:.2f} s\n")
        rows.append((chain, dataset, result))

    banner("DEMO: missing, incorrect and unexpected inputs (error handling)")
    tests = [("data/test_inputs/empty.csv", {}), ("data/test_inputs/header_only.csv", {}),
             ("data/test_inputs/one_row.csv", {}), ("data/test_inputs/ragged_rows.csv", {}),
             ("data/test_inputs/notes.txt", {}), ("data/does_not_exist.csv", {}),
             ("data/test_inputs/text_only.csv", {}), ("data/test_inputs/numbers_as_text.csv", {}),
             ("data/test_inputs/semicolon_separated.csv", {}),
             ("penguins", {"missing_strategy": "guess"}), ("penguins", {"outlier_action": "delete"})]
    for source, options in tests:
        result = await wrapper.run_chain("full_eda", source, output_dir=OUTPUT_DIR / "error_handling" /
                                         Path(source).stem, **options)
        label = source + (f"  {options}" if options else "")
        outcome = result.error if result.status == "failed" else result.insights["headline"]
        print(f"{result.status.upper():10} {label}\n           {outcome}")
        rows.append(("full_eda", label, result))

    lines = ["# Demo summary", "", "Generated by `python main.py demo`.", "",
             "| Chain | Input | Status | Steps run | Time (s) | Result |", "|---|---|---|---|---|---|"]
    for chain, label, r in rows:
        done = sum(s.status == "completed" for s in r.steps)
        outcome = r.error if r.status == "failed" else (r.insights["headline"] if r.insights
                                                         else r.steps[-1].result)
        lines.append(f"| {chain} | `{label}` | {r.status} | {done}/{len(r.steps)} | {r.seconds:.2f} | "
                     f"{outcome.replace('|', '/')} |")
    (OUTPUT_DIR / "demo_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nSummary saved to {short_path(OUTPUT_DIR / 'demo_summary.md')}")


async def cmd_steps(args):
    """Execute each function separately through the wrapper, passing the outputs by hand."""
    w = EDAServiceWrapper()
    source = args.source
    out = OUTPUT_DIR / "step_by_step" / (source if source.lower() in BUILTIN_DATASETS else Path(source).stem)
    banner(f"Functions executed ONE BY ONE on '{source}'")
    try:
        print("\n1) DataLoader.load_dataset(source)")
        raw = await w.run_function("DataLoader", "load_dataset", source=source)
        print(f"   returns a DataFrame {raw.shape[0]} x {raw.shape[1]}. First rows:")
        print(raw.head(5).to_string(max_colwidth=18))

        print("\n2) DataProfiler.profile_dataset(data=<the DataFrame from step 1>)")
        profile = await w.run_function("DataProfiler", "profile_dataset", data=raw)
        print(f"   {profile['summary']}")
        table = pd.DataFrame(profile["columns_detail"]).T[["type", "missing", "unique"]]
        print(table.to_string())
        for problem in profile["problems"]:
            print(f"   problem: {problem}")

        print("\n3) DataCleaner.clean_dataset(data=<step 1>, profile=<step 2>)")
        rules = BUILTIN_DATASETS.get(source.lower(), {}).get("valid_ranges", {})
        cleaned = await w.run_function("DataCleaner", "clean_dataset", data=raw, profile=profile, valid_ranges=rules)
        print(f"   {cleaned['summary']}")
        for entry in cleaned["log"]:
            print(f"   - {entry['action']}")

        print("\n4) StatisticsAnalyzer.compute_statistics(data=<step 3 'data'>, column_types=<step 3 'column_types'>)")
        stats = await w.run_function("StatisticsAnalyzer", "compute_statistics", data=cleaned["data"],
                                     column_types=cleaned["column_types"])
        print(f"   {stats['summary']}")
        if stats["numeric"]:
            print(pd.DataFrame(stats["numeric"]).T[["mean", "std", "min", "median", "max", "skewness"]]
                  .astype(float).round(2).to_string())
        for pair in stats["correlations"]["pairs"][:3]:
            print(f"   r({pair['a']}, {pair['b']}) = {fmt(pair['r'])} ({pair['strength']})")

        print("\n5) InsightGenerator.generate_insights(profile=<2>, cleaning=<3>, statistics=<4>)")
        insights = await w.run_function("InsightGenerator", "generate_insights", profile=profile, cleaning=cleaned,
                                        statistics=stats)
        print(f"   {insights['headline']}")
        for item in insights["insights"][:5]:
            print(f"   * {item['text']}")

        print("\n6) ReportBuilder.build_report(<2>, <3>, <4>, <5>, output_dir)")
        report = await w.run_function("ReportBuilder", "build_report", profile=profile, cleaning=cleaned,
                                      statistics=stats, insights=insights, output_dir=str(out),
                                      chain_name="step_by_step")
        print(f"   {report['summary']}\n   open: {short_path(report['html_path'])}")
    except (EDAInputError, EDAExecutionError) as err:
        print(f"\n   STOPPED: {err}")
    print(f"\nKernel calls recorded by the Semantic Kernel filter: {len(w.call_log)}")
    for call in w.call_log:
        print(f"   {call['function']:40} {call['status']:6} {call['seconds']:.4f} s")


def same(a, b) -> bool:
    """Compare two outputs, ignoring the DataFrames inside dicts (they are compared separately)."""
    strip = (lambda d: {k: v for k, v in d.items() if not isinstance(v, pd.DataFrame)}) if isinstance(a, dict) else None
    return json.dumps(strip(a) if strip else a, default=str, sort_keys=True) == \
        json.dumps(strip(b) if strip else b, default=str, sort_keys=True)


async def cmd_compare(args):
    """Manual execution (plain Python calls, outputs passed by hand) vs the automated chain."""
    from plugins import PLUGINS
    source = args.source
    banner(f"Manual execution vs automated function chain on '{source}'")
    rules = BUILTIN_DATASETS.get(source.lower(), {}).get("valid_ranges", {})
    p = {name: cls() for name, cls in PLUGINS.items()}
    manual_dir = OUTPUT_DIR / "comparison" / "manual"
    t0 = time.perf_counter()
    raw = p["DataLoader"].load_dataset(source)
    profile = p["DataProfiler"].profile_dataset(raw)
    cleaned = p["DataCleaner"].clean_dataset(raw, profile, valid_ranges=rules)
    stats = p["StatisticsAnalyzer"].compute_statistics(cleaned["data"], cleaned["column_types"])
    insights = p["InsightGenerator"].generate_insights(profile, cleaned, stats)
    p["ReportBuilder"].build_report(profile, cleaned, stats, insights, str(manual_dir), chain_name="manual")
    manual_seconds = time.perf_counter() - t0

    wrapper = EDAServiceWrapper()
    t1 = time.perf_counter()
    result = await wrapper.run_chain("full_eda", source, output_dir=OUTPUT_DIR / "comparison" / "chain")
    chain_seconds = time.perf_counter() - t1
    c = result.context
    checks = {
        "profile identical": same(profile, c["profile"]),
        "cleaned data identical": cleaned["data"].equals(c["cleaned"]["data"]),
        "cleaning log identical": same(cleaned, c["cleaned"]),
        "statistics identical": same(stats, c["statistics"]),
        "insights identical": same(insights, c["insights"]),
    }
    rows = [
        ("Code needed to run it", "6 calls; every output must be passed to the next call by hand",
         "1 call: `wrapper.run_chain(\"full_eda\", source)`"),
        ("Order of the steps", "written by the programmer each time", "defined once in chains.py"),
        ("Intermediate results saved", "no (only the final report)", f"yes, {len(list(result.output_dir.glob('0*')))} files"),
        ("Timing per step / trace", "no", "yes: chain_trace.md, trace.json, Semantic Kernel filter log"),
        ("Error handling", "a Python exception stops the program", "error caught, chain stops at the failed step and reports it"),
        ("Validation of the order", "none", "a step cannot run if its input was not produced"),
        ("Total time", f"{manual_seconds:.3f} s", f"{chain_seconds:.3f} s"),
    ]
    for k, v in checks.items():
        print(f"  {'OK ' if v else 'DIFF'} {k}")
    print()
    for aspect, manual, chain in rows:
        print(f"  {aspect:28} | manual: {manual}\n  {'':28} | chain : {chain}")
    lines = [f"# Manual execution vs function chain: `{source}`", "", "Generated by `python main.py compare`.", "",
             "## Are the results the same?", ""] + [f"- {'✅' if v else '❌'} {k}" for k, v in checks.items()]
    lines += ["", "## Differences", "", "| Aspect | Manual execution | Automated function chain |", "|---|---|---|"]
    lines += [f"| {a} | {m} | {ch} |" for a, m, ch in rows]
    path = OUTPUT_DIR / "comparison" / f"comparison_{Path(source).stem}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nSaved {short_path(path)}")


def cmd_functions(_args):
    wrapper = EDAServiceWrapper()
    banner("Plugins and functions registered in the Semantic Kernel")
    for f in wrapper.list_functions():
        print(f"\n{f['plugin']}.{f['function']}  ({f['kind']})\n   {f['description']}")
        for p in f["parameters"]:
            default = "" if p["required"] else f" = {p['default']!r}"
            print(f"   - {p['name']}: {p['type']}{default}   {p['description'] or ''}")


def cmd_chains(_args):
    banner("Function chains")
    for name, chain in CHAINS.items():
        print(f"\n{name}: {chain.description}")
        for i, s in enumerate(chain.steps, 1):
            inputs = ", ".join(f"{k}<-{v}" for k, v in s.inputs.items())
            print(f"   {i}. {s.plugin}.{s.function}({inputs}) -> {s.output}{'  [optional]' if s.optional else ''}")


def cmd_api(args):
    import uvicorn
    print("API: http://127.0.0.1:%d/docs  (Lab 3 movie endpoints + Lab 4 /eda endpoints). Stop with Ctrl+C."
          % args.port)
    uvicorn.run("api:app", host="127.0.0.1", port=args.port)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Lab 4: automated EDA with Semantic Kernel function chains")
    sub = parser.add_subparsers(dest="command")
    run = sub.add_parser("run", help="run a chain on a dataset")
    run.add_argument("source", help="built-in name (penguins, students_messy, lab3_movies) or path to a CSV file")
    run.add_argument("--chain", default="full_eda", choices=list(CHAINS))
    run.add_argument("--missing", default="auto", help="auto, median, mean, mode or drop")
    run.add_argument("--outliers", default="flag", help="flag, cap or remove")
    run.add_argument("--ai", action="store_true", help="add a summary written by a local LLM (Ollama)")
    for name in ("steps", "compare"):
        sub.add_parser(name).add_argument("source", nargs="?", default="students_messy")
    sub.add_parser("demo")
    sub.add_parser("functions")
    sub.add_parser("chains")
    sub.add_parser("api").add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)

    command = args.command or "demo"
    if command in ("functions", "chains", "api"):
        {"functions": cmd_functions, "chains": cmd_chains, "api": cmd_api}[command](args)
        return 0
    handler = {"run": cmd_run, "demo": cmd_demo, "steps": cmd_steps, "compare": cmd_compare}[command]
    try:
        result = asyncio.run(handler(args))
    except (EDAInputError, EDAExecutionError) as err:
        print(f"ERROR: {err}")
        return 1
    return 1 if getattr(result, "status", "") == "failed" else 0


if __name__ == "__main__":
    sys.exit(main())
