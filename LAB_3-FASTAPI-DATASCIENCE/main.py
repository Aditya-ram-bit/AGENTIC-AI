"""Lab 3 - Movie Recommendation API (FastAPI + OpenAPI).

Run:   uvicorn main:app --reload        (or: python main.py)
Open:  http://127.0.0.1:8000/docs  (Swagger UI)   /redoc   /openapi.json

main.py        = the API layer: endpoints, input validation, error handling, OpenAPI documentation.
recommender.py = the data science layer: pandas analysis and the ML recommenders.
"""
import logging
from contextlib import asynccontextmanager
from enum import Enum

from fastapi import Body, FastAPI, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator, model_validator

from recommender import GENRES, InvalidRequestError, MovieNotFoundError, MovieRecommender

log = logging.getLogger("movie_api")
rec: MovieRecommender | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the dataset and build the ML models once, when the server starts (about 2 seconds)."""
    global rec
    rec = MovieRecommender()
    log.info("Loaded %d movies and %d ratings", len(rec.movies), len(rec.ratings))
    yield


DESCRIPTION = """
A REST API that **recommends movies** and **analyses the MovieLens dataset**
(9,742 movies, 100,836 ratings by 610 users).

### Custom actions (data science)
| Endpoint | What it does | Technique |
|---|---|---|
| `GET /recommend/top-rated` | best movies for a new user | IMDb-style weighted rating (statistics) |
| `GET /recommend/similar` | movies like one movie | **ML**: TF-IDF + cosine similarity (content-based), item-based collaborative filtering, or both (hybrid) |
| `POST /recommend/for-me` | personal recommendations from your own ratings | **ML**: user taste vector + collaborative filtering, with predicted ratings |
| `GET /analysis/summary`, `GET /analysis/genres` | descriptive statistics and EDA | pandas |

### Status codes
`200` OK · `400` values are valid but do not make sense together · `404` movie not found (with suggestions) ·
`422` wrong type or out of range (FastAPI/Pydantic validation) · `500` unexpected server error.

