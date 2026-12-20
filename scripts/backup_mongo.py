"""Optional mongodump wrapper for STRATIQ MongoDB backups.

Atlas-managed automated backups / point-in-time recovery are the primary
backup strategy for production. This wrapper is useful for a local/offline
copy when MongoDB Database Tools are installed.

Example:
    export MONGODB_URI="mongodb+srv://..."
    python -m scripts.backup_mongo
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def main() -> int:
    if shutil.which("mongodump") is None:
        print("mongodump not found. Install MongoDB Database Tools or use Atlas backups/PITR.")
        return 2

    out = Path("backups") / f"stratiq-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "mongodump",
        "--uri",
        os.environ["MONGODB_URI"],
        "--db",
        os.environ.get("DB_NAME", "neurosync"),
        "--out",
        str(out),
    ]
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True)
    print(f"Backup written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())