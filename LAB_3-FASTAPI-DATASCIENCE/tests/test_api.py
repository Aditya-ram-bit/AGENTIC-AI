"""API tests with valid and invalid inputs (run: python -m pytest -v)."""
import json
from pathlib import Path

import main
from recommender import readable_title, split_title

ANIMATION_FAN = {"ratings": [{"title": "Toy Story", "rating": 5}, {"title": "Finding Nemo", "rating": 4.5},
                             {"title": "Shrek", "rating": 4}, {"title": "Saw", "rating": 1}], "n": 10}


def titles(movies):
    return [m["title"] for m in movies]


# ---------------------------------------------------------------- home and documentation
def test_home_lists_endpoints(client):
    r = client.get("/")
    assert r.status_code == 200
    body = r.json()
    assert "POST /recommend/for-me" in body["endpoints"] and body["docs"] == "/docs"


def test_docs_redoc_and_openapi_are_served(client):
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200
    spec = client.get("/openapi.json").json()
    assert spec["openapi"].startswith("3.")
    assert {"/", "/movies", "/movies/{movie_id}", "/recommend/top-rated", "/recommend/similar",
            "/recommend/for-me", "/analysis/summary", "/analysis/genres"} <= set(spec["paths"])
    assert "post" in spec["paths"]["/recommend/for-me"]


def test_saved_openapi_json_is_up_to_date():
    saved = json.loads((Path(__file__).resolve().parents[1] / "openapi.json").read_text(encoding="utf-8"))
    assert saved == json.loads(json.dumps(main.app.openapi())), "run: python export_openapi.py"


# ---------------------------------------------------------------- title cleaning
def test_title_cleaning():
    assert split_title("Toy Story (1995)") == ("Toy Story", 1995)
    assert readable_title("Matrix, The") == "The Matrix"
    assert split_title("Babylon 5") == ("Babylon 5", None)


# ---------------------------------------------------------------- GET /movies
def test_search_by_title(client):
    body = client.get("/movies", params={"title": "toy story"}).json()
    assert body["total_matches"] >= 3 and body["movies"][0]["title"] == "Toy Story (1995)"


def test_search_by_genre_and_years(client):
    params = {"genre": "Sci-Fi", "year_from": 2000, "year_to": 2010, "limit": 20}
    movies = client.get("/movies", params=params).json()["movies"]
    assert movies and all("Sci-Fi" in m["genres"] and 2000 <= m["year"] <= 2010 for m in movies)


def test_search_years_in_wrong_order_gives_400(client):
    r = client.get("/movies", params={"year_from": 2010, "year_to": 2000})
    assert r.status_code == 400 and r.json()["error"] == "invalid_request"


def test_search_unknown_genre_gives_422(client):
    r = client.get("/movies", params={"genre": "Bollywood"})
    assert r.status_code == 422 and r.json()["details"][0]["field"] == "query.genre"


def test_search_limit_out_of_range_gives_422(client):
    assert client.get("/movies", params={"limit": 0}).status_code == 422
    assert client.get("/movies", params={"limit": 51}).status_code == 422


# ---------------------------------------------------------------- GET /movies/{movie_id}
def test_movie_details(client):
    m = client.get("/movies/2571").json()
    assert m["title"] == "The Matrix (1999)"
    assert sum(m["rating_distribution"].values()) == m["num_ratings"]
    assert m["imdb_url"].startswith("https://www.imdb.com/title/tt")


def test_unknown_movie_id_gives_404(client):
    r = client.get("/movies/999999")
    assert r.status_code == 404 and r.json()["error"] == "movie_not_found"


def test_movie_id_wrong_type_gives_422(client):
    assert client.get("/movies/abc").status_code == 422
    assert client.get("/movies/0").status_code == 422


# ---------------------------------------------------------------- custom action 1: top rated
def test_top_rated_is_sorted_by_weighted_rating(client):
    body = client.get("/recommend/top-rated", params={"n": 10}).json()
    wr = [m["weighted_rating"] for m in body["movies"]]
    assert wr == sorted(wr, reverse=True)
    c = body["C_mean_of_all_ratings"]
    for m in body["movies"]:  # the weighted rating lies between the movie average and the global mean
        assert min(m["average_rating"], c) - 1e-3 <= m["weighted_rating"] <= max(m["average_rating"], c) + 1e-3


def test_top_rated_by_genre(client):
    movies = client.get("/recommend/top-rated", params={"genre": "Horror", "n": 5}).json()["movies"]
    assert len(movies) == 5 and all("Horror" in m["genres"] for m in movies)


def test_top_rated_min_ratings_zero_gives_422(client):
    assert client.get("/recommend/top-rated", params={"min_ratings": 0}).status_code == 422


# ---------------------------------------------------------------- custom action 2: similar (ML)
def test_similar_content_toy_story(client):
    body = client.get("/recommend/similar", params={"title": "Toy Story", "method": "content"}).json()
    found = titles(body["recommendations"])
    assert body["movie"]["title"] == "Toy Story (1995)" and "Toy Story (1995)" not in found
    assert "Toy Story 2 (1999)" in found[:5]
    assert "Animation" in body["recommendations"][0]["reason"]


def test_similar_collaborative(client):
    body = client.get("/recommend/similar", params={"title": "The Matrix", "method": "collaborative"}).json()
    assert len(body["recommendations"]) == 10
    assert all("users rated both" in m["reason"] for m in body["recommendations"])