Data: F. Maxwell Harper and Joseph A. Konstan. 2015. *The MovieLens Datasets: History and Context.*
ACM TiiS 5, 4: 19. Used for non-commercial education under the GroupLens licence.
"""

TAGS = [
    {"name": "Home", "description": "Welcome message and links to the documentation."},
    {"name": "Movies", "description": "Search the catalogue and look at one movie (pandas filtering)."},
    {"name": "Recommendations",
     "description": "Custom actions that recommend movies. `similar` and `for-me` use machine learning."},
    {"name": "Analysis", "description": "Custom actions with descriptive statistics of the dataset (EDA)."},
]

app = FastAPI(
    title="Movie Recommendation API",
    version="1.0.0",
    summary="Lab 3: FastAPI service with data science custom actions on the MovieLens dataset.",
    description=DESCRIPTION,
    openapi_tags=TAGS,
    license_info={"name": "MovieLens data: GroupLens non-commercial licence",
                  "url": "https://grouplens.org/datasets/movielens/"},
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# Choices shown as drop-down lists in Swagger UI
# ---------------------------------------------------------------------------
Genre = Enum("Genre", {g.replace("-", "_"): g for g in GENRES}, type=str)


class Method(str, Enum):
    content = "content"
    collaborative = "collaborative"
    hybrid = "hybrid"


class SortMovies(str, Enum):
    popularity = "popularity"
    rating = "rating"
    year = "year"
    title = "title"


class SortGenres(str, Enum):
    movies = "movies"
    ratings = "ratings"
    average_rating = "average_rating"
    genre = "genre"


# ---------------------------------------------------------------------------
# Request and response schemas (they become "components/schemas" in the OpenAPI spec)
# ---------------------------------------------------------------------------
class RatedMovie(BaseModel):
    """One movie the user has rated. Give the title or the movie_id (movie_id wins if both are given)."""
    title: str | None = Field(None, max_length=150, description="Title, year optional", examples=["Toy Story"])
    movie_id: int | None = Field(None, gt=0, description="MovieLens id (see GET /movies)", examples=[1])
    rating: float = Field(..., ge=0.5, le=5.0, description="0.5 to 5 stars, in steps of 0.5", examples=[4.5])

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value):
        if value is not None and not value.strip():
            raise ValueError("title must not be blank")
        return value.strip() if value else value

    @field_validator("rating")
    @classmethod
    def half_star_steps(cls, value):
        if round(value * 2) != value * 2:
            raise ValueError("rating must be in steps of 0.5, e.g. 3.5 or 4.0")
        return value

    @model_validator(mode="after")
    def title_or_id(self):
        if self.title is None and self.movie_id is None:
            raise ValueError("give 'title' or 'movie_id' for every rated movie")
        return self


class RecommendRequest(BaseModel):
    ratings: list[RatedMovie] = Field(..., min_length=1, max_length=50,
                                      description="1 to 50 movies you have watched, with your rating")
    n: int = Field(10, ge=1, le=30, description="How many recommendations")
    method: Method = Field(Method.hybrid, description="content, collaborative or hybrid (both)")
    genre: Genre | None = Field(None, description="Only recommend movies of this genre")
    min_ratings: int = Field(10, ge=0, le=300, description="Skip movies with fewer ratings (obscure movies)")


class MovieCard(BaseModel):
    movie_id: int
    title: str
    year: int | None
    genres: list[str]
    average_rating: float | None
    num_ratings: int


class MovieDetail(MovieCard):
    median_rating: float | None
    rating_std: float | None
    rating_distribution: dict[str, int]
    top_tags: list[str]
    imdb_url: str | None


class SearchResponse(BaseModel):
    total_matches: int
    movies: list[MovieCard]


class TopRatedMovie(MovieCard):
    weighted_rating: float


class TopRatedResponse(BaseModel):
    formula: str
    C_mean_of_all_ratings: float
    m_min_ratings: int
    movies_considered: int
    movies: list[TopRatedMovie]


class SimilarMovie(MovieCard):
    score: float = Field(description="Similarity, higher = more similar")
    reason: str


class SimilarResponse(BaseModel):
    movie: MovieCard
    method: Method
    recommendations: list[SimilarMovie]
    note: str | None


class MatchedMovie(BaseModel):
    you_gave: str
    matched_to: str
    movie_id: int
    rating: float


class GenrePreference(BaseModel):
    genre: str
    average_rating: float
    movies: int


class TasteProfile(BaseModel):
    movies_rated: int
    average_rating_given: float
    liked_4_or_more: int
    disliked_2_or_less: int
    favourite_genres: list[GenrePreference]


class PersonalMovie(MovieCard):
    score: float | None = None
    because_you_liked: str | None = None
    predicted_rating: float | None = Field(None, description="Collaborative filtering estimate of your rating")
    weighted_rating: float | None = Field(None, description="Only in the top-rated fallback")


class PersonalResponse(BaseModel):
    method: Method
    matched_movies: list[MatchedMovie]
    profile: TasteProfile
    recommendations: list[PersonalMovie]
    note: str | None


class Distribution(BaseModel):
    min: float
    median: float
    max: float


class SummaryResponse(BaseModel):
    movies: int
    users: int
    ratings: int
    tags: int
    years_covered: list[int]
    sparsity_percent: float
    rating_mean: float
    rating_median: float
    rating_std: float
    rating_distribution: dict[str, int]
    ratings_per_user: Distribution
    ratings_per_movie: Distribution
    movies_without_ratings: int
    most_rated_movie: MovieCard


class GenreStat(BaseModel):
    genre: str
    movies: int
    share_of_movies_percent: float
    ratings: int
    average_rating: float | None


class GenreStatsResponse(BaseModel):
    genres: list[GenreStat]


class Welcome(BaseModel):
    message: str
    description: str
    dataset: str
    endpoints: dict[str, str]
    docs: str
    redoc: str
    openapi: str


class ErrorDetail(BaseModel):
    field: str
    problem: str


class ErrorResponse(BaseModel):
    error: str = Field(examples=["movie_not_found"])
    message: str = Field(examples=["No movie found for 'Toy Stroy'."])
    suggestions: list[str] = Field(default_factory=list, examples=[["Toy Story (1995)"]])
    details: list[ErrorDetail] = Field(default_factory=list)


ERR_400 = {400: {"model": ErrorResponse, "description": "Values are valid but do not make sense together"}}
ERR_404 = {404: {"model": ErrorResponse, "description": "Movie not found; the response suggests close titles"}}
ERR_422 = {422: {"model": ErrorResponse, "description": "Wrong type or value out of range"}}


# ---------------------------------------------------------------------------
# Error handling: every error has the same JSON shape (ErrorResponse)
# ---------------------------------------------------------------------------
def error_json(status: int, error: str, message: str, suggestions=None, details=None) -> JSONResponse:
    body = ErrorResponse(error=error, message=message, suggestions=suggestions or [], details=details or [])
    return JSONResponse(status_code=status, content=body.model_dump())


@app.exception_handler(MovieNotFoundError)
async def movie_not_found(request: Request, exc: MovieNotFoundError):
    hint = " Did you mean one of the suggestions?" if exc.suggestions else " Search with GET /movies?title=..."
    return error_json(404, "movie_not_found", str(exc) + hint, suggestions=exc.suggestions)


@app.exception_handler(InvalidRequestError)
async def invalid_request(request: Request, exc: InvalidRequestError):
    return error_json(400, "invalid_request", str(exc))


@app.exception_handler(RequestValidationError)
async def validation_failed(request: Request, exc: RequestValidationError):
    details = []
    for e in exc.errors():
        loc = [str(x) for x in e["loc"] if x != "body"]
        details.append({"field": ".".join(loc) or "body",
                        "problem": e["msg"].removeprefix("Value error, ")})
    return error_json(422, "validation_error", "Some inputs are invalid. See 'details'.", details=details)


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    log.exception("Unexpected error on %s", request.url.path)
    return error_json(500, "internal_error", "Something went wrong on the server. Please try again.")


# ---------------------------------------------------------------------------
# Home
# ---------------------------------------------------------------------------
@app.get("/", tags=["Home"], summary="Welcome message", response_model=Welcome)
def home():
    """Home endpoint: what the API does and where to find everything."""
    return {
        "message": "Welcome to the Movie Recommendation API",
        "description": "Search movies, get recommendations (machine learning) and dataset statistics.",
        "dataset": f"MovieLens small: {len(rec.movies):,} movies, {len(rec.ratings):,} ratings",
        "endpoints": {
            "GET /movies": "search and filter movies",
            "GET /movies/{movie_id}": "details of one movie",
            "GET /recommend/top-rated": "custom action: weighted-rating chart",
            "GET /recommend/similar": "custom action (ML): movies similar to one movie",
            "POST /recommend/for-me": "custom action (ML): personal recommendations from your ratings",
            "GET /analysis/summary": "custom action: dataset statistics",
            "GET /analysis/genres": "custom action: statistics per genre",
        },
        "docs": "/docs",
        "redoc": "/redoc",
        "openapi": "/openapi.json",
    }


# ---------------------------------------------------------------------------
# Movies
# ---------------------------------------------------------------------------
@app.get("/movies", tags=["Movies"], summary="Search and filter movies",
         response_model=SearchResponse, responses={**ERR_400, **ERR_422})
def search_movies(
    title: str | None = Query(None, max_length=100, description="Part of the title", examples=["toy story"]),
    genre: Genre | None = Query(None, description="Only movies of this genre"),
    year_from: int | None = Query(None, ge=1900, le=2030, examples=[2000]),
    year_to: int | None = Query(None, ge=1900, le=2030, examples=[2010]),
    min_ratings: int = Query(0, ge=0, description="Hide movies with fewer ratings than this"),
    sort_by: SortMovies = Query(SortMovies.popularity, description="popularity = number of ratings"),
    limit: int = Query(10, ge=1, le=50),
):
    """Search the catalogue by title, genre and year range. Use it to find a movie's `movie_id`."""
    return rec.search(title, genre.value if genre else None, year_from, year_to,
                      min_ratings, sort_by.value, limit)


