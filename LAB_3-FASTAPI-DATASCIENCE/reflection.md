# Lab 3 – Learning Reflection

**Student:** Aditya Ram · **Registration number:** 24215202 · **Application:** Movie Recommendation API

> ✏️ These answers describe what really happened while building and testing this project.
> Read them, rewrite them in your own words, and add anything you noticed during your own runs.

## 1. Why did you select this particular application?

I chose a movie recommendation system because everyone understands the problem (*"what should I watch next?"*),
so it is easy to demonstrate, yet it contains real data science: cleaning messy data, descriptive statistics,
ranking with a statistical formula, and machine learning. Recommenders are also exactly the kind of service that
is offered **through an API**: Netflix, YouTube and online shops call a recommendation service from their apps.
The MovieLens dataset is free, well known and large enough to be realistic (100,836 ratings) while still loading
in about 2 seconds on a laptop.

## 2. How does your API address a data science problem?

The problem is **information overload**: 9,742 movies, and each user has rated only a few of them
(the user × movie matrix is 98.3 % empty). The API turns the raw CSV files into answers:

* **Cleaning:** titles like `"Matrix, The (1999)"` are split into a readable title and a year, so users can type
  "the matrix" or just "Matrix".
* **Descriptive statistics / EDA:** `/analysis/summary` and `/analysis/genres` show the rating distribution
  (mean 3.50, most common rating 4.0), the sparsity and the best and worst genres (Film-Noir 3.92, Horror 3.26).
* **Ranking with statistics:** a plain average ranks *Lamerica* first with 5.0 from just 2 ratings; the weighted
  rating fixes this and puts *The Shawshank Redemption* (4.43 from 317 ratings) on top.
* **Machine learning:** TF-IDF + cosine similarity and item-based collaborative filtering find similar movies and
  personal recommendations, and an offline evaluation measures how good they are (hit rate @ 10).

Any app can get these results with one HTTP request, without knowing pandas or scikit-learn.

## 3. What custom actions did you implement?

| # | Endpoint | Custom action |
|---|----------|---------------|
| 1 | `GET /recommend/top-rated` | IMDb-style weighted rating `WR = v/(v+m)·R + m/(v+m)·C`, filter by genre and years. Works for new users (cold start). |
| 2 | `GET /recommend/similar` | **ML:** movies similar to one movie by `content` (TF-IDF of genres, user tags and decade + cosine similarity), `collaborative` (adjusted cosine on the rating matrix, shrunk when few users rated both) or `hybrid`. Each result explains *why*. |
| 3 | `POST /recommend/for-me` | **ML:** personal recommendations from the user's own ratings. Ratings above 3★ pull, below 3★ push away. Returns a taste profile, *because you liked …* and a predicted rating. |
| 4 | `GET /analysis/summary` | Dataset statistics: size, sparsity, mean/median/std, rating distribution, ratings per user and per movie. |
| 5 | `GET /analysis/genres` | Per genre: number of movies, share of the catalogue, number of ratings, average rating. |

Plus `GET /movies` (search and filter) and `GET /movies/{movie_id}` (details with rating distribution, top tags
and IMDb link).

## 4. What is the significance of the OpenAPI specification?

The OpenAPI specification is the **contract** of the API: a machine-readable description of every endpoint,
parameter (with limits such as `1 ≤ n ≤ 30`), request body, response schema and error response.
FastAPI generated it automatically from my type hints and Pydantic models, so the documentation can never be out
of date with the code (a test also checks that `openapi.json` matches the code).

* It gives **interactive documentation** for free: in Swagger UI (`/docs`) I tested every endpoint with
  *Try it out*, including the 5 request examples I added (one valid example per use case, one invalid, one typo).
  ReDoc (`/redoc`) shows the same contract as readable reference documentation.
* Other developers can **use the API without reading my code**, and tools can generate client code, Postman
  collections or tests from `openapi.json`.
* It is the same idea as **custom actions in Agentic AI**: a GPT or an AI agent reads an OpenAPI schema to know
  which actions it can call and with which parameters. My API could be added as an action to a custom GPT.

## 5. What challenges did you encounter, and how did you resolve them?

| Challenge | How I resolved it |
|-----------|-------------------|
| Titles are stored as `"Matrix, The (1999)"`, so a search for "The Matrix" failed. | Parsed the year, moved the article to the front, and built a lookup table of normalised titles (with and without year, with and without "The"). Typos return **404 with suggestions** (`difflib`): "Toy Stroy" → "Toy Story (1995)". |
| Several movies share a title (*Titanic* 1997 and 1953). | The most-rated one is chosen, the year can be added ("Titanic 1953"), and the response shows `matched_to` so the user sees which movie was used. |
| The plain average put movies with 1–2 ratings at the top. | Used the weighted rating, with `min_ratings` as the *m* in the formula. |
| `/analysis/genres` crashed: *"'movieId' is both an index level and a column label"*. | Found it while testing; reset the index before the pandas `merge`. |
| pandas 3 returns **read-only** NumPy arrays, so changing the candidate mask failed. | Copied the array (`to_numpy(copy=True)`). |
| A test failed: a user who only rated *Saw* 1★ got recommendations with no explanation. | Added a note for users with no liked movies, and a cold-start fallback to top-rated movies that are not similar to the disliked ones. |
| Input mistakes (rating 6, rating 3.3, missing title) gave long default error messages. | Pydantic validators (half-star steps, title *or* id) and one consistent error format with field-by-field details (422), plus 400 and 404 handlers. |
| My first evaluation said collaborative filtering hit **21.2 %**, which was too good to be true. | The models had been built **with the hidden ratings included** (data leakage). After removing them before training, the honest result is **9.5 %**. |
| Content-based filtering alone (2.5 %) was worse than a simple top-rated chart (5.1 %). | Only 1,572 of 9,742 movies have user tags. I tested hybrid weights (0.1, 0.2, 0.3, 0.5) and chose 20 % content + 80 % collaborative (9.9 %), which keeps the accuracy and the explanations. |
| The rating matrix is 610 × 9,742 and 98.3 % empty. | Used SciPy **sparse matrices**; a recommendation takes about 10 ms. |
| On my laptop (Python 3.14.6) the evaluation gave slightly different numbers (hybrid 10.2 % instead of 9.9 %). | Many ratings share the same timestamp, and the order of tied rows after sorting is not guaranteed, so a few users get a different hidden movie. The ranking of the methods stayed the same. I documented both runs. |

## 6. What improvements would you make in the future?

* **Better models:** matrix factorisation (SVD or ALS) or a neural recommender, and richer movie content
  (plot summaries and cast through the TMDB ids in `links.csv`) to make the content-based part stronger.
* **Reproducible evaluation:** sort by timestamp *and* movieId so every computer gives exactly the same numbers.
* **Better evaluation:** more metrics (precision, recall, NDCG, coverage, diversity), confidence intervals
  (9.9 % vs 9.5 % is not a significant difference), and tuning on a separate validation set instead of the test users.
* **Store users:** a database (SQLite/PostgreSQL) with `POST /users/{id}/ratings`, so recommendations improve over
  time, with authentication and rate limiting.
* **Scale:** the larger MovieLens 25M dataset, caching of similarity results, and background model rebuilding.
* **Deployment:** a Docker image and a small front-end page; host the Swagger UI files locally so `/docs` also
  works without internet.
* **Fairness:** popular movies dominate collaborative filtering (e.g. *Titanic* gets other 1990s blockbusters);
  re-ranking for diversity would help users discover lesser-known movies.
