"""Plugin 6 - ReportBuilder: write the final EDA report (Markdown + self-contained HTML with charts)."""
from __future__ import annotations

import base64
import html
from datetime import datetime
from pathlib import Path
from typing import Annotated

import matplotlib

matplotlib.use("Agg")  # draw charts to files, no window needed
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from semantic_kernel.functions import kernel_function  # noqa: E402

from .common import EDAInputError, fmt, require_dict, short_path  # noqa: E402

COLOURS = ["#2a6f97", "#e07a5f", "#3d9970", "#9b5de5", "#f2a541", "#577590"]


class ReportPlugin:
    """Creates charts and the final report from the outputs of all earlier steps."""

    @kernel_function(
        name="build_report",
        description="Build the final EDA report from the outputs of the earlier steps: charts (PNG), a Markdown "
                    "report and a self-contained HTML report, saved in output_dir.",
    )
    def build_report(
        self,
        profile: Annotated[dict, "output of DataProfiler.profile_dataset"],
        cleaning: Annotated[dict, "output of DataCleaner.clean_dataset"],
        statistics: Annotated[dict, "output of StatisticsAnalyzer.compute_statistics"],
        insights: Annotated[dict, "output of InsightGenerator.generate_insights"],
        output_dir: Annotated[str, "folder for the report and charts"],
        ai_summary: Annotated[str, "optional summary written by a local LLM"] = "",
        chain_name: Annotated[str, "name of the chain that produced this report"] = "",
    ) -> Annotated[dict, "paths of the report files and the charts"]:
        for name, value, keys in (("profile", profile, ("columns_detail",)), ("cleaning", cleaning, ("data", "log")),
                                  ("statistics", statistics, ("numeric",)), ("insights", insights, ("insights",))):
            require_dict(value, name, keys)
        if not output_dir or not str(output_dir).strip():
            raise EDAInputError("output_dir is empty.")
        out = Path(output_dir)
        charts_dir = out / "charts"
        charts_dir.mkdir(parents=True, exist_ok=True)

        charts = [c for c in (self._missing_chart(profile, charts_dir),
                              self._histograms(cleaning, statistics, charts_dir),
                              self._correlation_heatmap(statistics, charts_dir),
                              self._category_bars(cleaning, statistics, charts_dir),
                              self._group_boxplot(cleaning, statistics, charts_dir)) if c]
        md = self._markdown(profile, cleaning, statistics, insights, charts, ai_summary, chain_name)
        (out / "report.md").write_text(md, encoding="utf-8")
        page = self._html(profile, cleaning, statistics, insights, charts, ai_summary, chain_name, charts_dir)
        (out / "report.html").write_text(page, encoding="utf-8")
        return {
            "markdown_path": str(out / "report.md"),
            "html_path": str(out / "report.html"),
            "charts": [str(charts_dir / c[0]) for c in charts],
            "summary": f"report.md + report.html with {len(charts)} charts in {short_path(out)}",
        }

    # ------------------------------------------------------------------ charts
    @staticmethod
    def _save(fig, folder: Path, name: str, title: str):
        fig.tight_layout()
        fig.savefig(folder / name, dpi=110)
        plt.close(fig)
        return name, title

    def _missing_chart(self, profile, folder):
        missing = {c: d["missing"] for c, d in profile["columns_detail"].items() if d["missing"]}
        if not missing:
            return None
        fig, ax = plt.subplots(figsize=(7, 0.45 * len(missing) + 1.2))
        names = list(missing)[::-1]
        ax.barh(names, [missing[n] for n in names], color=COLOURS[1])
        for i, n in enumerate(names):
            ax.text(missing[n], i, f" {missing[n]}", va="center", fontsize=9)
        ax.set_xlabel("missing values (before cleaning)")
        ax.set_title("Missing values per column")
        return self._save(fig, folder, "01_missing_values.png", "Missing values per column (raw data)")

    def _histograms(self, cleaning, statistics, folder):
        cols = list(statistics["numeric"])[:6]
        if not cols:
            return None
        df = cleaning["data"]
        rows = (len(cols) + 2) // 3
        fig, axes = plt.subplots(rows, 3, figsize=(11, 3.1 * rows), squeeze=False)
        for ax, col in zip(axes.flat, cols):
            s = statistics["numeric"][col]
            ax.hist(df[col].dropna(), bins=30, color=COLOURS[0], alpha=0.85)
            ax.axvline(s["mean"], color=COLOURS[1], lw=1.5, label=f"mean {fmt(s['mean'])}")
            ax.axvline(s["median"], color="#222", lw=1.2, ls="--", label=f"median {fmt(s['median'])}")
            ax.set_title(f"{col}\n{s['shape']} (skew {fmt(s['skewness'])})", fontsize=10)
            ax.legend(fontsize=7)
        for ax in list(axes.flat)[len(cols):]:
            ax.axis("off")
        return self._save(fig, folder, "02_distributions.png", "Distributions of the numeric columns (cleaned)")

    def _correlation_heatmap(self, statistics, folder):
        matrix = statistics["correlations"]["matrix"]
        if len(matrix) < 2:
            return None
        cols = list(matrix)
        values = np.array([[matrix[a][b] if matrix[a][b] is not None else np.nan for b in cols] for a in cols])
        size = max(4.5, 0.9 * len(cols) + 2)
        fig, ax = plt.subplots(figsize=(size, size * 0.85))
        im = ax.imshow(values, cmap="RdBu_r", vmin=-1, vmax=1)
        ax.set_xticks(range(len(cols)), cols, rotation=40, ha="right", fontsize=8)
        ax.set_yticks(range(len(cols)), cols, fontsize=8)
        for i in range(len(cols)):
            for j in range(len(cols)):
                if not np.isnan(values[i, j]):
                    ax.text(j, i, f"{values[i, j]:.2f}", ha="center", va="center", fontsize=8,
                            color="white" if abs(values[i, j]) > 0.6 else "black")
        fig.colorbar(im, ax=ax, shrink=0.8, label="Pearson r")
        ax.set_title("Correlation matrix")
        return self._save(fig, folder, "03_correlations.png", "Correlation matrix (Pearson r)")

    def _category_bars(self, cleaning, statistics, folder):
        cols = list(statistics["categorical"])[:3]
        if not cols:
            return None
        fig, axes = plt.subplots(1, len(cols), figsize=(4.2 * len(cols), 3.4), squeeze=False)
        for ax, col in zip(axes.flat, cols):
            freq = statistics["categorical"][col]["frequencies"]
            ax.bar([str(k)[:14] for k in freq], list(freq.values()), color=COLOURS[2])
            ax.set_title(col, fontsize=10)
            ax.tick_params(axis="x", rotation=40, labelsize=8)
        return self._save(fig, folder, "04_categories.png", "Most frequent categories")

    def _group_boxplot(self, cleaning, statistics, folder):
        best = [g for g in statistics.get("group_differences", []) if g["significant"]]
        if not best:
            return None
        g = best[0]
        df = cleaning["data"]
        groups = df.groupby(g["group_by"], observed=True)[g["value"]]
        labels = [str(k) for k, _ in groups][:10]
        data = [v.dropna().to_numpy() for _, v in groups][:10]
        fig, ax = plt.subplots(figsize=(max(5, 0.9 * len(labels) + 2), 3.8))
        ax.boxplot(data, tick_labels=labels, patch_artist=True,
                   boxprops={"facecolor": "#cfe3ef"}, medianprops={"color": COLOURS[1]})
        ax.set_ylabel(g["value"])
        ax.set_xlabel(g["group_by"])
        ax.tick_params(axis="x", rotation=30, labelsize=8)
        ax.set_title(f"{g['value']} by {g['group_by']} (eta² = {g['eta_squared']:.2f})")
        return self._save(fig, folder, "05_group_difference.png",
                          f"Largest group difference: {g['value']} by {g['group_by']}")

    # ------------------------------------------------------------------ report text
    @staticmethod
    def _tables(profile, cleaning, statistics):
        quality = [[c, d["type"], d["dtype"], d["missing"], f"{d['missing_percent']}%", d["unique"]]
                   for c, d in profile["columns_detail"].items()]
        numeric = [[c, s["count"], fmt(s["mean"]), fmt(s["std"]), fmt(s["min"]), fmt(s["median"]), fmt(s["max"]),
                    fmt(s["skewness"]), s["shape"]] for c, s in statistics["numeric"].items()]
        pairs = [[p["a"], p["b"], fmt(p["r"]), p["strength"]] for p in statistics["correlations"]["pairs"][:8]]
        groups = [[g["value"], g["group_by"], fmt(g["eta_squared"], 3),
                   "< 0.001" if g["p_value"] < 0.001 else f"{g['p_value']:.3f}",
                   ", ".join(f"{k} {fmt(v)}" for k, v in list(g["group_means"].items())[:3])]
                  for g in statistics.get("group_differences", [])[:6]]
        log = [[e["step"], e["action"]] for e in cleaning["log"]]
        return [
            ("Column profile (raw data)", ["column", "type", "dtype", "missing", "missing %", "unique"], quality),
            ("Cleaning log", ["step", "action"], log),
            ("Numeric summary (cleaned data)", ["column", "n", "mean", "std", "min", "median", "max", "skew", "shape"],
             numeric),
            ("Strongest correlations", ["column A", "column B", "r", "strength"], pairs),
            ("Group comparisons (one-way ANOVA)", ["value", "grouped by", "eta²", "p", "highest means"], groups),
        ]

    def _markdown(self, profile, cleaning, statistics, insights, charts, ai_summary, chain_name):
        lines = [f"# Automated EDA report: {profile['dataset']}", "",
                 f"*Generated {datetime.now():%d %b %Y %H:%M} by the Semantic Kernel function chain "
                 f"`{chain_name or 'full_eda'}` (Lab 4).*", "", f"**{insights['headline']}**", ""]
        if ai_summary:
            lines += ["## Summary written by the local AI model", "", ai_summary.strip(), ""]
        lines += ["## Key insights", ""] + [f"- **[{i['category']}]** {i['text']}" for i in insights["insights"]]
        lines += ["", "## Recommendations", ""] + [f"- {r}" for r in insights["recommendations"]] + [""]
        for title, headers, rows in self._tables(profile, cleaning, statistics):
            if not rows:
                continue
            lines += [f"## {title}", "", "| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
            lines += ["| " + " | ".join(str(v).replace("|", "/") for v in row) + " |" for row in rows] + [""]
        if charts:
            lines += ["## Charts", ""] + [f"![{t}](charts/{n})" for n, t in charts] + [""]
        return "\n".join(lines)

    def _html(self, profile, cleaning, statistics, insights, charts, ai_summary, chain_name, charts_dir: Path):
        e = html.escape
        parts = [f"<h1>Automated EDA report: {e(profile['dataset'])}</h1>",
                 f"<p class='meta'>Generated {datetime.now():%d %b %Y %H:%M} by the Semantic Kernel function chain "
                 f"<code>{e(chain_name or 'full_eda')}</code> (Lab 4)</p>",
                 f"<p class='headline'>{e(insights['headline'])}</p>",
                 "<div class='cards'>" + "".join(f"<div class='card'><b>{e(str(v))}</b><span>{e(k)}</span></div>" for k, v in (
                     ("rows (raw)", f"{profile['rows']:,}"), ("columns", profile["columns"]),
                     ("quality score", f"{profile['quality_score']}/100"), ("missing cells", profile["missing_cells"]),
                     ("rows after cleaning", f"{cleaning['rows_after']:,}"),
                     ("cleaning actions", len(cleaning["log"])))) + "</div>"]
        if ai_summary:
            parts.append(f"<h2>Summary written by the local AI model</h2><p class='ai'>{e(ai_summary)}</p>")
        parts.append("<h2>Key insights</h2><ul>" + "".join(
            f"<li class='imp{i['importance']}'><span class='tag'>{e(i['category'])}</span> {e(i['text'])}</li>"
            for i in insights["insights"]) + "</ul>")
        parts.append("<h2>Recommendations</h2><ul>" + "".join(f"<li>{e(r)}</li>" for r in insights["recommendations"])
                     + "</ul>")
        for name, title in charts:  # charts are embedded, so the HTML file works on its own
            data = base64.b64encode((charts_dir / name).read_bytes()).decode()
            parts.append(f"<figure><img alt='{e(title)}' src='data:image/png;base64,{data}'>"
                         f"<figcaption>{e(title)}</figcaption></figure>")
        for title, headers, rows in self._tables(profile, cleaning, statistics):
            if rows:
                parts.append(f"<h2>{e(title)}</h2><table><tr>" + "".join(f"<th>{e(h)}</th>" for h in headers)
                             + "</tr>" + "".join("<tr>" + "".join(f"<td>{e(str(v))}</td>" for v in row) + "</tr>"
                                                 for row in rows) + "</table>")
        style = ("body{font-family:Segoe UI,Arial,sans-serif;max-width:1050px;margin:24px auto;padding:0 18px;"
                 "color:#1f2933;line-height:1.5}h1{color:#2a6f97;margin-bottom:4px}h2{margin-top:30px;border-bottom:2px "
                 "solid #e4e7eb;padding-bottom:4px}.meta{color:#616e7c;margin-top:0}.headline{background:#eef6fb;"
                 "border-left:4px solid #2a6f97;padding:10px 14px}.cards{display:flex;flex-wrap:wrap;gap:10px}"
                 ".card{background:#f5f7fa;border-radius:8px;padding:10px 14px;min-width:130px}.card b{display:block;"
                 "font-size:22px}.card span{color:#616e7c;font-size:13px}li{margin:4px 0}.tag{background:#e4e7eb;"
                 "border-radius:4px;padding:1px 6px;font-size:12px;margin-right:4px}.imp3{font-weight:600}"
                 "table{border-collapse:collapse;width:100%;font-size:13px}th,td{border:1px solid #e4e7eb;"
                 "padding:5px 8px;text-align:left}th{background:#f5f7fa}figure{margin:18px 0}img{max-width:100%;"
                 "border:1px solid #e4e7eb}figcaption{color:#616e7c;font-size:13px}.ai{background:#fff8e6;"
                 "border-left:4px solid #f2a541;padding:10px 14px;white-space:pre-wrap}")
        return (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>EDA report: "
                f"{e(profile['dataset'])}</title><style>{style}</style></head><body>{''.join(parts)}</body></html>")
