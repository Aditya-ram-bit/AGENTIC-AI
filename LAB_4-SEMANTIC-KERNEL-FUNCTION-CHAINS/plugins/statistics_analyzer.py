"""Plugin 4 - StatisticsAnalyzer: descriptive statistics, correlations and group comparisons."""
from __future__ import annotations

import warnings
from typing import Annotated, Any

import numpy as np
import pandas as pd
from scipy import stats as sps
from semantic_kernel.functions import kernel_function

from .common import fmt, require_dataframe, require_dict


def strength(r: float) -> str:
    a = abs(r)
    return "very strong" if a >= 0.8 else "strong" if a >= 0.6 else "moderate" if a >= 0.4 else "weak"


def shape(skew: float) -> str:
    if pd.isna(skew):
        return "unknown"
    return "right-skewed" if skew > 1 else "left-skewed" if skew < -1 else "roughly symmetric"


class StatisticsPlugin:
    """Calculates the statistics that the insight step interprets."""

    @kernel_function(
        name="compute_statistics",
        description="Compute descriptive statistics of a cleaned DataFrame: numeric summaries with skewness, "
                    "category frequencies, Pearson correlations and one-way ANOVA group comparisons.",
    )
    def compute_statistics(
        self,
        data: Annotated[Any, "cleaned pandas DataFrame (the 'data' output of DataCleaner.clean_dataset)"],
        column_types: Annotated[dict, "column types after cleaning (the 'column_types' output of the cleaner)"],
        max_groups: Annotated[int, "compare groups only for categorical columns with at most this many levels"] = 20,
    ) -> Annotated[dict, "statistics"]:
        df = require_dataframe(data)
        column_types = require_dict(column_types, "column_types")
        numeric = [c for c, t in column_types.items()
                   if t == "numeric" and c in df and pd.api.types.is_numeric_dtype(df[c])]
        categorical = [c for c, t in column_types.items() if t in ("categorical", "boolean") and c in df]

        numeric_summary = {}
        for col in numeric:
            s = df[col].dropna()
            numeric_summary[col] = {
                "count": int(s.count()), "mean": float(s.mean()), "std": float(s.std()),
                "min": float(s.min()), "q1": float(s.quantile(0.25)), "median": float(s.median()),
                "q3": float(s.quantile(0.75)), "max": float(s.max()),
                "skewness": round(float(s.skew()), 3), "kurtosis": round(float(s.kurt()), 3),
                "shape": shape(s.skew()),
            }

        categorical_summary = {}
        for col in categorical:
            counts = df[col].astype("string").value_counts(dropna=True)
            categorical_summary[col] = {
                "levels": int(counts.size),
                "top": counts.index[0] if counts.size else None,
                "top_share_percent": round(100 * counts.iloc[0] / counts.sum(), 1) if counts.size else None,
                "frequencies": {str(k): int(v) for k, v in counts.head(8).items()},
            }

        correlations = {"matrix": {}, "pairs": []}
        if len(numeric) >= 2:
            matrix = df[numeric].corr(method="pearson")
            correlations["matrix"] = {c: {d: round(float(matrix.loc[c, d]), 3) for d in numeric} for c in numeric}
            for i, a in enumerate(numeric):
                for b in numeric[i + 1:]:
                    r = matrix.loc[a, b]
                    if pd.notna(r):
                        correlations["pairs"].append({"a": a, "b": b, "r": round(float(r), 3),
                                                      "strength": strength(r),
                                                      "direction": "positive" if r > 0 else "negative"})
            correlations["pairs"].sort(key=lambda p: -abs(p["r"]))

        group_differences = []
        for cat in categorical:
            levels = df[cat].nunique()
            if not 2 <= levels <= max_groups:
                continue
            for num in numeric:
                groups = [g.dropna().to_numpy() for _, g in df.groupby(cat, observed=True)[num]]
                groups = [g for g in groups if len(g) >= 2]
                if len(groups) < 2:
                    continue
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    f_stat, p_value = sps.f_oneway(*groups)
                if not np.isfinite(p_value):
                    continue
                values = np.concatenate(groups)
                ss_total = ((values - values.mean()) ** 2).sum()
                ss_between = sum(len(g) * (g.mean() - values.mean()) ** 2 for g in groups)
                means = df.groupby(cat, observed=True)[num].mean().sort_values(ascending=False)
                group_differences.append({
                    "group_by": cat, "value": num, "p_value": float(p_value),
                    "eta_squared": round(float(ss_between / ss_total), 3) if ss_total else 0.0,
                    "significant": bool(p_value < 0.05),
                    "group_means": {str(k): round(float(v), 3) for k, v in means.head(6).items()},
                })
        group_differences.sort(key=lambda g: -g["eta_squared"])

        strong = [p for p in correlations["pairs"] if abs(p["r"]) >= 0.6]
        big = [g for g in group_differences if g["significant"] and g["eta_squared"] >= 0.14]
        return {
            "numeric": numeric_summary,
            "categorical": categorical_summary,
            "correlations": correlations,
            "group_differences": group_differences[:12],
            "summary": (f"{len(numeric)} numeric and {len(categorical)} categorical columns analysed; "
                        f"{len(strong)} strong correlations; {len(big)} large group differences"
                        + (f"; strongest: {strong[0]['a']} ~ {strong[0]['b']} (r = {fmt(strong[0]['r'])})"
                           if strong else "")),
        }