@app.get("/movies/{movie_id}", tags=["Movies"], summary="Details of one movie",
         response_model=MovieDetail, responses={**ERR_404, **ERR_422})
def movie_details(movie_id: int = Path(..., gt=0, description="MovieLens id, e.g. 1 = Toy Story", examples=[1])):
    """Rating statistics, rating distribution, most common user tags and the IMDb link of one movie."""
    return rec.details(movie_id)


# ---------------------------------------------------------------------------
# Custom actions: recommendations
# ---------------------------------------------------------------------------
@app.get("/recommend/top-rated", tags=["Recommendations"], summary="Top-rated movies (weighted rating)",
         response_model=TopRatedResponse, responses={**ERR_400, **ERR_422})
def top_rated(
    genre: Genre | None = Query(None, description="Only movies of this genre"),
    year_from: int | None = Query(None, ge=1900, le=2030),
    year_to: int | None = Query(None, ge=1900, le=2030),
    min_ratings: int = Query(20, ge=1, le=300, description="m in the formula: minimum number of ratings"),
    n: int = Query(10, ge=1, le=50),
):
    """**Custom action 1.** Ranks movies by the IMDb-style weighted rating
    `WR = v/(v+m)·R + m/(v+m)·C`, so a movie with an average of 5.0 from two people does not beat
    a movie with 4.4 from 300 people. Works for new users who have rated nothing yet (cold start)."""
    return rec.top_rated(genre.value if genre else None, n, min_ratings, year_from, year_to)


@app.get("/recommend/similar", tags=["Recommendations"], summary="Movies similar to one movie (ML)",
         response_model=SimilarResponse, responses={**ERR_400, **ERR_404, **ERR_422})
