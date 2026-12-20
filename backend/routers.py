"""API routers: auth, datasets, scenarios, decisions, AI chat, reports."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

from slowapi import Limiter
from slowapi.util import get_remote_address

from backend.ai_service import AIUnavailable, ask_nemotron
from backend.core import (
    LoginRequest,
    RegisterRequest,
    create_access_token,
    get_current_user,
    get_db,
    hash_password,
    settings,
    verify_password,
)
from backend.engines import (
    evaluate_strategies_base,
    scenario_with_bounds,
)
from backend.pipeline import save_and_analyze

logger = logging.getLogger("neurosync.api")

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["300/hour"],
    storage_uri="memory://",
)

auth_router = APIRouter(prefix="/auth", tags=["Auth"])
datasets_router = APIRouter(prefix="/datasets", tags=["Datasets"])
decisions_router = APIRouter(prefix="/decisions", tags=["Decisions"])
ai_router = APIRouter(prefix="/ai", tags=["AI"])


def _oid(value: str) -> ObjectId:
    try:
        return ObjectId(value)
    except Exception:
        raise HTTPException(status_code=404, detail="Not found.") from None


def _own_dataset(db, dataset_id: str, user: dict) -> dict:
    ds = db["datasets"].find_one({"_id": _oid(dataset_id)})
    if not ds or ds.get("user_id") != user["_id"]:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return ds


def _public_user(user: dict) -> dict:
    return {"id": str(user["_id"]), "name": user.get("name", ""), "email": user.get("email", "")}


# --------------------------------------------------------------------------- #
# Auth
# --------------------------------------------------------------------------- #
@auth_router.post("/register")
@limiter.limit("5/minute")
def register(request: Request, body: RegisterRequest, db=Depends(get_db)):
    email = body.email.strip().lower()
    if db["users"].find_one({"email": email}):
        raise HTTPException(status_code=409, detail="Email already registered.")
    doc = {
        "name": body.name.strip(),
        "email": email,
        "password_hash": hash_password(body.password),
        "created_at": datetime.now(timezone.utc),
    }
    result = db["users"].insert_one(doc)
    doc["_id"] = result.inserted_id
    return {
        "success": True,
        "data": {"access_token": create_access_token(email), "user": _public_user(doc)},
    }


@auth_router.post("/login")
@limiter.limit("10/minute")
def login(request: Request, body: LoginRequest, db=Depends(get_db)):
    email = body.email.strip().lower()
    user = db["users"].find_one({"email": email})
    if not user or not verify_password(body.password, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Invalid credentials.")
    return {
        "success": True,
        "data": {"access_token": create_access_token(email), "user": _public_user(user)},
    }


@auth_router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return {"success": True, "data": _public_user(user)}


# --------------------------------------------------------------------------- #
# Datasets
# --------------------------------------------------------------------------- #
@datasets_router.post("/upload")
@limiter.limit("10/minute")
async def upload(
    request: Request,
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
    db=Depends(get_db),
):
    result = await save_and_analyze(file, user, db)
    return {"success": True, "data": {"dataset_id": result["id"], "analysis": result["dataset"]["analysis"]}}


@datasets_router.get("/")
def list_datasets(user: dict = Depends(get_current_user), db=Depends(get_db)):
    docs = db["datasets"].find({"user_id": user["_id"]}).sort("uploaded_at", -1).limit(100)
    return {
        "success": True,
        "data": [
            {
                "id": str(d["_id"]),
                "filename": d.get("filename_original", ""),
                "rows": d.get("rows"),
                "columns": d.get("columns"),
                "status": d.get("status"),
                "uploaded_at": d.get("uploaded_at").isoformat() if d.get("uploaded_at") else None,
            }
            for d in docs
        ],
    }


@datasets_router.get("/{dataset_id}")
def get_dataset(dataset_id: str, user: dict = Depends(get_current_user), db=Depends(get_db)):
    ds = _own_dataset(db, dataset_id, user)
    return {"success": True, "data": {"id": str(ds["_id"]), "analysis": ds.get("analysis", {})}}


@datasets_router.get("/{dataset_id}/dashboard")
def dashboard(dataset_id: str, user: dict = Depends(get_current_user), db=Depends(get_db)):
    ds = _own_dataset(db, dataset_id, user)
    analysis = ds.get("analysis", {})
    latest_scenario = db["scenarios"].find_one({"user_id": user["_id"], "dataset_id": ds["_id"]}, sort=[("created_at", -1)])
    latest_decision = db["decisions"].find_one({"user_id": user["_id"], "dataset_id": ds["_id"]}, sort=[("created_at", -1)])
    return {
        "success": True,
        "data": {
            "dataset": {
                "id": str(ds["_id"]),
                "filename": ds.get("filename_original", ""),
                "rows": ds.get("rows"),
                "columns": ds.get("columns"),
                "uploaded_at": ds.get("uploaded_at").isoformat() if ds.get("uploaded_at") else None,
            },
            "analysis": analysis,
            "latest_scenario_id": str(latest_scenario["_id"]) if latest_scenario else None,
            "latest_decision_id": str(latest_decision["_id"]) if latest_decision else None,
        },
    }


# --------------------------------------------------------------------------- #
# Scenario Lab (Module C)
# --------------------------------------------------------------------------- #
class StrategiesRequest(BaseModel):
    dataset_id: str
    strategies: list[dict[str, Any]]


def _strategy_payload(item: dict) -> dict[str, Any]:
    return {
        "name": str(item.get("name", "Strategy")),
        "expense_reduction_pct": float(item.get("expense_reduction_pct", 0)),
        "price_change_pct": float(item.get("price_change_pct", 0)),
        "volume_change_pct": float(item.get("volume_change_pct", 0)),
        "fixed_cost_change_pct": float(item.get("fixed_cost_change_pct", 0)),
    }


def _base_from_analysis(ds: dict) -> dict[str, float] | None:
    derived = ds.get("analysis", {}).get("kpis", {}).get("derived", {})
    if "revenue" not in derived or "expenses" not in derived:
        return None
    base = {"revenue": float(derived["revenue"]), "expenses": float(derived["expenses"])}
    base["profit"] = base["revenue"] - base["expenses"]
    return base


@datasets_router.post("/{dataset_id}/scenarios")
def create_scenarios(dataset_id: str, body: StrategiesRequest, user: dict = Depends(get_current_user), db=Depends(get_db)):
    ds = _own_dataset(db, dataset_id, user)
    base = _base_from_analysis(ds)
    if base is None:
        raise HTTPException(status_code=422, detail="Dataset needs Revenue and Expenses for scenario simulation.")
    strategies = [_strategy_payload(item) for item in body.strategies]
    results = []
    for strategy in strategies:
        results.append({"strategy": strategy, **scenario_with_bounds(base, strategy)})
    doc = {
        "user_id": user["_id"],
        "dataset_id": ds["_id"],
        "base": {k: round(v, 2) for k, v in base.items()},
        "strategies": results,
        "created_at": datetime.now(timezone.utc),
    }
    inserted = db["scenarios"].insert_one(doc)
    return {"success": True, "data": {"scenario_id": str(inserted.inserted_id), "base": doc["base"], "strategies": results}}


@datasets_router.get("/{dataset_id}/scenarios")
def list_scenarios(dataset_id: str, user: dict = Depends(get_current_user), db=Depends(get_db)):
    ds = _own_dataset(db, dataset_id, user)
    docs = db["scenarios"].find({"user_id": user["_id"], "dataset_id": ds["_id"]}).sort("created_at", -1).limit(50)
    return {"success": True, "data": [
        {"id": str(d["_id"]), "base": d.get("base"), "strategies": d.get("strategies"),
         "created_at": d.get("created_at").isoformat() if d.get("created_at") else None}
        for d in docs
    ]}


@datasets_router.post("/{dataset_id}/decisions/evaluate")
def evaluate(dataset_id: str, body: StrategiesRequest, user: dict = Depends(get_current_user), db=Depends(get_db)):
    ds = _own_dataset(db, dataset_id, user)
    base = _base_from_analysis(ds)
    if base is None:
        raise HTTPException(status_code=422, detail="This dataset does not expose Revenue and Expenses.")
    strategies = [_strategy_payload(item) for item in body.strategies]
    result = evaluate_strategies_base(base, strategies)
    doc = {
        "user_id": user["_id"],
        "dataset_id": ds["_id"],
        "kind": "evaluation",
        "base": base,
        "options": result.get("options", []),
        "weights": result.get("weights", {}),
        "created_at": datetime.now(timezone.utc),
    }
    inserted = db["evaluations"].insert_one(doc)
    return {"success": True, "data": {**result, "evaluation_id": str(inserted.inserted_id)}}


# --------------------------------------------------------------------------- #
# Decisions (Modules D-F)
# --------------------------------------------------------------------------- #
class DecisionCreate(BaseModel):
    dataset_id: str
    evaluation_id: str | None = None
    strategy_name: str | None = None
    rationale: str
    owner: str
    deadline: str | None = None


@datasets_router.post("/{dataset_id}/decisions")
def create_decision(dataset_id: str, body: DecisionCreate, user: dict = Depends(get_current_user), db=Depends(get_db)):
    ds = _own_dataset(db, dataset_id, user)
    predicted = None
    if body.evaluation_id:
        evaluation = db["evaluations"].find_one({"_id": _oid(body.evaluation_id), "user_id": user["_id"]})
        if not evaluation:
            raise HTTPException(status_code=404, detail="Evaluation not found.")
        option = next((o for o in evaluation.get("options", []) if o["strategy"] == body.strategy_name), None)
        if option:
            predicted = option["outcome"]
    if predicted is None:
        raise HTTPException(status_code=422, detail="Provide an evaluation_id matching the chosen strategy.")
    doc = {
        "user_id": user["_id"],
        "dataset_id": ds["_id"],
        "evaluation_id": body.evaluation_id,
        "strategy_name": body.strategy_name,
        "rationale": body.rationale,
        "owner": body.owner,
        "deadline": body.deadline,
        "status": "pending_approval",
        "predicted": predicted,
        "created_at": datetime.now(timezone.utc),
    }
    result = db["decisions"].insert_one(doc)
    return {"success": True, "data": {"id": str(result.inserted_id), "status": doc["status"]}}


@decisions_router.get("/{decision_id}")
def get_decision(decision_id: str, user: dict = Depends(get_current_user), db=Depends(get_db)):
    decision = db["decisions"].find_one({"_id": _oid(decision_id), "user_id": user["_id"]})
    if not decision:
        raise HTTPException(status_code=404, detail="Decision not found.")
    return {"success": True, "data": _decision_public(decision)}


@datasets_router.get("/{dataset_id}/decisions")
def list_decisions(dataset_id: str, user: dict = Depends(get_current_user), db=Depends(get_db)):
    ds = _own_dataset(db, dataset_id, user)
    docs = db["decisions"].find({"user_id": user["_id"], "dataset_id": ds["_id"]}).sort("created_at", -1).limit(50)
    return {"success": True, "data": [_decision_public(d) for d in docs]}


@decisions_router.post("/{decision_id}/approve")
def approve_decision(decision_id: str, body: dict = {}, user: dict = Depends(get_current_user), db=Depends(get_db)):
    return _decide(decision_id, user, db, "approved", body.get("rationale", ""))


@decisions_router.post("/{decision_id}/reject")
def reject_decision(decision_id: str, body: dict = {}, user: dict = Depends(get_current_user), db=Depends(get_db)):
    return _decide(decision_id, user, db, "rejected", body.get("rationale", ""))


def _decide(decision_id: str, user: dict, db, status: str, rationale: str) -> dict:
    decision = db["decisions"].find_one({"_id": _oid(decision_id), "user_id": user["_id"]})
    if not decision:
        raise HTTPException(status_code=404, detail="Decision not found.")
    if decision.get("status") != "pending_approval":
        raise HTTPException(status_code=409, detail="Decision is already resolved.")
    db["decisions"].update_one(
        {"_id": decision["_id"]},
        {"$set": {"status": status, "resolution_note": rationale, "resolved_at": datetime.now(timezone.utc)}},
    )
    return {"success": True, "data": {"id": str(decision["_id"]), "status": status}}


class OutcomeRequest(BaseModel):
    actuals: dict[str, float]


@decisions_router.post("/{decision_id}/outcome")
def record_outcome(decision_id: str, body: OutcomeRequest, user: dict = Depends(get_current_user), db=Depends(get_db)):
    decision = db["decisions"].find_one({"_id": _oid(decision_id), "user_id": user["_id"]})
    if not decision:
        raise HTTPException(status_code=404, detail="Decision not found.")
    predicted = decision.get("predicted") or {}
    errors = {}
    for metric, actual in body.actuals.items():
        expected = predicted.get(metric)
        if expected is None:
            continue
        errors[metric] = {
            "predicted": expected,
            "actual": actual,
            "absolute_error": round(abs(float(actual) - float(expected)), 2),
            "relative_error_pct": round(abs(float(actual) - float(expected)) / abs(float(expected)) * 100, 2) if expected else None,
        }
    doc = {
        "decision_id": decision["_id"],
        "user_id": user["_id"],
        "actuals": body.actuals,
        "predicted_snapshot": predicted,
        "errors": errors,
        "recorded_at": datetime.now(timezone.utc),
    }
    result = db["outcomes"].insert_one(doc)
    db["decisions"].update_one({"_id": decision["_id"]}, {"$set": {"status": "executed", "outcome_id": str(result.inserted_id)}})
    return {"success": True, "data": {"outcome_id": str(result.inserted_id), "errors": errors}}


def _decision_public(decision: dict) -> dict:
    return {
        "id": str(decision["_id"]),
        "dataset_id": str(decision.get("dataset_id")),
        "strategy_name": decision.get("strategy_name"),
        "rationale": decision.get("rationale"),
        "owner": decision.get("owner"),
        "deadline": decision.get("deadline"),
        "status": decision.get("status"),
        "predicted": decision.get("predicted"),
        "created_at": decision.get("created_at").isoformat() if decision.get("created_at") else None,
        "resolved_at": decision.get("resolved_at").isoformat() if decision.get("resolved_at") else None,
    }


# --------------------------------------------------------------------------- #
# AI Workspace
# --------------------------------------------------------------------------- #
class ChatRequest(BaseModel):
    message: str
    dataset_id: str


@ai_router.post("/chat")
@limiter.limit("20/minute")
async def chat(
    request: Request,
    body: ChatRequest,
    user: dict = Depends(get_current_user),
    db=Depends(get_db),
):
    ds = _own_dataset(db, body.dataset_id, user)
    history = list(db["chat_messages"].find(
        {"user_id": user["_id"], "dataset_id": ds["_id"]}
    ).sort("created_at", -1).limit(10))
    history = [{"role": h["role"], "content": h["content"]} for h in reversed(history)]
    try:
        answer = await ask_nemotron(body.message, ds.get("analysis"), history)
    except AIUnavailable as exc:
        logger.warning("AI unavailable: %s", exc)
        raise HTTPException(status_code=502, detail="AI service unavailable. Please try again.") from None
    now = datetime.now(timezone.utc)
    db["chat_messages"].insert_many([
        {"user_id": user["_id"], "dataset_id": ds["_id"], "role": "user", "content": body.message, "created_at": now},
        {"user_id": user["_id"], "dataset_id": ds["_id"], "role": "assistant", "content": answer, "created_at": now},
    ])
    return {"success": True, "data": {"response": answer}}


@ai_router.get("/history/{dataset_id}")
def chat_history(dataset_id: str, user: dict = Depends(get_current_user), db=Depends(get_db)):
    ds = _own_dataset(db, dataset_id, user)
    msgs = list(db["chat_messages"].find({"user_id": user["_id"], "dataset_id": ds["_id"]}).sort("created_at", -1).limit(50))
    return {"success": True, "data": [{"role": m["role"], "content": m["content"]} for m in reversed(msgs)]}


@ai_router.delete("/history/{dataset_id}")
def clear_history(dataset_id: str, user: dict = Depends(get_current_user), db=Depends(get_db)):
    ds = _own_dataset(db, dataset_id, user)
    db["chat_messages"].delete_many({"user_id": user["_id"], "dataset_id": ds["_id"]})
    return {"success": True, "data": None}


# --------------------------------------------------------------------------- #
# Reports
# --------------------------------------------------------------------------- #
class ReportRequest(BaseModel):
    dataset_id: str
    report_type: str


@datasets_router.get("/{dataset_id}/reports/{report_type}")
def get_report(dataset_id: str, report_type: str, user: dict = Depends(get_current_user), db=Depends(get_db)):
    if report_type not in {"executive", "risk", "growth", "board"}:
        raise HTTPException(status_code=404, detail="Report type not found.")
    ds = _own_dataset(db, dataset_id, user)
    analysis = ds.get("analysis", {})
    sections = {
        "executive": ["health", "kpis", "insights", "recommendations"],
        "risk": ["risk", "anomalies", "forecast"],
        "growth": ["kpis", "insights", "forecast"],
        "board": ["health", "risk", "recommendations", "root_cause"],
    }[report_type]
    payload = {"dataset_id": str(ds["_id"]), "report_type": report_type,
              "generated_at": datetime.now(timezone.utc).isoformat(),
              "sections": {k: analysis.get(k) for k in sections}}
    return {"success": True, "data": payload}


@datasets_router.get("/{dataset_id}/reports/executive/pdf")
def download_pdf(dataset_id: str, user: dict = Depends(get_current_user), db=Depends(get_db)):
    from backend.services.report import build_executive_pdf

    ds = _own_dataset(db, dataset_id, user)
    pdf_bytes = build_executive_pdf(ds.get("analysis", {}), str(ds["_id"]))
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="stratiq-executive-{dataset_id}.pdf"'},
    )


# Include routers in main.
__all__ = [
    "auth_router", "datasets_router", "decisions_router", "ai_router",
]
