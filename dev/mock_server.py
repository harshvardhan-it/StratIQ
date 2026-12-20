"""DEV-ONLY harness: serves the API with an in-memory Mongo (mongomock).

Not for deployment. Use this to exercise the UI when no MongoDB Atlas URI
is configured yet; it verifies the full stack except the real database wire.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import uvicorn
import mongomock

from backend.main import app
from backend.core import get_db

_mock_db = mongomock.MongoClient()["neurosync"]
app.dependency_overrides[get_db] = lambda: _mock_db

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
