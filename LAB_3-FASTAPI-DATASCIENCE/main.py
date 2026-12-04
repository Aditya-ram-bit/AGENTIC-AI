"""Lab 3 - Movie Recommendation API (FastAPI).

Run:  uvicorn main:app --reload      then open http://127.0.0.1:8000/docs
"""
from contextlib import asynccontextmanager
from enum import Enum

from fastapi import FastAPI, HTTPException, Path, Query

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
    version="0.2.0",
    description="Lab 3: a FastAPI service that recommends movies from the MovieLens dataset.",
    lifespan=lifespan,
)

Genre = Enum("Genre", {g.replace("-", "_"): g for g in GENRES}, type=str)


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
