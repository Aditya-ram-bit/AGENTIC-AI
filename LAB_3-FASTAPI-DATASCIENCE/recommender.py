"""Data science core of the Movie Recommendation API (Lab 3).

This file has no FastAPI code: it loads the MovieLens data with pandas and does the analysis,
so it can also be used and tested on its own. main.py turns these functions into API endpoints.
"""
from __future__ import annotations

import difflib
import re
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent / "data"

# The 19 MovieLens genres (a few movies have "(no genres listed)").
GENRES = [
    "Action", "Adventure", "Animation", "Children", "Comedy", "Crime", "Documentary", "Drama",
    "Fantasy", "Film-Noir", "Horror", "IMAX", "Musical", "Mystery", "Romance", "Sci-Fi",
    "Thriller", "War", "Western",
]

# MovieLens writes "Matrix, The (1999)". These articles are moved to the front: "The Matrix".
_ARTICLES = ("The", "A", "An", "Les", "La", "Le", "L'", "Il", "El", "Das", "Der", "Die", "Los", "Las")
_YEAR_RE = re.compile(r"^(?P<name>.*?)\s*\((?P<year>\d{4})\)\s*$")


class MovieNotFoundError(Exception):
    """Raised when a movie id or title is not in the dataset (main.py turns it into HTTP 404)."""

    def __init__(self, query, suggestions=None):
        self.query = query
        self.suggestions = suggestions or []
        super().__init__(f"No movie found for {query!r}.")


class InvalidRequestError(ValueError):
    """Raised for inputs that pass type checks but make no sense together (HTTP 400)."""


# ---------------------------------------------------------------------------
# Title helpers
# ---------------------------------------------------------------------------
def split_title(raw: str) -> tuple[str, int | None]:
    """'Toy Story (1995)' -> ('Toy Story', 1995). Titles without a year give (title, None)."""
    raw = raw.strip()
    match = _YEAR_RE.match(raw)
    if match:
        return match.group("name").strip(), int(match.group("year"))
    return raw, None


def readable_title(name: str) -> str:
    """'Matrix, The' -> 'The Matrix'; 'City of Lost Children, The (Cité ...)' keeps the bracket part."""
    main, sep, rest = name.partition(" (")
    for article in _ARTICLES:
        suffix = f", {article}"
        if main.endswith(suffix):
            main = f"{article}{'' if article.endswith(chr(39)) else ' '}{main[: -len(suffix)]}"
            break
    return main + (sep + rest if sep else "")


def normalise(text: str) -> str:
    """Lower case, no punctuation, single spaces: used to compare titles typed by users."""
    text = re.sub(r"[^a-z0-9 ]+", " ", str(text).lower())
    return re.sub(r"\s+", " ", text).strip()


