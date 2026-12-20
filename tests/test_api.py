"""API-level tests: auth, upload/analysis, isolation, scenarios, decisions, PDF."""

import io


def _csv_bytes(rows: str) -> bytes:
    return rows.encode("utf-8")


def test_register_login_me(client):
    registered = client.post("/auth/register", json={"name": "Ada", "email": "ada@test.local", "password": "password123"})
    assert registered.status_code == 200
    token = registered.json()["data"]["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    me = client.get("/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["data"]["email"] == "ada@test.local"

    login = client.post("/auth/login", json={"email": "ada@test.local", "password": "password123"})
    assert login.status_code == 200
    assert login.json()["data"]["access_token"]

    duplicate = client.post("/auth/register", json={"name": "Ada2", "email": "ada@test.local", "password": "password123"})
    assert duplicate.status_code == 409

    bad = client.post("/auth/login", json={"email": "ada@test.local", "password": "wrong-password"})
    assert bad.status_code == 401


def test_upload_analyzes_dataset(client, auth, upload_csv):
    user = auth()
    dataset_id = upload_csv("tests/fixtures/sample_business.csv", user["headers"])

    dataset = client.get(f"/datasets/{dataset_id}", headers=user["headers"])
    assert dataset.status_code == 200
    analysis = dataset.json()["data"]["analysis"]
    assert analysis["kpis"]["derived"]["profit"] == 504000
    assert analysis["health"]["score"] > 0
    assert any(a["metric"] == "Expenses" for a in analysis["anomalies"])

    dashboard = client.get(f"/datasets/{dataset_id}/dashboard", headers=user["headers"])
    assert dashboard.status_code == 200
    assert dashboard.json()["data"]["analysis"]["health"]["status"] in {"Healthy", "Watch", "At Risk"}


def test_upload_rejects_bad_extension(client, auth):
    headers = auth()["headers"]
    response = client.post(
        "/datasets/upload",
        headers=headers,
        files={"file": ("payload.exe", b"MZ", "application/octet-stream")},
    )
    assert response.status_code == 400


def test_upload_rejects_empty_file(client, auth):
    headers = auth()["headers"]
    response = client.post(
        "/datasets/upload",
        headers=headers,
        files={"file": ("empty.csv", io.BytesIO(b""), "text/csv")},
    )
    assert response.status_code == 400


def test_user_isolation(client, auth, upload_csv):
    owner = auth(email="owner@test.local")
    intruder = auth(email="intruder@test.local")
    dataset_id = upload_csv("tests/fixtures/sample_business.csv", owner["headers"])

    assert client.get(f"/datasets/{dataset_id}", headers=intruder["headers"]).status_code == 404
    assert client.get(f"/datasets/{dataset_id}/dashboard", headers=intruder["headers"]).status_code == 404
    assert client.post(f"/datasets/{dataset_id}/decisions/evaluate", headers=intruder["headers"], json={
        "dataset_id": dataset_id,
        "strategies": [{"name": "S", "expense_reduction_pct": 10}],
    }).status_code == 404


def test_scenarios_are_deterministic_and_bounded(client, auth, upload_csv):
    user = auth()
    dataset_id = upload_csv("tests/fixtures/sample_business.csv", user["headers"])
    payload = {
        "dataset_id": dataset_id,
        "strategies": [
            {"name": "Cut costs 10%", "expense_reduction_pct": 10, "price_change_pct": 0, "volume_change_pct": 0},
            {"name": "Raise price 5%", "expense_reduction_pct": 0, "price_change_pct": 5, "volume_change_pct": 0},
        ],
    }
    first = client.post(f"/datasets/{dataset_id}/scenarios", json=payload, headers=user["headers"])
    second = client.post(f"/datasets/{dataset_id}/scenarios", json=payload, headers=user["headers"])
    assert first.status_code == 200, first.text
    assert first.json()["data"]["strategies"] == second.json()["data"]["strategies"]

    best = first.json()["data"]["strategies"][0]["best_case"]
    worst = first.json()["data"]["strategies"][0]["worst_case"]
    assert best["profit"] >= first.json()["data"]["strategies"][0]["base"]["profit"] >= worst["profit"]


def test_evaluation_and_decision_lifecycle(client, auth, upload_csv):
    user = auth()
    dataset_id = upload_csv("tests/fixtures/sample_business.csv", user["headers"])
    evaluation = client.post(
        f"/datasets/{dataset_id}/decisions/evaluate",
        json={
            "dataset_id": dataset_id,
            "strategies": [
                {"name": "Do nothing", "expense_reduction_pct": 0},
                {"name": "Cut 15% costs", "expense_reduction_pct": 15},
            ],
        },
        headers=user["headers"],
    )
    assert evaluation.status_code == 200, evaluation.text
    data = evaluation.json()["data"]
    assert data["recommended"] == "Cut 15% costs"
    evaluation_id = data["evaluation_id"]

    decision = client.post(
        f"/datasets/{dataset_id}/decisions",
        json={
            "dataset_id": dataset_id,
            "evaluation_id": evaluation_id,
            "strategy_name": "Cut 15% costs",
            "rationale": "Costs are the largest controllable driver in this dataset.",
            "owner": "Ada",
            "deadline": "2026-12-31",
        },
        headers=user["headers"],
    )
    assert decision.status_code == 200, decision.text
    decision_id = decision.json()["data"]["id"]
    assert decision.json()["data"]["status"] == "pending_approval"

    approved = client.post(f"/decisions/{decision_id}/approve", json={"rationale": "Approved by management"}, headers=user["headers"])
    assert approved.status_code == 200
    assert approved.json()["data"]["status"] == "approved"

    outcome = client.post(
        f"/decisions/{decision_id}/outcome",
        json={"actuals": {"profit": 600000}},
        headers=user["headers"],
    )
    assert outcome.status_code == 200, outcome.text
    assert "profit" in outcome.json()["data"]["errors"]

    # Re-approving a resolved decision must conflict.
    assert client.post(f"/decisions/{decision_id}/approve", headers=user["headers"]).status_code == 409


def test_decision_rejection_path(client, auth, upload_csv):
    user = auth()
    dataset_id = upload_csv("tests/fixtures/sample_business.csv", user["headers"])
    evaluation = client.post(
        f"/datasets/{dataset_id}/decisions/evaluate",
        json={"dataset_id": dataset_id, "strategies": [{"name": "Option A", "expense_reduction_pct": 5}]},
        headers=user["headers"],
    ).json()["data"]
    decision = client.post(
        f"/datasets/{dataset_id}/decisions",
        json={
            "dataset_id": dataset_id,
            "evaluation_id": evaluation["evaluation_id"],
            "strategy_name": "Option A",
            "rationale": "Testing the rejection path.",
            "owner": "Ada",
        },
        headers=user["headers"],
    )
    decision_id = decision.json()["data"]["id"]
    rejected = client.post(f"/decisions/{decision_id}/reject", json={"rationale": "Not now"}, headers=user["headers"])
    assert rejected.status_code == 200
    assert rejected.json()["data"]["status"] == "rejected"


def test_executive_pdf_is_valid_pdf(client, auth, upload_csv):
    user = auth()
    dataset_id = upload_csv("tests/fixtures/sample_business.csv", user["headers"])
    response = client.get(f"/datasets/{dataset_id}/reports/executive/pdf", headers=user["headers"])
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    assert len(response.content) > 500


def test_report_json_sections(client, auth, upload_csv):
    user = auth()
    dataset_id = upload_csv("tests/fixtures/sample_business.csv", user["headers"])
    response = client.get(f"/datasets/{dataset_id}/reports/risk", headers=user["headers"])
    assert response.status_code == 200
    assert "risk" in response.json()["data"]["sections"]
