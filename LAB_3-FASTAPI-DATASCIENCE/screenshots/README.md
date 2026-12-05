# Lab 3 – Screenshots

API execution and testing screenshots (taken from a development run of this code; server on port 8765).

| File | Shows |
|------|-------|
| `01_home_endpoint.png` | `GET /` in Swagger UI (200) |
| `02_swagger_ui_overview.png` | Swagger UI: all endpoints grouped by tag, OpenAPI 3.1 |
| `03_get_search_movies.png` | `GET /movies?title=matrix&limit=3` |
| `04_get_movie_details.png` | `GET /movies/2571` (The Matrix): statistics, tags, IMDb link |
| `05_top_rated_horror.png` | custom action 1: top Horror movies by weighted rating |
| `06_similar_toy_story_ml.png` | custom action 2 (ML): movies similar to Toy Story, with reasons |
| `07_post_for_me_200.png` | custom action 3 (ML, POST): personal recommendations |
| `08_post_invalid_input_422.png` | invalid input: rating 6, rating 3.3, no title → 422 with details |
| `09_post_unknown_title_404.png` | typo "Toy Stroy" → 404 with suggestion |
| `10_similar_missing_input_400.png` | no title or movie_id → 400 |
| `11_analysis_genres.png` | custom action 5: genre statistics |
| `12_redoc.png` | ReDoc documentation (`/redoc`) |
| `13_openapi_json.png` | exported OpenAPI specification |
| `14_pytest_36_passed.png` | 36 automated tests passed |
| `15_evaluation_hit_rate.png` | evaluation of the recommenders (hit rate @ 10) |
| `16_laptop_tests_36_passed.png` | **my laptop** (Windows, Python 3.14.6): `run_lab3.bat` option 2, 36 tests passed |
| `17_laptop_evaluation_and_openapi_export.png` | **my laptop**: option 4 evaluation (hybrid 10.2 %) and option 5 openapi.json export |

01–15: development run. 16–17: my own laptop.
✏️ More Swagger UI screenshots from the laptop (http://127.0.0.1:8000/docs) can be added as `18_...png`.
