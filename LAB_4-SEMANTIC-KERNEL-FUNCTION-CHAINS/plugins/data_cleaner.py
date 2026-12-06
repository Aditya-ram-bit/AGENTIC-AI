"""Plugin 3 - DataCleaner: fix the problems found by the profiler, and log every change."""
from __future__ import annotations

from typing import Annotated, Any

import pandas as pd
from semantic_kernel.functions import kernel_function

from .common import EDAInputError, fmt, plural, require_dataframe, require_dict

MISSING_STRATEGIES = ("auto", "median", "mean", "mode", "drop")
OUTLIER_ACTIONS = ("flag", "cap", "remove")
IQR_FACTOR = 1.5


class DataCleanerPlugin:
    """Cleans a DataFrame step by step, guided by the profile."""

    @kernel_function(
        name="clean_dataset",
        description="Clean a DataFrame using its profile: remove duplicates and useless columns, convert numbers "
                    "stored as text, unify inconsistent labels, blank out values outside the valid ranges, treat "
                    "missing values and detect outliers (IQR rule). Returns the cleaned DataFrame and a log.",
    )
    def clean_dataset(
        self,
        data: Annotated[Any, "raw pandas DataFrame from DataLoader.load_dataset"],
        profile: Annotated[dict, "output of DataProfiler.profile_dataset for the same data"],
        missing_strategy: Annotated[str, "auto, median, mean, mode or drop"] = "auto",
        outlier_action: Annotated[str, "flag (only report), cap (clip to the IQR fences) or remove (drop rows)"] = "flag",
        drop_threshold: Annotated[float, "drop a column if more than this share of it is missing (0-1)"] = 0.5,
        valid_ranges: Annotated[dict | None, "optional rules {column: [min, max]}; {} = no rules"] = None,
    ) -> Annotated[dict, "cleaned DataFrame ('data'), cleaning log and column types"]:
        df = require_dataframe(data).copy()
        profile = require_dict(profile, "profile", keys=("columns_detail",))
        self._validate_options(missing_strategy, outlier_action, drop_threshold, valid_ranges)
        detail = profile["columns_detail"]
        if set(detail) != set(map(str, df.columns)):
            raise EDAInputError("The profile does not belong to this data (the columns are different). "
                                "Run DataProfiler.profile_dataset on the same DataFrame first.")
        types = {name: info["type"] for name, info in detail.items()}
        log: list[dict] = []
        rows_before, cols_before, missing_before = len(df), df.shape[1], int(df.isna().sum().sum())

        def note(step, action, count=None):
            log.append({"step": step, "action": action, **({"count": int(count)} if count is not None else {})})

        # 1. duplicates
        dupes = int(df.duplicated().sum())
        if dupes:
            df = df.drop_duplicates().reset_index(drop=True)
            note("duplicates", f"removed {plural(dupes, 'duplicate row')}", dupes)

        # 2. columns with no information
        useless = [c for c, t in types.items() if t in ("empty", "constant")]
        if useless:
            df = df.drop(columns=useless)
            note("useless columns", "dropped " + ", ".join(f"'{c}' ({types[c]})" for c in useless), len(useless))

        # 3. numbers stored as text -> numbers ("absent" becomes missing)
        for col in [c for c, t in types.items() if t == "numeric_as_text"]:
            converted = pd.to_numeric(df[col].astype("string").str.strip(), errors="coerce")
            lost = int(converted.isna().sum() - df[col].isna().sum())
            df[col] = converted.astype(float)
            types[col] = "numeric"
            note("types", f"'{col}': text converted to numbers; {plural(lost, 'non-numeric value')} became missing", lost)

        # 4. inconsistent labels -> the most common spelling ("cs", "CS " -> "CS")
        for col in [c for c, t in types.items() if t in ("categorical", "boolean") and c in df]:
            if pd.api.types.is_numeric_dtype(df[col]):
                continue
            text = df[col].astype("string").str.strip()
            key = text.str.lower()
            best = text.groupby(key).agg(lambda v: v.value_counts().idxmax())
            unified = key.map(best).where(text.notna())
            changed = int((unified.fillna("<NA>") != df[col].astype("string").fillna("<NA>")).sum())
            if changed:
                df[col] = unified.astype(object).where(unified.notna(), None)
                note("labels", f"'{col}': unified {plural(changed, 'label')} to {', '.join(sorted(best.unique()))}", changed)

        # 5. values outside the valid ranges -> missing (they are wrong, not just unusual)
        for col, (low, high) in (valid_ranges or {}).items():
            if col not in df:
                note("valid ranges", f"rule for '{col}' ignored: no such column")
                continue
            if not pd.api.types.is_numeric_dtype(df[col]):
                note("valid ranges", f"rule for '{col}' ignored: column is not numeric")
                continue
            bad = df[col].notna() & ~df[col].between(low, high)
            if bad.any():
                values = ", ".join(fmt(v) for v in df.loc[bad, col].unique()[:5])
                df.loc[bad, col] = float("nan")
                note("valid ranges", f"'{col}': {plural(int(bad.sum()), 'impossible value')} ({values}) outside "
                                     f"[{fmt(low)}, {fmt(high)}] set to missing", bad.sum())

        # 6. columns that are mostly missing
        mostly_missing = [c for c in df.columns
                          if df[c].isna().mean() > drop_threshold and types.get(c) != "identifier"]
        if mostly_missing:
            df = df.drop(columns=mostly_missing)
            note("mostly missing", f"dropped {', '.join(repr(c) for c in mostly_missing)} "
                                   f"(more than {drop_threshold:.0%} missing)", len(mostly_missing))

        # 7. outliers with the IQR rule (before filling, so filled values do not hide them)
        numeric = [c for c in df.columns if types.get(c) == "numeric" and pd.api.types.is_numeric_dtype(df[c])]
        outliers, outlier_rows = {}, pd.Series(False, index=df.index)
        for col in numeric:
            q1, q3 = df[col].quantile([0.25, 0.75])
            iqr = q3 - q1
            if iqr == 0 or pd.isna(iqr):
                continue
            low, high = q1 - IQR_FACTOR * iqr, q3 + IQR_FACTOR * iqr
            mask = df[col].notna() & ~df[col].between(low, high)
            if mask.any():
                outliers[col] = {"count": int(mask.sum()), "percent": round(100 * mask.mean(), 1),
                                 "lower_fence": round(float(low), 3), "upper_fence": round(float(high), 3),
                                 "examples": sorted({round(float(v), 3) for v in df.loc[mask, col]})[:5]}
                outlier_rows |= mask
                if outlier_action == "cap":
                    df[col] = df[col].clip(low, high)
        if outliers:
            total = int(outlier_rows.sum())
            if outlier_action == "remove":
                df = df.loc[~outlier_rows].reset_index(drop=True)
                note("outliers", f"removed {plural(total, 'row')} with outliers in {plural(len(outliers), 'column')}", total)
            elif outlier_action == "cap":
                note("outliers", f"capped outliers to the IQR fences in {', '.join(outliers)}", total)
            else:
                note("outliers", f"flagged {plural(total, 'row')} with outliers in {plural(len(outliers), 'column')} (kept)", total)

        # 8. missing values
        missing_now = int(df.isna().sum().sum())
        if missing_now:
            if missing_strategy == "drop":
                before = len(df)
                df = df.dropna().reset_index(drop=True)
                if df.empty:
                    raise EDAInputError("missing_strategy='drop' removed every row; use 'auto' instead.")
                note("missing values", f"dropped {plural(before - len(df), 'row')} with missing values", before - len(df))
            else:
                for col in [c for c in df.columns if df[c].isna().any()]:
                    count = int(df[col].isna().sum())
                    kind = types.get(col)
                    if kind == "numeric" and missing_strategy in ("auto", "median", "mean"):
                        how = "mean" if missing_strategy == "mean" else "median"
                        value = df[col].mean() if how == "mean" else df[col].median()
                    elif kind in ("identifier", "datetime"):
                        note("missing values", f"'{col}': {plural(count, 'missing value')} left as they are ({kind})")
                        continue
                    elif kind == "text" and missing_strategy == "auto":
                        how, value = "placeholder", "Unknown"
                    else:
                        how, value = "most frequent value", df[col].mode(dropna=True).iloc[0]
                    df[col] = df[col].fillna(value)
                    shown = fmt(value) if isinstance(value, (int, float)) else repr(value)
                    note("missing values", f"'{col}': filled {plural(count, 'missing value')} with the {how} ({shown})",
                         count)

        kept_types = {c: types[c] for c in df.columns}
        missing_after = int(df.isna().sum().sum())
        return {
            "data": df,
            "log": log,
            "column_types": kept_types,
            "outliers": outliers,
            "options": {"missing_strategy": missing_strategy, "outlier_action": outlier_action,
                        "drop_threshold": drop_threshold, "valid_ranges": valid_ranges or {}},
            "rows_before": rows_before, "rows_after": len(df),
            "columns_before": cols_before, "columns_after": df.shape[1],
            "missing_before": missing_before, "missing_after": missing_after,
            "summary": (f"{rows_before:,} -> {len(df):,} rows, {cols_before} -> {df.shape[1]} columns, "
                        f"missing {missing_before:,} -> {missing_after:,}; {len(log)} cleaning actions"),
        }

    @staticmethod
    def _validate_options(missing_strategy, outlier_action, drop_threshold, valid_ranges):
        if missing_strategy not in MISSING_STRATEGIES:
            raise EDAInputError(f"missing_strategy must be one of {', '.join(MISSING_STRATEGIES)}, "
                                f"not {missing_strategy!r}.")
        if outlier_action not in OUTLIER_ACTIONS:
            raise EDAInputError(f"outlier_action must be one of {', '.join(OUTLIER_ACTIONS)}, not {outlier_action!r}.")
        if not isinstance(drop_threshold, (int, float)) or not 0 < drop_threshold <= 1:
            raise EDAInputError(f"drop_threshold must be a number between 0 and 1, not {drop_threshold!r}.")
        if valid_ranges is None:
            return
        if not isinstance(valid_ranges, dict):
            raise EDAInputError("valid_ranges must be a dict like {'marks': [0, 100]}.")
        for col, rng in valid_ranges.items():
            if (not isinstance(rng, (list, tuple)) or len(rng) != 2
                    or not all(isinstance(v, (int, float)) for v in rng) or rng[0] >= rng[1]):
                raise EDAInputError(f"valid_ranges['{col}'] must be [min, max] with min < max, not {rng!r}.")
