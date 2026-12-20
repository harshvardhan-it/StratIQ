"""Security configuration checks."""

import uuid

from backend.core import settings


def test_security_headers(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert response.headers["Permissions-Policy"].startswith("camera=()")


def test_upload_uses_configured_directory(client, auth, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    headers = auth()["headers"]
    with open("tests/fixtures/sample_business.csv", "rb") as handle:
        response = client.post(
            "/datasets/upload",
            headers=headers,
            files={"file": ("sample_business.csv", handle, "text/csv")},
        )
    assert response.status_code == 200, response.text
    assert any(path.is_file() for path in tmp_path.iterdir())


def test_registration_rate_limit(client):
    for index in range(5):
        response = client.post(
            "/auth/register",
            json={
                "name": f"Rate User {index}",
                "email": f"rate-{uuid.uuid4()}@test.local",
                "password": "password123",
            },
        )
        assert response.status_code == 200, response.text

    blocked = client.post(
        "/auth/register",
        json={
            "name": "Rate User Blocked",
            "email": f"rate-{uuid.uuid4()}@test.local",
            "password": "password123",
        },
    )
    assert blocked.status_code == 429
    assert "Rate limit exceeded" in blocked.text