def similar_movies(
    title: str | None = Query(None, max_length=150, description="Movie title (year optional)",
                              examples=["Toy Story"]),
    movie_id: int | None = Query(None, gt=0, description="Or the MovieLens id"),
    method: Method = Query(Method.hybrid, description="content, collaborative or hybrid"),
    n: int = Query(10, ge=1, le=30),
    min_ratings: int = Query(10, ge=0, le=300, description="Skip obscure movies"),
):
    """**Custom action 2 (machine learning).** Give a title or a movie_id.
    * `content`: TF-IDF vectors of genres + user tags + decade, compared with cosine similarity.
    * `collaborative`: item-based collaborative filtering; movies that the same users rated alike.
    * `hybrid` (default): 20 % content + 80 % collaborative, each scaled to 0–1 (best in the evaluation).

    Each result says *why* it was recommended."""
    if title is None and movie_id is None:
        raise InvalidRequestError("Give either 'title' or 'movie_id'.")
    return rec.similar(movie_id, title, n, method.value, min_ratings)


FOR_ME_EXAMPLES = {
    "animation_fan": {
        "summary": "Animation fan who dislikes horror",
        "value": {"ratings": [{"title": "Toy Story", "rating": 5}, {"title": "Finding Nemo", "rating": 4.5},
                              {"title": "Shrek", "rating": 4}, {"title": "Saw", "rating": 1}],
                  "n": 5, "method": "hybrid"},
    },
    "action_fan_collaborative": {
        "summary": "Action / sci-fi fan, collaborative filtering only",
        "value": {"ratings": [{"title": "The Dark Knight", "rating": 5}, {"title": "Inception", "rating": 4.5},
                              {"title": "The Matrix", "rating": 5}, {"title": "The Notebook", "rating": 1.5}],
                  "n": 5, "method": "collaborative"},
    },
    "by_movie_id_and_genre": {
        "summary": "Movies given by id, only Comedy recommendations",
        "value": {"ratings": [{"movie_id": 1, "rating": 4.5}, {"movie_id": 2571, "rating": 4}],
                  "n": 5, "genre": "Comedy"},
    },
    "invalid_input": {
        "summary": "Invalid: rating 6, rating 3.3, no title or id (gives 422)",
        "value": {"ratings": [{"title": "Toy Story", "rating": 6}, {"title": "Shrek", "rating": 3.3},
                              {"rating": 4}], "n": 5},
    },
    "unknown_title": {
        "summary": "Typo in a title (gives 404 with suggestions)",
        "value": {"ratings": [{"title": "Toy Stroy", "rating": 5}], "n": 5},
    },
}


@app.post("/recommend/for-me", tags=["Recommendations"], summary="Personal recommendations from your ratings (ML)",
          response_model=PersonalResponse, responses={**ERR_400, **ERR_404, **ERR_422})
def recommend_for_me(request: RecommendRequest = Body(..., openapi_examples=FOR_ME_EXAMPLES)):
    """**Custom action 3 (machine learning).** Send the movies you have watched with your ratings.
    Ratings above 3 stars pull the recommendations towards a movie; ratings below 3 push them away.

    The response shows how each title was matched, your taste profile (favourite genres),
    and for every recommendation the movie *because you liked* it and, with collaborative filtering,
    your predicted rating. With no liked movies it falls back to the top-rated movies (cold start)."""
    rated, matched = [], []
    for item in request.ratings:
        mid = rec.resolve(item.movie_id, item.title)
        rated.append((mid, item.rating))
        matched.append({"you_gave": item.title if item.movie_id is None else f"movie_id {item.movie_id}",
                        "matched_to": rec.display(mid), "movie_id": mid, "rating": item.rating})
    result = rec.recommend_for_user(rated, request.n, request.method.value,
                                    request.genre.value if request.genre else None, request.min_ratings)
    return {"matched_movies": matched, **result}


# ---------------------------------------------------------------------------
# Custom actions: analysis
# ---------------------------------------------------------------------------
@app.get("/analysis/summary", tags=["Analysis"], summary="Descriptive statistics of the dataset",
         response_model=SummaryResponse)
def dataset_summary():
    """**Custom action 4.** Size, sparsity, rating mean/median/standard deviation,
    rating distribution and ratings per user and per movie."""
    return rec.summary()


@app.get("/analysis/genres", tags=["Analysis"], summary="Statistics per genre",
         response_model=GenreStatsResponse, responses=ERR_422)
def genre_statistics(sort_by: SortGenres = Query(SortGenres.movies)):
    """**Custom action 5.** For each genre: number of movies, share of the catalogue,
    number of ratings and average rating."""
    return {"genres": rec.genre_stats(sort_by.value)}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000)
