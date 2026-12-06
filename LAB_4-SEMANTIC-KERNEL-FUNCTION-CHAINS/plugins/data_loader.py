"""Plugin 1 - DataLoader: load a dataset into a pandas DataFrame, with input validation."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Annotated, Any

import pandas as pd
from semantic_kernel.functions import kernel_function

from .common import DATA_DIR, LAB3_DATA_DIR, EDAInputError

SUPPORTED_EXTENSIONS = {".csv", ".tsv", ".json"}
MAX_FILE_MB = 100
MAX_ROWS = 500_000


def build_lab3_movies() -> pd.DataFrame:
    """Connection to Lab 3: one row per movie, built from the Lab 3 MovieLens files."""
    movies_csv, ratings_csv = LAB3_DATA_DIR / "movies.csv", LAB3_DATA_DIR / "ratings.csv"
    if not (movies_csv.exists() and ratings_csv.exists()):
        raise EDAInputError("Lab 3 was not found next to Lab 4 (expected ../LAB_3-FASTAPI-DATASCIENCE/data/). "
                            "Download the whole AGENTIC-AI repository to use 'lab3_movies'.")
    movies, ratings = pd.read_csv(movies_csv), pd.read_csv(ratings_csv)
    genres = movies["genres"].replace("(no genres listed)", "").str.split("|")
    stats = ratings.groupby("movieId")["rating"].agg(num_ratings="count", mean_rating="mean")
    df = pd.DataFrame({
        "movie_id": movies["movieId"],
        "title": movies["title"].str.replace(r"\s*\(\d{4}\)\s*$", "", regex=True).str.strip(),
        "year": pd.to_numeric(movies["title"].str.extract(r"\((\d{4})\)\s*$")[0], errors="coerce"),
        "main_genre": genres.map(lambda g: g[0] if g and g[0] else None),
        "n_genres": genres.map(lambda g: len([x for x in g if x])),
    })
    df = df.merge(stats, left_on="movie_id", right_index=True, how="left")
    df["num_ratings"] = df["num_ratings"].fillna(0).astype(int)  # no ratings = 0 ratings, not "unknown"
    df["mean_rating"] = df["mean_rating"].round(3)
    return df


BUILTIN_DATASETS = {
    "penguins": {
        "path": DATA_DIR / "penguins.csv",
        "description": "Palmer Penguins: 344 penguins, 3 species, body measurements (real data, CC0).",
        "valid_ranges": {},
    },
    "students_messy": {
        "path": DATA_DIR / "students_messy.csv",
        "description": "Synthetic student records with deliberate quality problems (for the cleaning step).",
        "valid_ranges": {"attendance_pct": [0, 100], "python_marks": [0, 100], "statistics_marks": [0, 100],
                         "ml_marks": [0, 100], "study_hours_week": [0, 80]},
    },
    "lab3_movies": {
        "builder": build_lab3_movies,
        "description": "Lab 3 connection: the MovieLens catalogue, one row per movie with its rating statistics.",
        "valid_ranges": {"mean_rating": [0.5, 5.0]},
    },
}


class DataLoaderPlugin:
    """Loads data from a built-in dataset name or a file path."""

    @kernel_function(name="list_datasets", description="List the built-in sample datasets and what they contain.")
    def list_datasets(self) -> Annotated[str, "JSON list of built-in datasets"]:
        return json.dumps([{"name": k, "description": v["description"]} for k, v in BUILTIN_DATASETS.items()],
                          indent=2)

    @kernel_function(
        name="load_dataset",
        description="Load a dataset into a pandas DataFrame. Accepts a built-in name (penguins, students_messy, "
                    "lab3_movies) or the path to a CSV, TSV or JSON file. Validates the file before and after reading.",
    )
    def load_dataset(
        self,
        source: Annotated[str, "Built-in dataset name or path to a .csv/.tsv/.json file"],
    ) -> Annotated[Any, "pandas DataFrame with the raw data"]:
        # Semantic Kernel cannot build a JSON schema for pd.DataFrame, so DataFrames are typed as Any.
        source = (source or "").strip().strip('"').strip("'")
        if not source:
            raise EDAInputError("No dataset given. Use a built-in name (" + ", ".join(BUILTIN_DATASETS)
                                + ") or the path to a CSV file.")
        if source.lower() in BUILTIN_DATASETS:
            entry = BUILTIN_DATASETS[source.lower()]
            df = entry["builder"]() if "builder" in entry else self._read_file(entry["path"])
            return self._check(df, source.lower())

        path = Path(source).expanduser()
        if not path.exists():
            raise EDAInputError(f"File not found: '{source}'. Give a correct path or a built-in dataset: "
                                + ", ".join(BUILTIN_DATASETS) + ".")
        if path.is_dir():
            raise EDAInputError(f"'{source}' is a folder; give the path of a file inside it.")
        return self._check(self._read_file(path), path.stem)

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _read_file(path: Path) -> pd.DataFrame:
        ext = path.suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise EDAInputError(f"'{path.name}' is not a supported file type ({ext or 'no extension'}). "
                                "Use .csv, .tsv or .json.")
        size_mb = path.stat().st_size / 1_048_576
        if size_mb == 0:
            raise EDAInputError(f"'{path.name}' is empty (0 bytes).")
        if size_mb > MAX_FILE_MB:
            raise EDAInputError(f"'{path.name}' is {size_mb:.0f} MB; the limit is {MAX_FILE_MB} MB.")

        if ext == ".json":
            try:
                return pd.read_json(path)
            except ValueError as err:
                raise EDAInputError(f"'{path.name}' is not a JSON table (list of records): {err}") from None

        encoding = "utf-8-sig"
        try:
            sample = path.read_text(encoding=encoding)[:20_000]
        except UnicodeDecodeError:
            encoding = "latin-1"
            sample = path.read_text(encoding=encoding)[:20_000]
        if not sample.strip():
            raise EDAInputError(f"'{path.name}' contains only empty lines.")
        if ext == ".tsv":
            sep = "\t"
        else:  # detect , ; tab or | automatically
            try:
                sep = csv.Sniffer().sniff(sample.splitlines()[0] + "\n" + "\n".join(sample.splitlines()[1:20]),
                                          delimiters=",;\t|").delimiter
            except csv.Error:
                sep = ","
        try:
            return pd.read_csv(path, sep=sep, encoding=encoding)
        except pd.errors.EmptyDataError:
            raise EDAInputError(f"'{path.name}' has no columns.") from None
        except pd.errors.ParserError as err:
            reason = str(err).strip().splitlines()[-1]
            raise EDAInputError(f"'{path.name}' could not be read as a table ({reason}). "
                                "Check that every row has the same number of values.") from None

    @staticmethod
    def _check(df: pd.DataFrame, name: str) -> pd.DataFrame:
        if df.shape[1] == 0:
            raise EDAInputError(f"'{name}' has no columns.")
        if len(df) == 0:
            raise EDAInputError(f"'{name}' has column names but no data rows.")
        if len(df) < 2:
            raise EDAInputError(f"'{name}' has only {len(df)} data row; at least 2 rows are needed for statistics.")
        if len(df) > MAX_ROWS:
            raise EDAInputError(f"'{name}' has {len(df):,} rows; the limit is {MAX_ROWS:,}.")
        df = df.copy()
        df.columns = [str(c).strip() for c in df.columns]
        # A saved pandas index ("Unnamed: 0" = 0, 1, 2, ...) is not real data.
        first = df.columns[0]
        if first.startswith("Unnamed") and pd.api.types.is_integer_dtype(df[first]) \
                and (df[first].to_numpy() == range(len(df))).all():
            df = df.drop(columns=first)
        df.attrs["dataset_name"] = name
        return df
