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
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

DATA_DIR = Path(__file__).resolve().parent / "data"
METHODS = ("content", "collaborative", "hybrid")
NEUTRAL_RATING = 3.0   # ratings above this count as "liked", below as "disliked"
SHRINKAGE = 10         # collaborative similarity is trusted more when more users rated both movies
CONTENT_WEIGHT = 0.2   # chosen with evaluate.py; hybrid = CONTENT_WEIGHT x content + (1 - CONTENT_WEIGHT) x collaborative (both scaled 0-1)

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

    def __init__(self, data_dir: Path | str = DATA_DIR, ratings: pd.DataFrame | None = None):
        """ratings: optional training ratings to use instead of ratings.csv (used by evaluate.py)."""
        data_dir = Path(data_dir)
        movies = pd.read_csv(data_dir / "movies.csv")
        self.ratings = pd.read_csv(data_dir / "ratings.csv") if ratings is None else ratings.copy()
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

        # Machine learning models (see the two methods below).
        self._ids = self.movies.index.to_numpy()
        self._pos = {int(mid): i for i, mid in enumerate(self._ids)}
        self._build_content_model()
        self._build_collaborative_model()

    # ------------------------------------------------------------------ ML models
    def _build_content_model(self):
        """Content-based filtering: describe each movie as text and turn it into a TF-IDF vector.

        Text = genres + user tags + decade, e.g. 'genre_animation genre_comedy pixar decade_1990s'.
        TF-IDF gives rare, informative words (a tag like 'pixar') more weight than common ones
        ('genre_drama'). Two movies are similar when their vectors point the same way (cosine).
        """
        clean_tags = (self.tags["tag"].astype(str).str.lower().str.strip()
                      .str.replace(r"[^a-z0-9]+", "_", regex=True).str.strip("_"))
        tag_text = self.tags.assign(tag=clean_tags).groupby("movieId")["tag"].apply(" ".join)
        docs = []
        for mid, genres, year in zip(self._ids, self.movies["genre_list"], self.movies["year"]):
            words = [f"genre_{g.lower().replace('-', '')}" for g in genres]
            if pd.notna(year):
                words.append(f"decade_{int(year) // 10 * 10}s")
            words.append(tag_text.get(mid, ""))
            docs.append(" ".join(words))
        self.vectorizer = TfidfVectorizer(token_pattern=r"[^ ]+", sublinear_tf=True)
        self.content_matrix = self.vectorizer.fit_transform(docs)  # one L2-normalised row per movie

    def _build_collaborative_model(self):
        """Item-based collaborative filtering: two movies are similar when the same users rate them alike.

        Each movie becomes a vector of its ratings by the 610 users, after subtracting every user's
        own average (some users rate everything high). Cosine similarity of these vectors is the
        'adjusted cosine'. It needs no information about the movie itself.
        """
        users = self.ratings["userId"].astype("category")
        rows = users.cat.codes.to_numpy()
        cols = self.ratings["movieId"].map(self._pos).to_numpy()
        centred = (self.ratings["rating"]
                   - self.ratings.groupby("userId")["rating"].transform("mean")).to_numpy()
        shape = (len(users.cat.categories), len(self._ids))
        ratings_matrix = sparse.csr_matrix((centred, (rows, cols)), shape=shape)
        self.item_vectors = normalize(ratings_matrix.T.tocsr())          # movie x user
        self._rated_by = sparse.csr_matrix((np.ones(len(rows)), (rows, cols)), shape=shape).T.tocsr()

    def _content_similarity(self, idx) -> np.ndarray:
        """Cosine similarity of movie(s) idx to every movie: shape (movies,) or (movies, k)."""
        return np.asarray((self.content_matrix @ self.content_matrix[idx].T).todense()).squeeze()

    def _collaborative_similarity(self, idx) -> np.ndarray:
        """Adjusted cosine, shrunk towards 0 when few users rated both movies."""
        sim = np.asarray((self.item_vectors @ self.item_vectors[idx].T).todense())
        common = np.asarray((self._rated_by @ self._rated_by[idx].T).todense())
        return (sim * common / (common + SHRINKAGE)).squeeze()

    def _candidates(self, min_ratings=0, genre=None, exclude=()) -> np.ndarray:
        """True for movies that may be recommended."""
        mask = (self.movies["num_ratings"] >= min_ratings).to_numpy(copy=True)
        if genre:
            mask &= self.movies["genre_list"].map(lambda g: genre in g).to_numpy()
        for mid in exclude:
            if mid in self._pos:
                mask[self._pos[mid]] = False
        return mask

    def _rank(self, scores, mask, n) -> list[int]:
        """Positions of the n best positive scores; ties go to the more-rated movie."""
        pos = np.flatnonzero(mask & (scores > 1e-9))
        order = np.lexsort((-self.movies["num_ratings"].to_numpy()[pos], -scores[pos]))
        return pos[order[:n]].tolist()

    @staticmethod
    def _scale(scores, mask) -> np.ndarray:
        """Divide by the best candidate score so content and collaborative scores are comparable."""
        top = scores[mask].max(initial=0.0)
        return scores / top if top > 0 else scores

    def _shared_features(self, a, b) -> str:
        """Plain-language reason why two movies are similar in content."""
        ga, gb = self.movies.at[a, "genre_list"], self.movies.at[b, "genre_list"]
        genres = [g for g in ga if g in gb]
        ta = set(self.tags.loc[self.tags["movieId"] == a, "tag"].str.lower())
        tb = set(self.tags.loc[self.tags["movieId"] == b, "tag"].str.lower())
        tags = sorted(ta & tb)[:3]
        parts = []
        if genres:
            parts.append("genres " + ", ".join(genres))
        if tags:
            parts.append("tags " + ", ".join(tags))
        return "shares " + "; ".join(parts) if parts else "similar decade"

    # ------------------------------------------------------------------ custom action 1: top rated
    def top_rated(self, genre=None, n=10, min_ratings=20, year_from=None, year_to=None,
                  exclude=()) -> dict:
        """Best movies by the IMDb-style weighted rating (good for new users with no history).

        WR = v/(v+m) * R + m/(v+m) * C, where R = movie average, v = its number of ratings,
        C = average of all ratings and m = min_ratings. A 5.0 average from 2 people no longer
        beats a 4.4 average from 300 people.
        """
        if year_from is not None and year_to is not None and year_from > year_to:
            raise InvalidRequestError(f"year_from ({year_from}) must not be after year_to ({year_to}).")
        df = self.movies[self._candidates(min_ratings, genre, exclude)]
        if year_from is not None:
            df = df[df["year"] >= year_from]
        if year_to is not None:
            df = df[df["year"] <= year_to]
        v, r, m, c = df["num_ratings"], df["mean_rating"], min_ratings, self.global_mean
        wr = (v / (v + m) * r + m / (v + m) * c).sort_values(ascending=False)
        results = []
        for mid, score in wr.head(n).items():
            card = self.movie_card(mid)
            card["weighted_rating"] = round(float(score), 3)
            results.append(card)
        return {"formula": "WR = v/(v+m)*R + m/(v+m)*C", "C_mean_of_all_ratings": round(c, 3),
                "m_min_ratings": m, "movies_considered": int(len(df)), "movies": results}

    # ------------------------------------------------------------------ custom action 2: similar movies
    def similar(self, movie_id=None, title=None, n=10, method="hybrid", min_ratings=10) -> dict:
        """Movies most similar to one movie ('people who liked X may also like ...')."""
        mid = self.resolve(movie_id, title)
        idx = self._pos[mid]
        mask = self._candidates(min_ratings, exclude=[mid])
        content = self._content_similarity(idx) if method in ("content", "hybrid") else None
        collab = self._collaborative_similarity(idx) if method in ("collaborative", "hybrid") else None
        if method == "content":
            scores = content
        elif method == "collaborative":
            scores = collab
        else:
            scores = CONTENT_WEIGHT * self._scale(content, mask) + (1 - CONTENT_WEIGHT) * self._scale(collab, mask)

        recommendations = []
        for p in self._rank(scores, mask, n):
            other = int(self._ids[p])
            card = self.movie_card(other)
            card["score"] = round(float(scores[p]), 3)
            reasons = []
            if content is not None:
                reasons.append(self._shared_features(mid, other))
            if collab is not None:
                both = int((self._rated_by[idx].multiply(self._rated_by[p])).sum())
                reasons.append(f"{both} users rated both, with similar opinions")
            card["reason"] = "; ".join(reasons)
            recommendations.append(card)

        note = None
        if method != "content" and self.movies.at[mid, "num_ratings"] < 5:
            note = (f"Only {self.movies.at[mid, 'num_ratings']} users rated this movie, so collaborative "
                    "results are weak. Try method=content.")
        if not recommendations:
            note = "No similar movie passed the filters. Try a lower min_ratings or another method."
        return {"movie": self.movie_card(mid), "method": method, "recommendations": recommendations,
                "note": note}

    # ------------------------------------------------------------------ custom action 3: for one user
    def recommend_for_user(self, rated, n=10, method="hybrid", genre=None, min_ratings=10,
                           exclude=()) -> dict:
        """Personal recommendations from the movies a user rated: [(movie_id, rating), ...].

        Ratings above 3 stars pull recommendations towards a movie, ratings below 3 push them away.
        content:       the user's taste vector = sum of (rating - 3) x TF-IDF vector of each movie.
        collaborative: score = sum of (rating - 3) x similarity of each rated movie to the candidate,
                       and predicted rating = 3 + that sum / sum of |similarities|.
        """
        ids = [int(m) for m, _ in rated]
        if len(set(ids)) != len(ids):
            dupes = sorted({self.display(m) for m in ids if ids.count(m) > 1})
            raise InvalidRequestError(f"Each movie may be rated only once. Repeated: {', '.join(dupes)}.")
        weights = np.array([float(r) for _, r in rated]) - NEUTRAL_RATING
        if not weights.any():  # every rating is exactly 3: treat them as mild likes
            weights = np.ones_like(weights)
        idxs = [self._pos[m] for m in ids]
        mask = self._candidates(min_ratings, genre, exclude=list(ids) + list(exclude))

        content_sim = self._content_similarity(idxs).reshape(len(self._ids), -1) \
            if method in ("content", "hybrid") else None
        collab_sim = self._collaborative_similarity(idxs).reshape(len(self._ids), -1) \
            if method in ("collaborative", "hybrid") else None
        content_score = content_sim @ weights if content_sim is not None else None
        collab_score = collab_sim @ weights if collab_sim is not None else None
        if method == "content":
            scores = content_score
        elif method == "collaborative":
            scores = collab_score
        else:
            scores = (CONTENT_WEIGHT * self._scale(content_score, mask)
                      + (1 - CONTENT_WEIGHT) * self._scale(collab_score, mask))

        recommendations = []
        for p in self._rank(scores, mask, n):
            card = self.movie_card(int(self._ids[p]))
            card["score"] = round(float(scores[p]), 3)
            contribution = sum(s[p] * weights for s in (content_sim, collab_sim) if s is not None)
            best = int(np.argmax(contribution))
            card["because_you_liked"] = self.display(ids[best]) if contribution[best] > 0 else None
            if collab_sim is not None:
                support = np.abs(collab_sim[p]).sum()
                if support > 0.05:
                    pred = NEUTRAL_RATING + float(collab_sim[p] @ weights) / float(support)
                    card["predicted_rating"] = round(min(5.0, max(0.5, pred)), 2)
            recommendations.append(card)

        note = None
        if (weights <= 0).all():
            note = ("You did not rate any movie above 3 stars, so these recommendations only steer away from "
                    "what you disliked. Add a few movies you liked for better results.")
        if not recommendations:
            # Cold start: fall back to the top-rated movies, skipping anything close to a disliked movie.
            too_close = [int(self._ids[p]) for p in np.flatnonzero(scores < -1e-9)]
            recommendations = self.top_rated(genre=genre, n=n, min_ratings=max(min_ratings, 1),
                                             exclude=list(ids) + list(exclude) + too_close)["movies"]
            note = ("You did not rate any movie above 3 stars, so these are top-rated movies that are not "
                    "similar to the ones you disliked. Add a few movies you liked for better results."
                    if (weights <= 0).all() else
                    "Nothing matched your ratings and filters, so these are the top-rated movies instead.")
        return {"method": method, "profile": self.taste_profile(rated),
                "recommendations": recommendations, "note": note}

    def taste_profile(self, rated) -> dict:
        """Descriptive statistics of the ratings the user gave (shown with the recommendations)."""
        df = pd.DataFrame(rated, columns=["movieId", "rating"])
        df["genre"] = df["movieId"].map(lambda m: self.movies.at[m, "genre_list"])
        per_genre = df.explode("genre").dropna().groupby("genre")["rating"].agg(["mean", "count"])
        per_genre = per_genre.sort_values(["mean", "count"], ascending=False)
        return {
            "movies_rated": int(len(df)),
            "average_rating_given": round(float(df["rating"].mean()), 2),
            "liked_4_or_more": int((df["rating"] >= 4).sum()),
            "disliked_2_or_less": int((df["rating"] <= 2).sum()),
            "favourite_genres": [{"genre": g, "average_rating": round(float(row["mean"]), 2),
                                  "movies": int(row["count"])} for g, row in per_genre.head(3).iterrows()],
        }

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
