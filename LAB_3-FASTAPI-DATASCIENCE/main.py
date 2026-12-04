"""Lab 3 - Movie Recommendation API (FastAPI).

Run:  uvicorn main:app --reload      then open http://127.0.0.1:8000/docs
"""
from contextlib import asynccontextmanager
from enum import Enum

from fastapi import FastAPI, HTTPException, Path, Query
from pydantic import BaseModel, Field

from recommender import GENRES, InvalidRequestError, MovieNotFoundError, MovieRecommender

rec: MovieRecommender | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the dataset once when the server starts."""
    global rec
    rec = MovieRecommender()
    yield


app = FastAPI(
    title="Movie Recommendation API",
    version="0.3.0",
    description="Lab 3: a FastAPI service that recommends movies from the MovieLens dataset.",
    lifespan=lifespan,
)

Genre = Enum("Genre", {g.replace("-", "_"): g for g in GENRES}, type=str)


class SortMovies(str, Enum):
    popularity = "popularity"
    rating = "rating"
    year = "year"
    title = "title"


class Method(str, Enum):
    content = "content"
    collaborative = "collaborative"
    hybrid = "hybrid"


class SortGenres(str, Enum):
    movies = "movies"
    ratings = "ratings"
    average_rating = "average_rating"
    genre = "genre"


@app.get("/", tags=["Home"], summary="Welcome message")
def home():
    """Home endpoint: says what the API does and where the documentation is."""
    return {
        "message": "Welcome to the Movie Recommendation API",
        "dataset": "MovieLens small (GroupLens)",
        "docs": "/docs",
        "redoc": "/redoc",
        "openapi": "/openapi.json",
    }


@app.get("/movies", tags=["Movies"], summary="Search and filter movies")
def search_movies(
    title: str | None = Query(None, max_length=100, description="Part of the title, e.g. 'toy story'"),
    genre: Genre | None = Query(None, description="Only movies of this genre"),
    year_from: int | None = Query(None, ge=1900, le=2030),
    year_to: int | None = Query(None, ge=1900, le=2030),
    min_ratings: int = Query(0, ge=0, description="Hide movies with fewer ratings than this"),
    sort_by: SortMovies = Query(SortMovies.popularity),
    limit: int = Query(10, ge=1, le=50),
):
    try:
        return rec.search(title, genre.value if genre else None, year_from, year_to,
                          min_ratings, sort_by.value, limit)
    except InvalidRequestError as err:
        raise HTTPException(status_code=400, detail=str(err))


@app.get("/movies/{movie_id}", tags=["Movies"], summary="Details of one movie")
def movie_details(movie_id: int = Path(..., gt=0, description="MovieLens movie id, e.g. 1 = Toy Story")):
    try:
        return rec.details(movie_id)
    except MovieNotFoundError as err:
        raise HTTPException(status_code=404, detail=str(err))


@app.get("/analysis/summary", tags=["Analysis"], summary="Descriptive statistics of the dataset")
def dataset_summary():
    return rec.summary()


@app.get("/analysis/genres", tags=["Analysis"], summary="Statistics per genre")
def genre_statistics(sort_by: SortGenres = Query(SortGenres.movies)):
    return {"genres": rec.genre_stats(sort_by.value)}


# ---------------------------------------------------------------------------
# Custom actions: recommendations
# ---------------------------------------------------------------------------
class RatedMovie(BaseModel):
    title: str | None = Field(None, max_length=150)
    movie_id: int | None = Field(None, gt=0)
    rating: float = Field(..., ge=0.5, le=5.0)


class RecommendRequest(BaseModel):
    ratings: list[RatedMovie] = Field(..., min_length=1, max_length=50)
    n: int = Field(10, ge=1, le=30)
    method: Method = Method.hybrid
    genre: Genre | None = None
    min_ratings: int = Field(10, ge=0)


@app.get("/recommend/top-rated", tags=["Recommendations"], summary="Top-rated movies (weighted rating)")
def top_rated(
    genre: Genre | None = Query(None),
    year_from: int | None = Query(None, ge=1900, le=2030),
    year_to: int | None = Query(None, ge=1900, le=2030),
    min_ratings: int = Query(20, ge=1, le=300),
    n: int = Query(10, ge=1, le=50),
):
    try:
        return rec.top_rated(genre.value if genre else None, n, min_ratings, year_from, year_to)
    except InvalidRequestError as err:
        raise HTTPException(status_code=400, detail=str(err))


@app.get("/recommend/similar", tags=["Recommendations"], summary="Movies similar to one movie")
def similar_movies(
    title: str | None = Query(None, max_length=150),
    movie_id: int | None = Query(None, gt=0),
    method: Method = Query(Method.content),
    n: int = Query(10, ge=1, le=30),
    min_ratings: int = Query(10, ge=0),
):
    if title is None and movie_id is None:
        raise HTTPException(status_code=400, detail="Give either title or movie_id.")
    try:
        return rec.similar(movie_id, title, n, method.value, min_ratings)
    except MovieNotFoundError as err:
        raise HTTPException(status_code=404, detail={"message": str(err), "suggestions": err.suggestions})


@app.post("/recommend/for-me", tags=["Recommendations"], summary="Personal recommendations from your ratings")
def recommend_for_me(request: RecommendRequest):
    try:
        rated = [(rec.resolve(item.movie_id, item.title), item.rating) for item in request.ratings]
        return rec.recommend_for_user(rated, request.n, request.method.value,
                                      request.genre.value if request.genre else None, request.min_ratings)
    except MovieNotFoundError as err:
        raise HTTPException(status_code=404, detail={"message": str(err), "suggestions": err.suggestions})
    except InvalidRequestError as err:
        raise HTTPException(status_code=400, detail=str(err))
