"""STRATIQ core configuration, database access, security and schemas."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Any

import bcrypt
from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from jwt import encode as jwt_encode, decode as jwt_decode
from jwt.exceptions import PyJWTError
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent


# --------------------------------------------------------------------------- #
# Settings
# --------------------------------------------------------------------------- #
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = "development"
    debug: bool = False

    mongodb_uri: str
    db_name: str = "neurosync"

    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    nim_api_key: str = ""
    nim_base_url: str = "https://integrate.api.nvidia.com/v1"
    nim_model: str = "nvidia/nemotron-3-ultra"
    nim_timeout_seconds: int = 60

    max_upload_mb: int = 10
    max_rows: int = 250_000
    max_columns: int = 200
    max_cells: int = 5_000_000
    ai_max_message_length: int = 4000
    upload_dir: str = "uploads"
    email_verification_required: bool = False

    allowed_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _parse_origins(cls, value: Any) -> Any:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    def validate_runtime(self) -> None:
        if self.app_env.lower() == "production":
            if not self.secret_key or self.secret_key == "change-me":
                raise RuntimeError("SECRET_KEY must be set to a real value in production.")
            if "localhost" in self.mongodb_uri:
                raise RuntimeError("A MongoDB Atlas URI is required in production.")


settings = Settings()
settings.validate_runtime()


# --------------------------------------------------------------------------- #
# MongoDB
# --------------------------------------------------------------------------- #
from pymongo import MongoClient  # noqa: E402

_client: MongoClient | None = None
_db = None


def init_db(uri: str, db_name: str) -> None:
    global _client, _db
    _client = MongoClient(uri, serverSelectionTimeoutMS=5000)
    _db = _client[db_name]


def get_db():
    if _db is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database not initialized.",
        )
    return _db


def close_db() -> None:
    global _client, _db
    if _client is not None:
        _client.close()
    _client = None
    _db = None


def ping_db() -> bool:
    try:
        _client.admin.command("ping")
        return True
    except Exception:
        return False


# --------------------------------------------------------------------------- #
# Security
# --------------------------------------------------------------------------- #
bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def create_access_token(email: str) -> str:
    payload = {"sub": email, "iat": datetime.now(timezone.utc)}
    payload["exp"] = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_expire_minutes
    )
    return jwt_encode(payload, settings.secret_key, algorithm=settings.algorithm)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db=Depends(get_db),
):
    if credentials is None:
        raise HTTPException(status_code=401, detail="Authentication required.")
    try:
        payload = jwt_decode(
            credentials.credentials, settings.secret_key, algorithms=[settings.algorithm]
        )
    except PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    email = payload.get("sub")
    if not email:
        raise HTTPException(status_code=401, detail="Invalid token payload.")

    user = db["users"].find_one({"email": email})
    if not user:
        raise HTTPException(status_code=401, detail="User no longer exists.")
    return user


# --------------------------------------------------------------------------- #
# Pydantic schemas
# --------------------------------------------------------------------------- #
class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str
    password: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    dataset_id: str


class StrategyIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    # Assumptions are explicit, never inferred by the model.
    expense_reduction_pct: float = Field(default=0.0, ge=-50, le=90)
    price_change_pct: float = Field(default=0.0, ge=-50, le=100)
    volume_change_pct: float = Field(default=0.0, ge=-90, le=200)
    fixed_cost_change_pct: float = Field(default=0.0, ge=-50, le=200)


class ScenarioCreateRequest(BaseModel):
    dataset_id: str
    strategies: list[StrategyIn] = Field(min_length=1, max_length=8)


class DecisionCreateRequest(BaseModel):
    dataset_id: str
    scenario_id: str | None = None
    strategy_name: str | None = None
    rationale: str = Field(min_length=10, max_length=2000)
    owner: str = Field(min_length=2, max_length=120)
    deadline: str | None = None


class OutcomeRequest(BaseModel):
    actuals: dict[str, float] = Field(min_length=1)


class DecisionStatusRequest(BaseModel):
    rationale: str = Field(default="", max_length=2000)
