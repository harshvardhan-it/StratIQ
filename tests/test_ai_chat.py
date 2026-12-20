"""AI Workspace tests: provider failure handling, history scoping, persistence."""

import pytest

from backend.ai_service import AIUnavailable


def test_chat_with_mocked_nemotron(client, auth, upload_csv, monkeypatch):
    async def fake_ask(message, analysis=None, history=None):
        return f"MOCKED ANSWER to: {message}"

    monkeypatch.setattr("backend.routers.ask_nemotron", fake_ask)
    user = auth()
    dataset_id = upload_csv("tests/fixtures/sample_business.csv", user["headers"])

    response = client.post(
        "/ai/chat",
        json={"message": "Why is profit declining?", "dataset_id": dataset_id},
        headers=user["headers"],
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["response"] == "MOCKED ANSWER to: Why is profit declining?"

    history = client.get(f"/ai/history/{dataset_id}", headers=user["headers"])
    messages = history.json()["data"]
    assert [m["role"] for m in messages] == ["assistant", "user"]
    assert messages[0]["content"].startswith("MOCKED ANSWER")


def test_chat_history_scoped_to_dataset(client, auth, upload_csv):
    user = auth()
    dataset_a = upload_csv("tests/fixtures/sample_business.csv", user["headers"])
    # Upload the same file again to get a second dataset.
    dataset_b = upload_csv("tests/fixtures/sample_business.csv", user["headers"])
    assert dataset_a != dataset_b

    # No provider configured -> 502, but the request must be authorized first.
    response = client.post(
        "/ai/chat",
        json={"message": "hello", "dataset_id": dataset_a},
        headers=user["headers"],
    )
    assert response.status_code == 502

    # A user cannot read another dataset's history even with a valid token.
    other = auth(email="other@test.local")
    assert client.get(f"/ai/history/{dataset_a}", headers=other["headers"]).status_code == 404


def test_chat_ai_unavailable_returns_generic_error(client, auth, upload_csv, monkeypatch):
    async def fake_ask(*args, **kwargs):
        raise AIUnavailable("provider exploded with internals")

    monkeypatch.setattr("backend.routers.ask_nemotron", fake_ask)
    user = auth()
    dataset_id = upload_csv("tests/fixtures/sample_business.csv", user["headers"])
    response = client.post(
        "/ai/chat",
        json={"message": "hello", "dataset_id": dataset_id},
        headers=user["headers"],
    )
    assert response.status_code == 502
    assert "internals" not in response.text


def test_clear_history(client, auth, upload_csv, monkeypatch):
    async def fake_ask(message, analysis=None, history=None):
        return "answer"

    monkeypatch.setattr("backend.routers.ask_nemotron", fake_ask)
    user = auth()
    dataset_id = upload_csv("tests/fixtures/sample_business.csv", user["headers"])
    client.post("/ai/chat", json={"message": "q1", "dataset_id": dataset_id}, headers=user["headers"])
    assert len(client.get(f"/ai/history/{dataset_id}", headers=user["headers"]).json()["data"]) == 2

    cleared = client.delete(f"/ai/history/{dataset_id}", headers=user["headers"])
    assert cleared.status_code == 200
    assert client.get(f"/ai/history/{dataset_id}", headers=user["headers"]).json()["data"] == []
