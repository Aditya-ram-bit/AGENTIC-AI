"""Lab 3 - Movie Recommendation API (FastAPI).

Run:  uvicorn main:app --reload      then open http://127.0.0.1:8000/docs
"""
from fastapi import FastAPI

app = FastAPI(
    title="Movie Recommendation API",
    version="0.1.0",
    description="Lab 3: a FastAPI service that recommends movies from the MovieLens dataset.",
)


@app.get("/", tags=["Home"], summary="Welcome message")
def home():
    """Home endpoint: says what the API does and where the documentation is."""
    return {
        "message": "Welcome to the Movie Recommendation API",
        "docs": "/docs",
        "redoc": "/redoc",
        "openapi": "/openapi.json",
    }