# ---------------------------------------------------------------------------
# The recommender
# ---------------------------------------------------------------------------
class MovieRecommender:
    """Loads the MovieLens data once and answers search, analysis and recommendation requests."""

    def __init__(self, data_dir: Path | str = DATA_DIR):
        data_dir = Path(data_dir)
        movies = pd.read_csv(data_dir / "movies.csv")
        self.ratings = pd.read_csv(data_dir / "ratings.csv")
        self.tags = pd.read_csv(data_dir / "tags.csv")
        links = pd.read_csv(data_dir / "links.csv", dtype={"imdbId": str})

        # --- cleaning: split title/year, readable title, genre list ---
        parts = movies["title"].map(split_title)
        movies["name"] = parts.map(lambda p: readable_title(p[0]))
        movies["year"] = parts.map(lambda p: p[1]).astype("Int64")
        movies["genre_list"] = movies["genres"].map(
            lambda g: [] if g == "(no genres listed)" else g.split("|")
        )

        # --- rating statistics per movie ---
        stats = self.ratings.groupby("movieId")["rating"].agg(num_ratings="count", mean_rating="mean")
        movies = movies.merge(stats, left_on="movieId", right_index=True, how="left")
        movies["num_ratings"] = movies["num_ratings"].fillna(0).astype(int)
        movies = movies.merge(links[["movieId", "imdbId"]], on="movieId", how="left")

        self.global_mean = float(self.ratings["rating"].mean())
        self.movies = movies.set_index("movieId", drop=False)

        # Lookup table: normalised title -> movie ids (with and without year, both title spellings).
        self._title_index: dict[str, list[int]] = {}
        for mid, raw, name, year in zip(movies["movieId"], movies["title"], movies["name"], movies["year"]):
            keys = {normalise(raw), normalise(name), normalise(split_title(raw)[0])}
            first, _, rest = name.partition(" ")
            if first in _ARTICLES and rest:  # "Matrix" also finds "The Matrix"
                keys.add(normalise(rest))
            if pd.notna(year):
                keys.add(normalise(f"{name} {year}"))
            for key in keys:
                self._title_index.setdefault(key, []).append(int(mid))
        self._display_titles = {self.display(mid): int(mid) for mid in movies["movieId"]}

    # ------------------------------------------------------------------ helpers
    def display(self, movie_id: int) -> str:
        """'The Matrix (1999)'."""
        row = self.movies.loc[movie_id]
        return f"{row['name']} ({row['year']})" if pd.notna(row["year"]) else row["name"]

    def movie_card(self, movie_id: int) -> dict:
        """Short description of one movie, used in every response."""
        row = self.movies.loc[movie_id]
        return {
            "movie_id": int(movie_id),
            "title": self.display(movie_id),
            "year": int(row["year"]) if pd.notna(row["year"]) else None,
            "genres": list(row["genre_list"]),
            "average_rating": round(float(row["mean_rating"]), 2) if row["num_ratings"] else None,
            "num_ratings": int(row["num_ratings"]),
        }

    def resolve(self, movie_id: int | None = None, title: str | None = None) -> int:
        """Find a movie by id or by title (case and punctuation do not matter, year optional).

        If several movies share the title (e.g. 'Titanic'), the most-rated one is used;
        add the year ('Titanic 1953') to pick another one.
        """
        if movie_id is not None:
            if movie_id not in self.movies.index:
                raise MovieNotFoundError(movie_id)
            return int(movie_id)
        key = normalise(title or "")
        if not key:
            raise InvalidRequestError("The movie title is empty.")
        ids = self._title_index.get(key)
        if ids:
            return int(max(ids, key=lambda i: self.movies.at[i, "num_ratings"]))
        suggestions = difflib.get_close_matches(title, list(self._display_titles), n=5, cutoff=0.6)
        if not suggestions:  # second try: titles that contain the words typed
            hits = self.movies[self.movies["name"].map(normalise).str.contains(re.escape(key), regex=True)]
            suggestions = [self.display(i) for i in hits.sort_values("num_ratings", ascending=False).index[:5]]
        raise MovieNotFoundError(title, suggestions)

    # ------------------------------------------------------------------ search and details
    def search(self, title=None, genre=None, year_from=None, year_to=None,
               min_ratings=0, sort_by="popularity", limit=10) -> dict:
        """Filter the catalogue (GET /movies)."""
        if year_from is not None and year_to is not None and year_from > year_to:
            raise InvalidRequestError(f"year_from ({year_from}) must not be after year_to ({year_to}).")
        df = self.movies
        if title:
            key = re.escape(normalise(title))
            df = df[df["name"].map(normalise).str.contains(key, regex=True)
                    | df["title"].map(normalise).str.contains(key, regex=True)]
        if genre:
            df = df[df["genre_list"].map(lambda g: genre in g)]
        if year_from is not None:
            df = df[df["year"] >= year_from]
        if year_to is not None:
            df = df[df["year"] <= year_to]
        df = df[df["num_ratings"] >= min_ratings]
        order = {
            "popularity": (["num_ratings", "mean_rating"], [False, False]),
            "rating": (["mean_rating", "num_ratings"], [False, False]),
            "year": (["year", "num_ratings"], [False, False]),
            "title": (["name"], [True]),
        }[sort_by]
        df = df.sort_values(order[0], ascending=order[1], na_position="last")
        return {"total_matches": int(len(df)), "movies": [self.movie_card(i) for i in df.index[:limit]]}

    def details(self, movie_id: int) -> dict:
        """Everything about one movie (GET /movies/{movie_id})."""
        movie_id = self.resolve(movie_id=movie_id)
        card = self.movie_card(movie_id)
        r = self.ratings.loc[self.ratings["movieId"] == movie_id, "rating"]
        distribution = {f"{s:.1f}": int((r == s).sum()) for s in np.arange(0.5, 5.01, 0.5)}
        top_tags = (self.tags.loc[self.tags["movieId"] == movie_id, "tag"].str.lower()
                    .value_counts().head(8).index.tolist())
        imdb = self.movies.at[movie_id, "imdbId"]
        card.update({
            "median_rating": float(r.median()) if len(r) else None,
            "rating_std": round(float(r.std()), 2) if len(r) > 1 else None,
            "rating_distribution": distribution,
            "top_tags": top_tags,
            "imdb_url": f"https://www.imdb.com/title/tt{imdb}/" if isinstance(imdb, str) else None,
        })
        return card

    # ------------------------------------------------------------------ analysis (EDA)
    def summary(self) -> dict:
        """Descriptive statistics of the whole dataset (GET /analysis/summary)."""
        r = self.ratings["rating"]
        n_users, n_movies = self.ratings["userId"].nunique(), len(self.movies)
        per_user = self.ratings.groupby("userId").size()
        rated = self.movies[self.movies["num_ratings"] > 0]
        most_rated = int(self.movies["num_ratings"].idxmax())
        return {
            "movies": n_movies,
            "users": int(n_users),
            "ratings": int(len(r)),
            "tags": int(len(self.tags)),
            "years_covered": [int(self.movies["year"].min()), int(self.movies["year"].max())],
            "sparsity_percent": round(100 * (1 - len(r) / (n_users * n_movies)), 2),
            "rating_mean": round(float(r.mean()), 3),
            "rating_median": float(r.median()),
            "rating_std": round(float(r.std()), 3),
            "rating_distribution": {f"{s:.1f}": int((r == s).sum()) for s in np.arange(0.5, 5.01, 0.5)},
            "ratings_per_user": {"min": int(per_user.min()), "median": float(per_user.median()),
                                 "max": int(per_user.max())},
            "ratings_per_movie": {"min": int(rated["num_ratings"].min()),
                                  "median": float(rated["num_ratings"].median()),
                                  "max": int(rated["num_ratings"].max())},
            "movies_without_ratings": int((self.movies["num_ratings"] == 0).sum()),
            "most_rated_movie": self.movie_card(most_rated),
        }

    def genre_stats(self, sort_by="movies") -> list[dict]:
        """Movies, ratings and average rating per genre (GET /analysis/genres)."""
        exploded = (self.movies[["movieId", "genre_list"]].reset_index(drop=True)
                    .explode("genre_list").dropna())
        merged = self.ratings.merge(exploded, on="movieId")
        rows = []
        for genre in GENRES:
            g = merged[merged["genre_list"] == genre]["rating"]
            n_movies = int((exploded["genre_list"] == genre).sum())
            rows.append({
                "genre": genre,
                "movies": n_movies,
                "share_of_movies_percent": round(100 * n_movies / len(self.movies), 1),
                "ratings": int(len(g)),
                "average_rating": round(float(g.mean()), 3) if len(g) else None,
            })
        key = {"movies": "movies", "ratings": "ratings", "average_rating": "average_rating",
               "genre": "genre"}[sort_by]
        return sorted(rows, key=lambda x: x[key], reverse=(key != "genre"))
