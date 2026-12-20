"""Dataset ingestion: storage, validation limits, analysis persistence."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import HTTPException, UploadFile
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from backend.core import settings
from backend.engines import analyze_dataframe

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {"csv", "xlsx"}


def upload_root() -> Path:
    root = Path(settings.upload_dir)
    root.mkdir(parents=True, exist_ok=True)
    return root


def _safe_name(extension: str) -> str:
    return f"{uuid.uuid4().hex}.{extension}"


def _json_safe(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, float):
        import math

        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        try:
            return _json_safe(value.item())
        except Exception:
            return str(value)
    if hasattr(value, "isoformat"):
        try:
            return value.isoformat()
        except Exception:
            return str(value)
    return value


async def save_and_analyze(file: UploadFile, user: dict, db) -> dict[str, Any]:
    original = (file.filename or "dataset").split("/")[-1].split("\\")[-1]
    extension = original.lower().rsplit(".", 1)[-1] if "." in original else ""
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Only CSV and XLSX files are supported.")

    max_bytes = settings.max_upload_mb * 1024 * 1024
    contents = await file.read(max_bytes + 1)
    if len(contents) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File must be {settings.max_upload_mb} MB or smaller.")

    stored_name = _safe_name(extension)
    path = upload_root() / stored_name
    path.write_bytes(contents)

    try:
        if extension == "csv":
            df = pd.read_csv(path)
        else:
            df = pd.read_excel(path)
        if df.empty:
            raise HTTPException(status_code=400, detail="Dataset is empty.")
        if len(df.columns) == 0:
            raise HTTPException(status_code=400, detail="Dataset contains no columns.")
        if len(df) > settings.max_rows:
            raise HTTPException(status_code=413, detail=f"Dataset exceeds the {settings.max_rows:,} row limit.")
        if len(df.columns) > settings.max_columns:
            raise HTTPException(status_code=413, detail=f"Dataset exceeds the {settings.max_columns} column limit.")
        if len(df) * len(df.columns) > settings.max_cells:
            raise HTTPException(status_code=413, detail="Dataset is too large to process safely.")

        analysis = _json_safe(analyze_dataframe(df))
        now = datetime.now(timezone.utc)
        doc = {
            "user_id": user["_id"],
            "filename_original": original,
            "storage_key": stored_name,
            "file_type": extension,
            "rows": int(len(df)),
            "columns": int(len(df.columns)),
            "status": "completed",
            "analysis": analysis,
            "uploaded_at": now,
        }
        result = db["datasets"].insert_one(doc)
        return {"id": str(result.inserted_id), "dataset": doc}
    except HTTPException:
        path.unlink(missing_ok=True)
        raise
    except PyMongoError:
        path.unlink(missing_ok=True)
        raise
    except Exception:
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Invalid or corrupted dataset.") from None
