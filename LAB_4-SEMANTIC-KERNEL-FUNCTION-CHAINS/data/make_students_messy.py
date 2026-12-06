"""Create data/students_messy.csv: a SYNTHETIC student dataset with deliberate data quality problems.

It is generated (not real students), so the cleaning steps of the EDA chain have something to fix:
duplicates, missing values, numbers stored as text ("absent"), impossible marks (120, -5),
inconsistent labels ("CS", "cs ", "Cs"), a constant column, and outliers.
Run:  python data/make_students_messy.py      (seed 42, so the file is always the same)
"""
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
N = 150

ability = rng.normal(0, 1, N)                                        # hidden "talent" of each student
attendance = np.clip(82 + 8 * ability + rng.normal(0, 6, N), 40, 100).round(1)
study_hours = np.round(np.clip(rng.lognormal(2.1 + 0.25 * ability, 0.45), 1, 45), 1)
dept_options = ["CS", "Data Science", "Mathematics"]
department = rng.choice(dept_options, N, p=[0.45, 0.35, 0.20]).astype(object)
semester = rng.choice([2, 4, 6], N)


def marks(base, spread):
    raw = base + spread * ability + 0.6 * (study_hours - 9) + 0.15 * (attendance - 82) + rng.normal(0, 7, N)
    return np.clip(raw, 5, 100).round(0)


df = pd.DataFrame({
    "student_id": [f"S{i:03d}" for i in range(1, N + 1)],
    "department": department,
    "semester": semester,
    "batch": "2024",                                                  # constant column
    "attendance_pct": attendance,
    "study_hours_week": study_hours,
    "python_marks": marks(68, 11),
    "statistics_marks": marks(62, 12),
    "ml_marks": marks(60, 13),
    "assignment_submitted": rng.choice(["Yes", "No"], N, p=[0.8, 0.2]).astype(object),
})

# ---- deliberate problems ----
df.loc[rng.choice(N, 6, replace=False), "department"] = ["cs", "CS ", "Cs", "data science", "Data Science ", "mathematics"]
df.loc[rng.choice(N, 5, replace=False), "assignment_submitted"] = ["yes", "YES", "no", "Yes ", "no"]
df = df.astype({"python_marks": object, "ml_marks": object, "attendance_pct": object})
df.loc[rng.choice(N, 5, replace=False), "ml_marks"] = "absent"        # text in a numeric column
df.loc[rng.choice(N, 4, replace=False), "python_marks"] = np.nan      # missing values
df.loc[rng.choice(N, 5, replace=False), "attendance_pct"] = np.nan
df.loc[rng.choice(N, 3, replace=False), "study_hours_week"] = np.nan
df.loc[7, "python_marks"] = 120                                       # impossible marks
df.loc[23, "statistics_marks"] = -5
df.loc[41, "attendance_pct"] = 112.0                                  # impossible percentage
df.loc[64, "study_hours_week"] = 70.0                                 # possible, but an outlier
df = pd.concat([df, df.iloc[[3, 15, 30, 90]]], ignore_index=True)     # 4 duplicate rows

out = Path(__file__).resolve().parent / "students_messy.csv"
df.to_csv(out, index=False)
print(f"Saved {out.name}: {len(df)} rows x {df.shape[1]} columns")
