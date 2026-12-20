"""Delete unreferenced/expired uploads from the persistent volume.

Run daily (or manually):
    python -m scripts.cleanup_uploads --days 30 --apply

Default is dry-run. Analysis results live in MongoDB, so original files can
expire after the retention window.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from backend.core import init_db, settings
from pymongo import MongoClient


def main() -> int:
    parser = argparse.ArgumentParser(description="Clean STRATIQ upload storage.")
    parser.add_argument("--days", type=int, default=30, help="Retain referenced files for this many days.")
    parser.add_argument("--apply", action="store_true", help="Actually delete files (default: dry run).")
    args = parser.parse_args()

    root = Path(settings.upload_dir)
    if not root.exists():
        print(f"Upload directory does not exist: {root}")
        return 0

    init_db(settings.mongodb_uri, settings.db_name)
    client = MongoClient(settings.mongodb_uri)
    try:
        referenced = {
            doc.get("storage_key")
            for doc in client[settings.db_name]["datasets"].find({}, {"storage_key": 1})
            if doc.get("storage_key")
        }
        cutoff = time.time() - args.days * 86400
        candidates = []
        for path in root.iterdir():
            if not path.is_file():
                continue
            if path.name not in referenced or path.stat().st_mtime < cutoff:
                candidates.append(path)

        print(f"{len(candidates)} file(s) eligible for cleanup (retention {args.days} days).")
        if not args.apply:
            print("Dry run. Re-run with --apply to delete.")
            return 0

        for path in candidates:
            try:
                path.unlink()
                print(f"deleted {path}")
            except OSError as exc:
                print(f"failed {path}: {exc}")
        return 0
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())