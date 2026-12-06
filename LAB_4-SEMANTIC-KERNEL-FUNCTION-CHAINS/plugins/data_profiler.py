"""Plugin 2 - DataProfiler: understand every column before touching the data."""
from __future__ import annotations

import re
from collections import Counter
from typing import Annotated, Any

import pandas as pd
from semantic_kernel.functions import kernel_function

from .common import require_dataframe

ID_NAME = re.compile(r"(^id$|_id$|^id_|[a-z]Id$|ID$)")
DATE_NAME = re.compile(r"(date|time|day|month_start|timestamp)", re.I)
BOOL_WORDS = {"yes", "no", "true", "false", "y", "n", "t", "f", "0", "1"}

# Column types used by the whole chain
TYPES = ("numeric", "numeric_as_text", "categorical", "boolean", "datetime", "text", "identifier", "constant", "empty")


class DataProfilerPlugin:
    """Infers the real type of each column and finds data quality problems."""

    @kernel_function(
        name="profile_dataset",
        description="Profile a DataFrame: inferred type of every column (numeric, categorical, identifier, ...), "
                    "missing values, duplicates, numbers stored as text, inconsistent labels and a 0-100 quality score.",
    )
    def profile_dataset(
        self,
        data: Annotated[Any, "pandas DataFrame from DataLoader.load_dataset"],
    ) -> Annotated[dict, "profile of the dataset"]:
        df = require_dataframe(data)
        columns = {str(name): self._profile_column(str(name), df[name]) for name in df.columns}
        rows = len(df)
        duplicates = int(df.duplicated().sum())
        missing_cells = int(df.isna().sum().sum())
        missing_pct = round(100 * missing_cells / df.size, 2)

        problems = []
        if duplicates:
            problems.append(f"{duplicates} duplicate rows")
        for name, c in columns.items():
            if c["type"] == "empty":
                problems.append(f"'{name}' is completely empty")
            elif c["type"] == "constant":
                problems.append(f"'{name}' has only one value ({c['examples'][0]!r}), so it carries no information")
            if c.get("repeated_ids"):
                problems.append(f"'{name}' is an identifier but {c['repeated_ids']} values are repeated")
            if c["type"] == "numeric_as_text":
                problems.append(f"'{name}' holds numbers stored as text; non-numeric values: "
                                + ", ".join(repr(v) for v in c["non_numeric_values"]))
            if c.get("inconsistent_labels"):
                groups = "; ".join(" / ".join(repr(v) for v in variants)
                                   for variants in c["inconsistent_labels"].values())
                problems.append(f"'{name}' has inconsistent labels: {groups}")
            if c["missing_percent"] >= 30 and c["type"] != "empty":
                problems.append(f"'{name}' is {c['missing_percent']}% missing")

        score = self._quality_score(columns, rows, duplicates, missing_pct)
        types = Counter(c["type"] for c in columns.values())
        type_text = ", ".join(f"{n} {t}" for t, n in types.most_common())
        return {
            "dataset": df.attrs.get("dataset_name", "data"),
            "rows": rows,
            "columns": df.shape[1],
            "memory_kb": round(df.memory_usage(deep=True).sum() / 1024, 1),
            "duplicate_rows": duplicates,
            "missing_cells": missing_cells,
            "missing_percent": missing_pct,
            "column_types": dict(types),
            "columns_detail": columns,
            "problems": problems,
            "quality_score": score,
            "summary": (f"{rows:,} rows x {df.shape[1]} columns ({type_text}); {missing_cells:,} missing cells, "
                        f"{duplicates} duplicates, {len(problems)} problems; quality {score}/100"),
        }

    # ------------------------------------------------------------------ one column
    @staticmethod
    def _profile_column(name: str, s: pd.Series) -> dict:
        n = len(s)
        non_null = s.dropna()
        missing = n - len(non_null)
        unique = int(non_null.nunique())
        info = {
            "dtype": str(s.dtype),
            "missing": int(missing),
            "missing_percent": round(100 * missing / n, 1),
            "unique": unique,
            "examples": [v.item() if hasattr(v, "item") else v for v in non_null.unique()[:3]],
        }
        if len(non_null) == 0:
            info["type"] = "empty"
            return info
        if unique == 1:
            info["type"] = "constant"
            return info

        if pd.api.types.is_bool_dtype(s):
            info["type"] = "boolean"
        elif pd.api.types.is_numeric_dtype(s):
            whole = bool((non_null % 1 == 0).all())
            if whole and ID_NAME.search(name) and unique >= 0.9 * len(non_null):
                info["type"] = "identifier"
            elif whole and unique <= 5 and len(non_null) >= 30:
                info["type"] = "categorical"          # small integer codes, e.g. semester 2/4/6
            else:
                info["type"] = "numeric"
        elif pd.api.types.is_datetime64_any_dtype(s):
            info["type"] = "datetime"
        else:
            text = non_null.astype(str).str.strip()
            as_number = pd.to_numeric(text, errors="coerce")
            share_numeric = as_number.notna().mean()
            lower = text.str.lower()
            if lower.nunique() == 2 and set(lower.unique()) <= BOOL_WORDS:
                info["type"] = "boolean"
            elif share_numeric >= 0.6:
                info["type"] = "numeric_as_text"
                info["non_numeric_values"] = sorted(text[as_number.isna()].unique().tolist())[:5]
                info["non_numeric_count"] = int(as_number.isna().sum())
            elif DATE_NAME.search(name) and pd.to_datetime(text, errors="coerce", format="mixed").notna().mean() >= 0.8:
                info["type"] = "datetime"
            elif ID_NAME.search(name) and unique >= 0.9 * len(non_null):
                info["type"] = "identifier"
            elif text.str.split().str.len().mean() >= 4:
                info["type"] = "text"                 # sentences, comments
            elif unique <= max(20, 0.05 * len(non_null)) or unique / len(non_null) <= 0.5:
                info["type"] = "categorical"
            else:
                info["type"] = "text"                 # many different short strings, e.g. titles

        if info["type"] == "identifier" and unique < len(non_null):
            info["repeated_ids"] = int(len(non_null) - unique)
        if info["type"] in ("categorical", "boolean") and not pd.api.types.is_numeric_dtype(s):
            text = non_null.astype(str)
            variants = text.groupby(text.str.strip().str.lower()).unique()
            messy = {k: sorted(v.tolist()) for k, v in variants.items() if len(v) > 1}
            if messy:
                info["inconsistent_labels"] = messy
        return info

    @staticmethod
    def _quality_score(columns: dict, rows: int, duplicates: int, missing_pct: float) -> int:
        """100 minus penalties: missing cells, duplicates, useless columns, wrong types, messy labels."""
        score = 100.0
        score -= min(30, missing_pct * 2)
        score -= min(20, 100 * duplicates / rows)
        score -= min(15, 5 * sum(c["type"] in ("empty", "constant") for c in columns.values()))
        score -= min(15, 5 * sum(c["type"] == "numeric_as_text" for c in columns.values()))
        score -= min(10, 3 * sum(bool(c.get("inconsistent_labels")) for c in columns.values()))
        return int(round(max(0.0, score)))
