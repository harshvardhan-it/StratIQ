# Operations runbook

## Health

- `/health` — process liveness, no DB dependency.
- `/health/live` — process liveness.
- `/health/ready` — MongoDB ping; returns 503 when the DB is unavailable.

Alerting: check `/health/ready` every 1–5 minutes. Alert on 503 for 2+
checks, 5xx rate, p95 latency, upload failures, and AI/NIM errors.

## Backups / restore

Primary: Atlas automated backups and point-in-time recovery; test a restore
before public launch.

Optional local/offline dump (requires MongoDB Database Tools):

```bash
export MONGODB_URI="mongodb+srv://..."
python -m scripts.backup_mongo
```

Restore with `mongorestore --uri <URI> <backup>/neurosync` after stopping writes
or against a separate database. Verify counts/checksums and application login
after restore.

## Upload retention

Original files live on the API disk at `/var/data/uploads` (or `UPLOAD_DIR`).
Analysis/chat data is in MongoDB.

```bash
python -m scripts.cleanup_uploads --days 30          # dry run
python -m scripts.cleanup_uploads --days 30 --apply  # delete
```

Unreferenced files are removed immediately; referenced files are removed after
the retention age. Schedule daily. If disk usage grows, lower retention or move
to object storage.

## Rate limits / multi-worker

Limits are in-memory per API process. The blueprint runs one API worker. If you
scale horizontally or add workers, configure a shared Redis limiter
(`storage_uri`) or accept that limits multiply by worker count.

## Email verification

Public signup requires email verification. `EMAIL_VERIFICATION_REQUIRED=false`
is for internal/staging use only; enable it only after a provider is configured
and the flow is tested. Otherwise use invites/allowlisting.

## Logs

Retain application logs per platform policy. Log authentication failures,
upload rejections, rate-limit events, and 5xx responses; do not log secrets or
full JWTs.