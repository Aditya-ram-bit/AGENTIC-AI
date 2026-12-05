# Lab 3: Movie Recommendation API (FastAPI + OpenAPI)

| | |
|---|---|
| **Student name** | **Aditya Ram** |
| **Registration number** | **24215202** |
| **Class / course** | 6BDA · BDA403-6N Agentic AI · B.Sc. Data Science, CHRIST (Deemed to be University), Delhi NCR |
| **Lab** | Lab 3: Creating a FastAPI Service with Custom Actions and an OpenAPI Specification |
| **Application chosen** | Movie recommendation system |
| **Machine learning used?** | **Yes** (optional in this lab): content-based filtering with **TF-IDF + cosine similarity** (scikit-learn) and **item-based collaborative filtering** (SciPy), evaluated with leave-one-out hit rate. See [section 6](#6-machine-learning-used). |
| **Cost** | Free: no API key, no paid service, runs on a laptop |

---

## 1. Problem statement

Streaming catalogues have thousands of movies, and people spend more time choosing than watching.
A website or app needs a service it can **ask**: *"What should this person watch next?"*,
*"What is similar to the movie they just finished?"*, *"Which movies are genuinely the best rated?"*.

This project builds that service as a **REST API with FastAPI**. It loads the public **MovieLens** dataset,
cleans it with **pandas**, and offers data science **custom actions** (recommendations and statistics) as endpoints.
FastAPI documents everything automatically in an **OpenAPI specification**, so any app can use the API.

## 2. Objectives

1. Develop a RESTful API for a data science application (FastAPI + Uvicorn).
2. Implement data science **custom actions**: weighted-rating ranking, similar movies, personal recommendations and dataset statistics.
3. Validate inputs and return clear, consistent errors (400, 404, 422).
4. Explore the automatically generated **OpenAPI specification** in `/docs`, `/redoc` and `/openapi.json`.
5. Test the API with valid and invalid inputs (36 automated tests and Swagger UI).
6. Measure how good the recommendations are (offline evaluation), not just whether the code runs.
7. Manage the code and documentation on GitHub with meaningful commits.

## 3. Dataset

**MovieLens small** (`ml-latest-small`) by GroupLens Research, University of Minnesota: a standard public
dataset for recommender systems. The files are in [`data/`](data/) with the original licence
([`data/MOVIELENS_LICENSE_README.txt`](data/MOVIELENS_LICENSE_README.txt)).

| File | Rows | Columns | Used for |
|------|------|---------|----------|
| `movies.csv` | 9,742 | movieId, title, genres | catalogue, genres, year (parsed from the title) |
| `ratings.csv` | 100,836 | userId, movieId, rating (0.5–5 in 0.5 steps), timestamp | statistics, weighted rating, collaborative filtering |
| `tags.csv` | 3,683 | userId, movieId, tag, timestamp | content-based filtering (e.g. *pixar*, *dark*, *time travel*) |
| `links.csv` | 9,742 | movieId, imdbId, tmdbId | IMDb link in the movie details |

**Facts found with the API** (`GET /analysis/summary`, `GET /analysis/genres`):
* 610 users; movies released from 1902 to 2018; every user rated at least 20 movies (median 70.5, maximum 2,698).
* The user × movie matrix is **98.3 % empty** (sparse): most users have seen only a few movies.
* Ratings: mean **3.50**, median 3.5, standard deviation 1.04; the most common rating is **4.0** (26,818 times).
* Half of the movies have **3 or fewer ratings**; the most rated movie is *Forrest Gump (1994)* with 329.
* Highest-rated genres: Film-Noir 3.92, War 3.81, Documentary 3.80. Lowest: Children 3.41, Comedy 3.39, Horror 3.26.

**Cleaning done in [`recommender.py`](recommender.py):** the year is split out of the title (`"Toy Story (1995)"` → 1995),
titles such as `"Matrix, The"` are rewritten to `"The Matrix"`, genres become lists, and per-movie rating counts and
averages are calculated. Users can type titles without the year, in any case and without "The".

> Citation: F. Maxwell Harper and Joseph A. Konstan. 2015. *The MovieLens Datasets: History and Context.*
> ACM Transactions on Interactive Intelligent Systems 5, 4: 19:1–19:19. https://doi.org/10.1145/2827872
> Used for non-commercial education under the GroupLens licence (no endorsement implied).

## 4. How it works

```mermaid
flowchart LR
    U["Browser / app<br/>Swagger UI"] -- "HTTP request (JSON)" --> M["main.py<br/>FastAPI routes<br/>Pydantic validation<br/>error handlers"]
    M --> R["recommender.py<br/>pandas analysis<br/>TF-IDF + cosine (scikit-learn)<br/>collaborative filtering (SciPy)"]
    R --> D[("data/<br/>MovieLens CSV files")]
    M -- "JSON response / error" --> U
    M -. "generates" .-> O["OpenAPI spec<br/>/docs · /redoc · /openapi.json"]
```

* **`main.py`** is the API layer: routes, request/response schemas, validation, error handling and OpenAPI documentation.
* **`recommender.py`** is the data science layer, with no web code. It loads the CSV files once at startup
  (about 2 seconds) and builds the ML models in memory.

## 5. API endpoints and custom actions

| Method | Endpoint | Type | What it does |
|--------|----------|------|--------------|
| GET | `/` | home | Welcome message, list of endpoints, links to the docs |
| GET | `/movies` | GET request | Search and filter by title, genre (drop-down), year range, minimum ratings; sort by popularity, rating, year or title |
| GET | `/movies/{movie_id}` | GET request | One movie: average, median, standard deviation, rating distribution, top user tags, IMDb link |
| GET | `/recommend/top-rated` | **custom action 1** | Best movies by the IMDb-style **weighted rating** (works for new users: cold start) |
| GET | `/recommend/similar` | **custom action 2 (ML)** | Movies similar to one movie: `content`, `collaborative` or `hybrid` (default), with a reason for each |
| POST | `/recommend/for-me` | **custom action 3 (ML), POST request** | Personal recommendations from the movies a user rated, with taste profile, *because you liked …* and predicted rating |
| GET | `/analysis/summary` | **custom action 4** | Descriptive statistics: size, sparsity, mean/median/std, rating distribution, ratings per user and per movie |
| GET | `/analysis/genres` | **custom action 5** | Per genre: movies, share of the catalogue, ratings, average rating |
| GET | `/docs`, `/redoc`, `/openapi.json` | automatic | Swagger UI, ReDoc and the OpenAPI 3.1 specification |

### Why a *weighted* rating? (custom action 1)
Sorting by the plain average puts *Lamerica (1994)* first: **5.0 from only 2 ratings**. The weighted rating

$$WR = \frac{v}{v+m}\,R + \frac{m}{v+m}\,C$$

(R = movie average, v = its number of ratings, C = 3.50 = average of all ratings, m = `min_ratings`, default 20)
pulls movies with few ratings towards the overall average. The top movie becomes
*The Shawshank Redemption (1994)*: 4.43 from 317 ratings → WR 4.37.

## 6. Machine learning used

Machine learning was optional in this lab; this project uses it in two custom actions.

| Technique | Where | How it works |
|-----------|-------|--------------|
| **Content-based filtering**: TF-IDF + cosine similarity (scikit-learn `TfidfVectorizer`) | `similar`, `for-me` (`method=content` or `hybrid`) | Each movie becomes a text of its genres, user tags and decade, e.g. `genre_animation genre_comedy pixar decade_1990s`. TF-IDF gives rare, informative words (*pixar*) more weight than common ones (*genre_drama*). Similar movies = vectors pointing the same way (cosine). For a user, the **taste vector** is the sum of (rating − 3) × the vectors of the movies they rated, so dislikes push recommendations away. |
| **Item-based collaborative filtering**: adjusted cosine on the user × movie rating matrix (SciPy sparse matrices) | `similar`, `for-me` (`method=collaborative` or `hybrid`) | Two movies are similar when the **same users rated them alike**, after subtracting each user's own average. The similarity is shrunk when few users rated both movies (`common / (common + 10)`). The **predicted rating** = 3 + Σ similarity × (rating − 3) / Σ \|similarity\|. |
| **Hybrid** (default) | both | 20 % content + 80 % collaborative (each scaled to 0–1). The 20 % was chosen in the experiment below. |

This is **unsupervised, similarity-based ("memory-based") learning**: there is no labelled training step. The
"model" is the TF-IDF matrix (9,742 movies × 1,496 terms) and the rating matrix (610 users × 9,742 movies),
built in about 2 seconds when the server starts.

### Evaluation: are the recommendations any good? ([`evaluate.py`](evaluate.py))
For each of 609 users, the last movie they rated 4★ or more was **hidden**, the recommender saw up to 50 earlier
ratings, and a *hit* means the hidden movie was in its top 10 (out of 2,267 movies with at least 10 ratings).
The hidden ratings were **removed before building the models** (no data leakage). Full results:
[`results/evaluation.md`](results/evaluation.md).

| Recommender | Hit rate @ 10 |
|---|---|
| Random movies (baseline; expected ≈ 0.4 %) | 0.2 % |
| Top-rated chart, same for everyone (baseline) | 5.1 % |
| Content-based (TF-IDF) | 2.5 % |
| Collaborative filtering | 9.5 % |
| **Hybrid (20 % content + 80 % collaborative)** | **9.9 %** |

What I learned from it:
* Collaborative filtering is about **2× better than the top-rated chart and about 20× better than random**.
* Content-based filtering alone is **worse than the simple chart**: only 1,572 of 9,742 movies have user tags,
  so most movies are described by their genres alone. It is still useful for *explaining* recommendations
  ("shares genres Animation, Comedy; tags pixar") and for new movies that nobody has rated yet.
* **Data leakage matters**: my first version built the models with the hidden ratings included and reported
  21.2 % for collaborative filtering. Removing them gave the honest 9.5 %.
* Hybrid weight experiment: content weight 0.1 → 9.2 %, **0.2 → 9.9 %**, 0.3 → 9.4 %, 0.5 → 6.7 %.
  The weight was tuned on the same users, and 9.9 % vs 9.5 % is a difference of about 2 users,
  so hybrid and collaborative perform about equally well.

**Run on my own laptop** (Windows, Python 3.14.6; [screenshot 17](screenshots/17_laptop_evaluation_and_openapi_export.png)):

| Recommender | Development run | My laptop |
|---|---|---|
| Random movies (baseline) | 0.2 % | 0.2 % |
| Top-rated chart (baseline) | 5.1 % | 5.3 % |
| Content-based (TF-IDF) | 2.5 % | 2.6 % |
| Collaborative filtering | 9.5 % | 9.7 % |
| **Hybrid (20 % content + 80 % collaborative)** | **9.9 %** | **10.2 %** |
| Hybrid weight experiment (0.1 / 0.2 / 0.3 / 0.5) | 9.2 / 9.9 / 9.4 / 6.7 % | 9.7 / 10.2 / 9.5 / 6.9 % |

The ranking and the conclusions are the same. The small differences come from **ties**: many ratings in
MovieLens have exactly the same timestamp, and `sort_values("timestamp")` does not guarantee the order of tied
rows, so a different library version can pick a different "last liked movie" for some users. Sorting by
timestamp *and* movieId (a stable sort) would make the result identical on every computer.

## 7. Input validation and error handling

All errors have the same JSON shape (`ErrorResponse`): `error`, `message`, `suggestions`, `details`.

| Code | When | Example |
|------|------|---------|
| **422** | wrong type or out of range (FastAPI/Pydantic) | rating 6, rating 3.3 (not a 0.5 step), `limit=0`, genre "Bollywood", text where a number is expected, no title and no id in a rated movie, more than 50 movies |
| **400** | values are valid but do not make sense together | `year_from` after `year_to`; `/recommend/similar` without title or id; the same movie rated twice |
| **404** | movie not found, **with suggestions** | `"Toy Stroy"` → `"suggestions": ["Toy Story (1995)"]` |
| **500** | unexpected server error | logged on the server; the user gets a short message, no stack trace |

Validation is done with `Query(ge=, le=, max_length=)`, `Path(gt=0)`, **Enums** (drop-down lists in Swagger UI for
genre, method and sort), and Pydantic models with custom `field_validator` (half-star steps, blank titles) and
`model_validator` (title *or* movie_id).

## 8. Installation and execution

**Requirements:** Python 3.10 or newer, internet only for the first `pip install`.

### Easiest (Windows): double-click [`run_lab3.bat`](run_lab3.bat)
It creates a virtual environment, installs [`requirements.txt`](requirements.txt) and shows a menu:

```
  1. Start the API and open Swagger UI  (stop it with Ctrl+C)
  2. Run the tests                      (valid and invalid inputs)
  3. Sample requests and outputs        (saved to results\sample_outputs.md)
  4. Evaluate the recommenders          (about 2 minutes)
  5. Export openapi.json
  6. Exit
```
(macOS/Linux: `bash run_lab3.sh`.) After Ctrl+C, answer **N** to *"Terminate batch job?"* to return to the menu.

### Manual
```bash
cd LAB_3-FASTAPI-DATASCIENCE
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload         # or: python main.py
```
Then open **http://127.0.0.1:8000/docs** (Swagger UI), **/redoc** (ReDoc) or **/openapi.json** (specification).
If port 8000 is busy: `uvicorn main:app --port 8001`.
The API itself works offline, but the `/docs` and `/redoc` pages load their JavaScript from the internet
(cdn.jsdelivr.net), so keep the laptop online for the Swagger UI demonstration.

| Command | What it does |
|---------|--------------|
| `python -m pytest -v` | 36 tests with valid and invalid inputs ([results/test_results.txt](results/test_results.txt)) |
| `python sample_requests.py` | sends 11 sample requests and saves them to [results/sample_outputs.md](results/sample_outputs.md) |
| `python evaluate.py` | offline evaluation of the recommenders ([results/evaluation.md](results/evaluation.md)) |
| `python export_openapi.py` | saves the generated specification to [openapi.json](openapi.json) |

## 9. Sample inputs and outputs

All real responses, from [`results/sample_outputs.md`](results/sample_outputs.md) (11 requests, shortened here).

**Similar movies (ML):** `GET /recommend/similar?title=Toy Story&n=5`

| # | Recommendation | Reason given by the API |
|---|----------------|-------------------------|
| 1 | Toy Story 2 (1999) | shares genres Adventure, Animation, Children, Comedy, Fantasy; tags pixar; 81 users rated both, with similar opinions |
| 2 | Aladdin (1992) | shares genres Adventure, Animation, Children, Comedy; 107 users rated both, with similar opinions |
| 3 | Toy Story 3 (2010) | shares genres Adventure, Animation, Children, Comedy, Fantasy; 44 users rated both, with similar opinions |

**Personal recommendations (ML, POST):** `POST /recommend/for-me`
```json
{"ratings": [{"title": "Toy Story", "rating": 5}, {"title": "Finding Nemo", "rating": 4.5},
             {"title": "Shrek", "rating": 4}, {"title": "Saw", "rating": 1}],
 "n": 5, "method": "hybrid"}
```
Response (shortened): favourite genres Adventure, Animation and Children (4.5 each), then

| # | Recommendation | because_you_liked | predicted_rating |
|---|----------------|-------------------|------------------|
| 1 | Aladdin (1992) | Finding Nemo (2003) | 4.65 |
| 2 | Monsters, Inc. (2001) | Toy Story (1995) | 4.44 |
| 3 | The Incredibles (2004) | Finding Nemo (2003) | 4.52 |
| 4 | Toy Story 2 (1999) | Toy Story (1995) | 4.55 |
| 5 | Toy Story 3 (2010) | Toy Story (1995) | 4.62 |

No horror: Saw was rated 1★, so it pushes similar movies away.

**Invalid input:** rating 6, rating 3.3 and a movie without title or id → `422`
```json
{"error": "validation_error", "message": "Some inputs are invalid. See 'details'.", "suggestions": [],
 "details": [{"field": "ratings.0.rating", "problem": "Input should be less than or equal to 5"},
             {"field": "ratings.1.rating", "problem": "rating must be in steps of 0.5, e.g. 3.5 or 4.0"},
             {"field": "ratings.2", "problem": "give 'title' or 'movie_id' for every rated movie"}]}
```

**Typo:** `{"ratings": [{"title": "Toy Stroy", "rating": 5}]}` → `404`
```json
{"error": "movie_not_found", "message": "No movie found for 'Toy Stroy'. Did you mean one of the suggestions?",
 "suggestions": ["Toy Story (1995)"], "details": []}
```

## 10. OpenAPI specification

FastAPI builds the specification automatically from the code: paths, parameters with their limits, the request
body, every response schema, error responses and examples. [`openapi.json`](openapi.json) (OpenAPI **3.1.0**,
8 paths, 25 schemas) is exported with `python export_openapi.py`; a test checks that it matches the code.

* **`/docs` (Swagger UI):** interactive. *Try it out* → *Execute*. The POST endpoint has 5 ready examples in a
  drop-down list, including an invalid one (422) and a typo (404).
* **`/redoc` (ReDoc):** clean, readable reference documentation.
* **`/openapi.json`:** the machine-readable contract that other apps and tools (code generators, Postman, AI agents
  with *custom actions*) can import.

## 11. Testing

* **36 automated tests** in [`tests/test_api.py`](tests/test_api.py) (FastAPI `TestClient`): every endpoint with valid
  inputs, and invalid inputs for each error code. **36/36 passed** ([results/test_results.txt](results/test_results.txt)).
* **Also on my laptop:** 36/36 passed on Windows with Python 3.14.6 ([screenshot 16](screenshots/16_laptop_tests_36_passed.png)).
  The one warning comes from inside the FastAPI library (its `opentelemetry` import), not from this project.
* **Manual testing in Swagger UI:** screenshots 01–11 below.
* Testing found real bugs, which I fixed (see [reflection.md](reflection.md)): a pandas merge error in the genre
  statistics, read-only arrays in pandas 3, and a missing warning for users who rated only movies they disliked.

## 12. Screenshots

| # | Screenshot | Shows |
|---|------------|-------|
| 01 | [home endpoint](screenshots/01_home_endpoint.png) | `GET /` in Swagger UI, 200 |
| 02 | [Swagger UI overview](screenshots/02_swagger_ui_overview.png) | all endpoints grouped by tag, OAS 3.1 |
| 03 | [search](screenshots/03_get_search_movies.png) | `GET /movies?title=matrix` |
| 04 | [movie details](screenshots/04_get_movie_details.png) | `GET /movies/2571` (The Matrix) |
| 05 | [top-rated](screenshots/05_top_rated_horror.png) | custom action 1: top Horror movies by weighted rating |
| 06 | [similar (ML)](screenshots/06_similar_toy_story_ml.png) | custom action 2: movies similar to Toy Story |
| 07 | [for-me (ML, POST)](screenshots/07_post_for_me_200.png) | custom action 3: personal recommendations, 200 |
| 08 | [invalid input](screenshots/08_post_invalid_input_422.png) | 422 with field-by-field details |
| 09 | [typo](screenshots/09_post_unknown_title_404.png) | 404 with a suggestion |
| 10 | [missing input](screenshots/10_similar_missing_input_400.png) | 400: no title or movie_id |
| 11 | [genre statistics](screenshots/11_analysis_genres.png) | custom action 5 |
| 12 | [ReDoc](screenshots/12_redoc.png) | `/redoc` |
| 13 | [openapi.json](screenshots/13_openapi_json.png) | exported specification |
| 14 | [tests](screenshots/14_pytest_36_passed.png) | 36 passed |
| 15 | [evaluation](screenshots/15_evaluation_hit_rate.png) | hit rate @ 10 of every recommender |
| 16 | [tests on my laptop](screenshots/16_laptop_tests_36_passed.png) | `run_lab3.bat` option 2: 36 passed (Windows, Python 3.14.6) |
| 17 | [evaluation on my laptop](screenshots/17_laptop_evaluation_and_openapi_export.png) | option 4: hit rate @ 10 (hybrid 10.2 %), option 5: openapi.json exported |

Screenshots 01–15 were taken from a development run of this code (server on port 8765);
16–17 are from my own laptop.

## 13. Repository structure

```
LAB_3-FASTAPI-DATASCIENCE/
├── main.py               # FastAPI application: endpoints, validation, error handling, OpenAPI docs
├── recommender.py        # data science layer: pandas cleaning/analysis, TF-IDF, collaborative filtering
├── requirements.txt      # Python libraries
├── README.md             # this documentation
├── openapi.json          # generated OpenAPI 3.1 specification
├── .gitignore            # files excluded from version control (.venv, caches, .env)
├── reflection.md         # individual learning reflection
├── data/                 # MovieLens small: movies, ratings, tags, links + licence
├── screenshots/          # API execution and testing screenshots
├── tests/                # 36 pytest tests (valid and invalid inputs)
├── results/              # test results, sample outputs, evaluation
├── evaluate.py           # offline evaluation (hit rate @ 10)
├── sample_requests.py    # saves sample inputs and outputs
├── export_openapi.py     # writes openapi.json
├── run_lab3.bat          # Windows menu launcher (run_lab3.sh for macOS/Linux)
└── pytest.ini
```

## 14. Development history (commits)

The work was committed step by step (all in the `AGENTIC-AI` repository, folder `LAB_3-FASTAPI-DATASCIENCE`):

1. Start FastAPI service: home endpoint, requirements, .gitignore
2. Add the MovieLens small dataset with its licence
3. Load and clean the data with pandas; search, details and analysis endpoints
4. Recommendation custom actions: weighted top-rated, similar movies (TF-IDF + collaborative), personal recommendations (POST)
5. Input validation, consistent errors, response schemas, OpenAPI export and 36 tests
6. Offline evaluation without data leakage; hybrid weight chosen from the experiment
7. Swagger UI/ReDoc screenshots, sample inputs and outputs, test results
8. Complete README, learning reflection and launchers (plus later documentation fixes)

## 15. Results and learning outcomes

**Results**
* A working REST API with 8 endpoints (5 data science custom actions, 2 of them with machine learning), GET and POST.
* Clear validation: 422/400/404 with field-level details and title suggestions; 36/36 tests passed.
* OpenAPI 3.1 specification with 25 schemas, explored in Swagger UI and ReDoc and exported to `openapi.json`.
* Measured quality: the hybrid recommender finds the next liked movie in the top 10 for **9.9 %** of users,
  vs 5.1 % for a top-rated chart and about 0.4 % for random picks.

**Learning outcomes**
* How a REST API is designed: resources, GET vs POST, path vs query parameters, request bodies, status codes.
* How FastAPI turns type hints and Pydantic models into validation **and** documentation at the same time.
* Why the OpenAPI specification is a contract that other programs (and AI agents) can use.
* Recommender systems: content-based vs collaborative filtering, cold start, and the weighted rating.
* Honest evaluation: baselines, hit rate, and how data leakage can inflate a result (21.2 % → 9.5 %).

## 16. Rubric mapping

| Criterion | Weight | Where |
|-----------|--------|-------|
| Problem identification and creativity | 10 % | §1, §2; personal recommendations with *because you liked* and predicted ratings |
| FastAPI design and implementation | 20 % | [`main.py`](main.py): 8 endpoints, tags, Enums, response models, lifespan startup |
| Data science custom actions | 20 % | §5, §6: weighted rating, TF-IDF, collaborative filtering, hybrid, EDA, evaluation |
| OpenAPI specification and documentation | 15 % | §10, [`openapi.json`](openapi.json), `/docs`, `/redoc`, this README |
| Testing and error handling | 10 % | §7, §11: 36 tests, 400/404/422/500 handlers |
| GitHub repository and version control | 15 % | required structure (§13), 8+ commits showing progress (§14) |
| Demonstration and learning reflection | 10 % | [`reflection.md`](reflection.md), `run_lab3.bat` for the live demo |

---
*AI-assisted learning was used, as the lab permits. I can explain every part of this implementation.*
