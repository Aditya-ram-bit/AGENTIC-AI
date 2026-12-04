"""How good are the recommendations? Offline evaluation with "leave one out" (hit rate @ 10).

For every user: hide the movie they rated last with 4 stars or more, give the recommender up to
50 of their earlier ratings, and check whether the hidden movie appears in the top 10.
The hidden ratings are removed before the models are built, so no recommender has seen the answer.
A higher hit rate means the recommender predicts what people actually watched and liked next.

Run:  python evaluate.py        (about 2 minutes; results go to results/evaluation.md and .json)
"""
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

import recommender
from recommender import DATA_DIR, MovieRecommender

TOP_N = 10
PROFILE_SIZE = 50
MIN_RATINGS = 10                       # same default as the API
HYBRID_WEIGHTS = (0.1, 0.2, 0.3, 0.5)  # experiment: share of the content score in the hybrid
OUT = Path(__file__).resolve().parent / "results"


def make_cases(all_ratings):
    """For each user: (hidden movie, earlier ratings shown to the recommender, movies to never recommend)."""
    counts = all_ratings.groupby("movieId").size()
    eligible = set(counts[counts > MIN_RATINGS].index)  # still >= MIN_RATINGS after hiding one rating
    cases = []
    for user, history in all_ratings.sort_values("timestamp").groupby("userId"):
        liked = history[(history["rating"] >= 4) & history["movieId"].isin(eligible)]
        if liked.empty:
            continue
        hidden = int(liked["movieId"].iloc[-1])
        earlier = history[history["timestamp"] <= liked["timestamp"].iloc[-1]]
        earlier = earlier[earlier["movieId"] != hidden].tail(PROFILE_SIZE)
        if len(earlier) >= 5:
            rated = list(zip(earlier["movieId"].astype(int), earlier["rating"].astype(float)))
            seen = set(history["movieId"].astype(int)) - {hidden}
            cases.append((user, hidden, rated, seen))
    return cases


def hit_rate(rec, cases, method) -> float:
    hits = 0
    for _, hidden, rated, seen in cases:
        result = rec.recommend_for_user(rated, n=TOP_N, method=method, min_ratings=MIN_RATINGS, exclude=seen)
        hits += hidden in [m["movie_id"] for m in result["recommendations"]]
    return round(100 * hits / len(cases), 1)


def main():
    start = time.time()
    all_ratings = pd.read_csv(DATA_DIR / "ratings.csv")
    cases = make_cases(all_ratings)

    # Build the models WITHOUT the hidden ratings (no data leakage).
    hidden_pairs = {(u, h) for u, h, _, _ in cases}
    keep = [(u, m) not in hidden_pairs for u, m in zip(all_ratings["userId"], all_ratings["movieId"])]
    rec = MovieRecommender(ratings=all_ratings[keep])
    candidates = sorted(rec.movies.index[rec.movies["num_ratings"] >= MIN_RATINGS])
    popular = [m["movie_id"] for m in rec.top_rated(n=len(candidates), min_ratings=MIN_RATINGS)["movies"]]

    # Baselines: random movies and the same top-rated chart for everybody.
    rng = np.random.default_rng(42)
    random_hits = top_hits = 0
    for _, hidden, _, seen in cases:
        pool = [m for m in candidates if m not in seen]
        random_hits += hidden in set(rng.choice(pool, TOP_N, replace=False).tolist())
        top_hits += hidden in [m for m in popular if m not in seen][:TOP_N]
    users = len(cases)
    rows = {"random": round(100 * random_hits / users, 1), "top_rated": round(100 * top_hits / users, 1)}
    for method in ("content", "collaborative", "hybrid"):
        rows[method] = hit_rate(rec, cases, method)

    # Experiment: how much should the content score count in the hybrid?
    default_weight = recommender.CONTENT_WEIGHT
    sweep = {}
    for w in HYBRID_WEIGHTS:
        recommender.CONTENT_WEIGHT = w
        sweep[str(w)] = rows["hybrid"] if w == default_weight else hit_rate(rec, cases, "hybrid")
    recommender.CONTENT_WEIGHT = default_weight

    report = {"users_evaluated": users, "top_n": TOP_N, "profile_size": PROFILE_SIZE,
              "min_ratings": MIN_RATINGS, "candidate_movies": len(candidates),
              "hybrid_content_weight": default_weight, "hit_rate_percent": rows,
              "hybrid_weight_experiment": sweep, "seconds": round(time.time() - start, 1)}
    OUT.mkdir(exist_ok=True)
    (OUT / "evaluation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    labels = {"random": "Random movies (baseline)", "top_rated": "Top-rated chart, same for everyone (baseline)",
              "content": "Content-based (TF-IDF)", "collaborative": "Collaborative filtering",
              "hybrid": f"Hybrid ({default_weight:.0%} content + {1 - default_weight:.0%} collaborative)"}
    lines = ["# Evaluation of the recommenders: hit rate @ 10", "",
             f"Leave-one-out on {users} users: each user's last movie rated 4 stars or more was hidden "
             "(and removed before the models were built), "
             f"the recommender saw up to {PROFILE_SIZE} earlier ratings, and a *hit* means the hidden movie was "
             f"in the top {TOP_N} (out of {len(candidates):,} movies with at least {MIN_RATINGS} ratings).", "",
             "| Recommender | Hit rate @ 10 |", "|---|---|"]
    lines += [f"| {labels[k]} | {v} % |" for k, v in rows.items()]
    lines += ["", "## Experiment: weight of the content score in the hybrid", "",
              "| Content weight | Hybrid hit rate @ 10 |", "|---|---|"]
    lines += [f"| {float(w):.1f} | {v} % |" for w, v in sweep.items()]
    lines += ["", f"Run time: {report['seconds']} s. Generated by `python evaluate.py`."]
    (OUT / "evaluation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
