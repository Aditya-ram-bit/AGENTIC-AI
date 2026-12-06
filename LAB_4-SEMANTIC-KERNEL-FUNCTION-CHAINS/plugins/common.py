"""Shared helpers used by all plugins."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

LAB_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = LAB_DIR / "data"
OUTPUT_DIR = LAB_DIR / "outputs"
LAB3_DATA_DIR = LAB_DIR.parent / "LAB_3-FASTAPI-DATASCIENCE" / "data"


class EDAInputError(ValueError):
    """Missing, wrong or unexpected input. The service wrapper reports it clearly instead of crashing."""


def require_dataframe(data, name: str = "data") -> pd.DataFrame:
    """Check that a function received a non-empty DataFrame (the output of an earlier step)."""
    if not isinstance(data, pd.DataFrame):
        raise EDAInputError(f"'{name}' must be a pandas DataFrame (the output of an earlier step), "
                            f"but got {type(data).__name__}.")
    if data.empty:
        raise EDAInputError(f"'{name}' has no rows or no columns.")
    return data


def require_dict(value, name: str, keys=()) -> dict:
    """Check that a function received the dict produced by an earlier step."""
    if not isinstance(value, dict):
        raise EDAInputError(f"'{name}' must be the dict returned by an earlier step, but got {type(value).__name__}.")
    missing = [k for k in keys if k not in value]
    if missing:
        raise EDAInputError(f"'{name}' is missing {', '.join(missing)}; was it produced by the right function?")
    return value


def to_jsonable(obj):
    """Convert numpy/pandas values (and NaN) into plain JSON values, recursively."""
    if isinstance(obj, dict):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [to_jsonable(v) for v in obj]
    if isinstance(obj, pd.DataFrame):
        return {"type": "DataFrame", "rows": len(obj), "columns": list(map(str, obj.columns))}
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        return None if math.isnan(obj) or math.isinf(obj) else round(float(obj), 6)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (pd.Timestamp,)):
        return obj.isoformat()
    if obj is pd.NA or obj is pd.NaT:
        return None
    if isinstance(obj, Path):
        return str(obj)
    return obj


def fmt(x, digits: int = 2) -> str:
    """Readable number: 3.0 -> '3', 5067.7431 -> '5067.74', 12345.6 -> '12,345.60' (years stay '1999')."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    sep = "," if abs(float(x)) >= 10_000 else ""
    if isinstance(x, (int, np.integer)) or float(x).is_integer():
        return f"{int(round(float(x))):{sep}}"
    return f"{float(x):{sep}.{digits}f}"


def plural(n: int, word: str, words: str | None = None) -> str:
    """plural(1, 'value') -> '1 value'; plural(3, 'value') -> '3 values'."""
    return f"{n:,} {word if n == 1 else (words or word + 's')}"


def short_path(path) -> str:
    """Path relative to the Lab 4 folder when it is inside it ('outputs/penguins/full_eda'), else unchanged."""
    p = Path(path).resolve()
    try:
        return p.relative_to(LAB_DIR).as_posix()
    except ValueError:
        return str(path)


def relativize(obj):
    """Replace absolute paths inside the Lab 4 folder by relative ones (so saved files look the same everywhere)."""
    if isinstance(obj, dict):
        return {k: relativize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [relativize(v) for v in obj]
    if isinstance(obj, (str, Path)) and str(obj).startswith(str(LAB_DIR)):
        return short_path(obj)
    return obj
