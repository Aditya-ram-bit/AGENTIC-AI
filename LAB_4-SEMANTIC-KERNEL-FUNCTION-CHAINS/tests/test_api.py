"""The optional extension: EDA endpoints added to the Lab 3 FastAPI app."""
import pytest
from fastapi.testclient import TestClient

import api
from conftest import TEST_INPUTS


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    api.RUNS_DIR = tmp_path_factory.mktemp("api_runs")
    api.wrappers.clear()
    with TestClient(api.app) as c:
        yield c


def test_lab3_and_lab4_in_one_app(client):
    assert api.app.state.lab3_connected
    assert client.get("/movies", params={"title": "matrix", "limit": 1}).json()["movies"][0]["title"] == \
        "The Matrix (1999)"                                  # Lab 3 still works
    paths = client.get("/openapi.json").json()["paths"]
    assert "/recommend/for-me" in paths and "/eda/run" in paths and "/eda/upload" in paths


def test_run_chain_on_lab3_movies(client):
    r = client.post("/eda/run", json={"dataset": "lab3_movies", "chain": "full_eda"})
    body = r.json()
    assert r.status_code == 200 and body["status"] == "completed" and len(body["steps"]) == 6
    report = client.get(body["report_url"])
    assert report.status_code == 200 and "Automated EDA report: lab3_movies" in report.text
    assert client.get(f"/eda/runs/{body['run_id']}").json()["status"] == "completed"


def test_individual_functions_endpoint(client):
    profile = client.get("/eda/profile/students_messy").json()
    assert profile["duplicate_rows"] == 4 and profile["quality_score"] < 90


def test_upload_own_csv(client):
    with open(TEST_INPUTS / "semicolon_separated.csv", "rb") as f:
        r = client.post("/eda/upload", files={"file": ("weather.csv", f, "text/csv")}, data={"chain": "quick_stats"})
    assert r.status_code == 200 and r.json()["status"] == "completed" and r.json()["report_url"] is None


@pytest.mark.parametrize("name, content, message", [
    ("notes.txt", b"hello", "not a supported file type"), ("empty.csv", b"", "empty (0 bytes)"),
    ("bad.csv", b"a,b\n1,2\n3,4,5,6\n", "same number of values")])
def test_upload_bad_files(client, name, content, message):
    r = client.post("/eda/upload", files={"file": (name, content, "text/csv")})
    assert r.status_code == 400 and message in r.json()["message"]


def test_invalid_requests(client):
    assert client.post("/eda/run", json={"dataset": "titanic"}).status_code == 422
    assert client.post("/eda/run", json={"dataset": "penguins", "outlier_action": "delete"}).status_code == 422
    assert client.get("/eda/runs/not-an-id/report").status_code == 422
    r = client.get("/eda/runs/0123abcd/report")
    assert r.status_code == 404 and r.json()["error"] == "not_found"


def test_discovery_endpoints(client):
    assert len(client.get("/eda/functions").json()) >= 7
    assert set(client.get("/eda/chains").json()) == {"full_eda", "clean_data", "quick_stats", "full_eda_ai"}
    assert client.get("/eda").json()["connected_to_lab3"] is True
