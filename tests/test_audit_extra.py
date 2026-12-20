"""Additional audit/STLC coverage: auth edge cases, ownership, limits, CORS."""

import jwt
import mongomock
import pytest
from datetime import datetime, timedelta, timezone
from pymongo.errors import PyMongoError

from backend.core import get_db, settings


class _BoomCollection:
    def __init__(self, inner):
        self.inner = inner

    def insert_one(self, document):
        raise PyMongoError("simulated database failure")


class _BoomDB:
    def __init__(self, inner):
        self.inner = inner

    def __getitem__(self, name):
        if name == "datasets":
            return _BoomCollection(self.inner["datasets"])
        return self.inner[name]


def test_duplicate_registration_returns_409(client):
    payload = {"name": "Dup User", "email": "duplicate@test.local", "password": "password123"}
    assert client.post("/auth/register", json=payload).status_code == 200
    assert client.post("/auth/register", json=payload).status_code == 409


def test_invalid_and_expired_tokens_return_401(client):
    assert client.get("/auth/me", headers={"Authorization": "Bearer not-a-token"}).status_code == 401
    expired = jwt.encode(
        {"sub": "ghost@test.local", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        settings.secret_key,
        algorithm="HS256",
    )
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_upload_db_failure_returns_503(client, auth, db):
    user = auth()
    app_deps = client.app.dependency_overrides
    original = app_deps.get(get_db)
    app_deps[get_db] = lambda: _BoomDB(db)
    try:
        with open("tests/fixtures/sample_business.csv", "rb") as handle:
            response = client.post(
                "/datasets/upload",
                headers=user["headers"],
                files={"file": ("sample_business.csv", handle, "text/csv")},
            )
    finally:
        if original is not None:
            app_deps[get_db] = original
        else:
            app_deps.pop(get_db, None)
    assert response.status_code == 503, response.text
    assert response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"


def test_oversized_upload_is_rejected(client, auth, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    user = auth()
    payload = b"Date,Revenue,Expenses\n" + b"2026-01-01,1000,500\n" * (1024 * 1024)
    response = client.post(
        "/datasets/upload",
        headers=user["headers"],
        files={"file": ("large.csv", payload, "text/csv")},
    )
    assert response.status_code == 413, response.text


def test_cors_allowed_and_disallowed_origins(client):
    allowed = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"
    blocked = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in blocked.headers


def test_idor_protects_all_dataset_scoped_routes(client, auth, upload_csv):
    owner = auth()
    dataset_id = upload_csv("tests/fixtures/sample_business.csv", owner["headers"])

    evaluation = client.post(
        f"/datasets/{dataset_id}/decisions/evaluate",
        json={"dataset_id": dataset_id, "strategies": [{"name": "Cut 10%", "expense_reduction_pct": 10}]},
        headers=owner["headers"],
    ).json()["data"]
    decision = client.post(
        f"/datasets/{dataset_id}/decisions",
        json={
            "dataset_id": dataset_id,
            "evaluation_id": evaluation["evaluation_id"],
            "strategy_name": "Cut 10%",
            "rationale": "Testing ownership boundaries across the API.",
            "owner": "Ada",
        },
        headers=owner["headers"],
    )
    assert decision.status_code == 200, decision.text
    decision_id = decision.json()["data"]["id"]

    other = auth(email="idor-other@test.local")
    headers = other["headers"]

    assert client.get(f"/datasets/{dataset_id}", headers=headers).status_code == 404
    assert client.get(f"/datasets/{dataset_id}/dashboard", headers=headers).status_code == 404
    assert client.post(
        f"/datasets/{dataset_id}/scenarios",
        json={"dataset_id": dataset_id, "strategies": [{"name": "X", "expense_reduction_pct": 5}]},
        headers=headers,
    ).status_code == 404
    assert client.post(
        f"/datasets/{dataset_id}/decisions/evaluate",
        json={"dataset_id": dataset_id, "strategies": [{"name": "X"}]},
        headers=headers,
    ).status_code == 404
    assert client.post(
        f"/datasets/{dataset_id}/decisions",
        json={
            "dataset_id": dataset_id,
            "evaluation_id": evaluation["evaluation_id"],
            "strategy_name": "Cut 10%",
            "rationale": "Trying to create a decision on someone else's dataset.",
            "owner": "Mallory",
        },
        headers=headers,
    ).status_code == 404
    assert client.get(f"/datasets/{dataset_id}/decisions", headers=headers).status_code == 404
    assert client.get(f"/decisions/{decision_id}", headers=headers).status_code == 404
    assert client.post(f"/decisions/{decision_id}/approve", headers=headers).status_code == 404
    assert client.post(f"/decisions/{decision_id}/reject", headers=headers).status_code == 404
    assert client.post(f"/decisions/{decision_id}/outcome", json={"actuals": {"profit": 1}}, headers=headers).status_code == 404
    assert client.get(f"/ai/history/{dataset_id}", headers=headers).status_code == 404
    assert client.post("/ai/chat", json={"message": "hello", "dataset_id": dataset_id}, headers=headers).status_code == 404
    assert client.delete(f"/ai/history/{dataset_id}", headers=headers).status_code == 404
    assert client.get(f"/datasets/{dataset_id}/reports/executive/pdf", headers=headers).status_code == 404