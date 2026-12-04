import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # so "import main" works

import main  # noqa: E402


@pytest.fixture(scope="session")
def client():
    """One test client for all tests; 'with' runs the startup code that loads the dataset."""
    with TestClient(main.app) as c:
        yield c
