"""Shared fixtures: API client backed by an in-memory MongoDB (mongomock)."""

import os

os.environ.setdefault("MONGODB_URI", "mongodb://localhost:27017")
os.environ.setdefault("SECRET_KEY", "test-secret-key-0123456789abcdef")
os.environ.setdefault("NIM_API_KEY", "")

import mongomock
import pytest
from fastapi.testclient import TestClient

from backend.core import get_db
from backend.main import app
from backend.routers import limiter


@pytest.fixture(autouse=True)
def reset_rate_limits():
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture
def db():
    client = mongomock.MongoClient()
    return client["neurosync"]


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def auth(client):
    def _register(name: str = "Test User", email: str | None = None, password: str = "password123"):
        email = email or f"user_{abs(hash(email or name))}@test.local"
        response = client.post("/auth/register", json={"name": name, "email": email, "password": password})
        assert response.status_code == 200, response.text
        return {"token": response.json()["data"]["access_token"], "email": email, "headers": {"Authorization": f"Bearer {response.json()['data']['access_token']}"}}

    return _register


@pytest.fixture
def upload_csv(client, auth):
    def _upload(path: str, headers: dict):
        with open(path, "rb") as handle:
            response = client.post(
                "/datasets/upload",
                headers=headers,
                files={"file": ("sample_business.csv", handle, "text/csv")},
            )
        assert response.status_code == 200, response.text
        return response.json()["data"]["dataset_id"]

    return _upload