def test_similar_hybrid_scores_are_sorted(client):
    recs = client.get("/recommend/similar", params={"movie_id": 1, "method": "hybrid"}).json()["recommendations"]
    scores = [m["score"] for m in recs]
    assert scores == sorted(scores, reverse=True) and scores[0] <= 1.0


def test_similar_by_id_equals_by_title(client):
    a = client.get("/recommend/similar", params={"movie_id": 1}).json()
    b = client.get("/recommend/similar", params={"title": "toy story (1995)"}).json()
    assert titles(a["recommendations"]) == titles(b["recommendations"])


def test_similar_without_title_or_id_gives_400(client):
    r = client.get("/recommend/similar")
    assert r.status_code == 400 and "title" in r.json()["message"]


def test_similar_typo_gives_404_with_suggestion(client):
    r = client.get("/recommend/similar", params={"title": "Toy Stroy"})
    assert r.status_code == 404 and "Toy Story (1995)" in r.json()["suggestions"]


def test_similar_unknown_method_gives_422(client):
    assert client.get("/recommend/similar", params={"title": "Toy Story", "method": "magic"}).status_code == 422


# ---------------------------------------------------------------- custom action 3: for me (POST, ML)
def test_for_me_valid(client):
    r = client.post("/recommend/for-me", json=ANIMATION_FAN)
    assert r.status_code == 200
    body = r.json()
    rated = {m["movie_id"] for m in body["matched_movies"]}
    assert len(body["recommendations"]) == 10
    assert not rated & {m["movie_id"] for m in body["recommendations"]}  # nothing already rated
    assert body["profile"]["favourite_genres"][0]["average_rating"] == 4.5
    assert body["matched_movies"][3]["matched_to"] == "Saw (2004)"


def test_for_me_collaborative_predicts_ratings(client):
    body = client.post("/recommend/for-me", json={**ANIMATION_FAN, "method": "collaborative"}).json()
    predicted = [m["predicted_rating"] for m in body["recommendations"]]
    assert all(p is not None and 0.5 <= p <= 5 for p in predicted)


def test_for_me_genre_filter(client):
    body = client.post("/recommend/for-me", json={**ANIMATION_FAN, "genre": "Comedy"}).json()
    assert all("Comedy" in m["genres"] for m in body["recommendations"])


def test_for_me_rating_above_5_gives_422(client):
    r = client.post("/recommend/for-me", json={"ratings": [{"title": "Toy Story", "rating": 6}]})
    assert r.status_code == 422 and r.json()["details"][0]["field"] == "ratings.0.rating"


def test_for_me_rating_not_half_step_gives_422(client):
    r = client.post("/recommend/for-me", json={"ratings": [{"title": "Toy Story", "rating": 3.3}]})
    assert r.status_code == 422 and "steps of 0.5" in r.json()["details"][0]["problem"]


def test_for_me_movie_without_title_or_id_gives_422(client):
    r = client.post("/recommend/for-me", json={"ratings": [{"rating": 4}]})
    assert r.status_code == 422 and "title" in r.json()["details"][0]["problem"]


def test_for_me_empty_or_blank_gives_422(client):
    assert client.post("/recommend/for-me", json={"ratings": []}).status_code == 422
    assert client.post("/recommend/for-me", json={"ratings": [{"title": "  ", "rating": 4}]}).status_code == 422
    assert client.post("/recommend/for-me", json={**ANIMATION_FAN, "n": 31}).status_code == 422


def test_for_me_unknown_title_gives_404(client):
    r = client.post("/recommend/for-me", json={"ratings": [{"title": "Toy Stroy", "rating": 5}]})
    assert r.status_code == 404 and r.json()["suggestions"] == ["Toy Story (1995)"]


def test_for_me_same_movie_twice_gives_400(client):
    body = {"ratings": [{"title": "Toy Story", "rating": 5}, {"movie_id": 1, "rating": 3}]}
    r = client.post("/recommend/for-me", json=body)
    assert r.status_code == 400 and "only once" in r.json()["message"]


def test_for_me_only_dislikes_gives_a_note(client):
    body = client.post("/recommend/for-me", json={"ratings": [{"title": "Saw", "rating": 1}], "n": 5}).json()
    assert "did not rate any movie above 3" in body["note"] and len(body["recommendations"]) == 5


def test_for_me_content_only_dislikes_falls_back_to_top_rated(client):
    body = {"ratings": [{"title": "Saw", "rating": 1}], "n": 5, "method": "content"}
    recs = client.post("/recommend/for-me", json=body).json()["recommendations"]
    assert len(recs) == 5 and all(m["weighted_rating"] for m in recs)
    assert not any("Horror" in m["genres"] and "Thriller" in m["genres"] for m in recs)


# ---------------------------------------------------------------- custom actions 4 and 5: analysis
def test_summary_matches_dataset(client):
    s = client.get("/analysis/summary").json()
    assert (s["movies"], s["users"], s["ratings"]) == (9742, 610, 100836)
    assert sum(s["rating_distribution"].values()) == s["ratings"]
    assert 0.5 <= s["rating_mean"] <= 5


def test_genre_statistics(client):
    genres = client.get("/analysis/genres", params={"sort_by": "average_rating"}).json()["genres"]
    assert len(genres) == 19
    avgs = [g["average_rating"] for g in genres]
    assert avgs == sorted(avgs, reverse=True)


def test_genre_statistics_bad_sort_gives_422(client):
    assert client.get("/analysis/genres", params={"sort_by": "budget"}).status_code == 422
