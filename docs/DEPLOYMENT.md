# Deployment

STRATIQ deploys as two separate Render services:

- **API** — Python/FastAPI, persistent disk for uploads, `/health/ready` check.
- **Web** — static Vite build served from `frontend/dist`.

The API does not serve the frontend in production; the static site calls the
API origin directly. CORS must include the exact web origin.

## 1. Provision MongoDB

Use an Atlas cluster and create a database user. In **Network Access**, allow
the API's egress IPs. Render may use shared/dynamic egress, so either:

- add the current Render egress ranges (preferred), or
- temporarily use `0.0.0.0/0` with a strong DB user and TLS, then tighten when
  static egress IPs are available.

Do not commit the connection string. Use Render environment secrets.

## 2. Deploy with the blueprint

```bash
render.yaml          # review first
# Connect the repo in Render and apply the Blueprint, or create the two
# services manually with the same settings below.
```

Set these as **secrets / sync: false** values:

- `MONGODB_URI`
- `SECRET_KEY` (long random; never reuse a dev value)
- `NIM_API_KEY`
- `ALLOWED_ORIGINS` — exact web origin, e.g.
  `https://stratiq-web.onrender.com`
- `VITE_API_URL` — exact API URL, e.g. `https://stratiq-api.onrender.com`
  (build-time value for the static site)

The blueprint sets `APP_ENV=production`, `DEBUG=false`,
`UPLOAD_DIR=/var/data/uploads`, and a 1 GB disk mounted at `/var/data`.

### Persistent uploads

The API writes to `/var/data/uploads` on the mounted disk. Render disks are
available on paid plans; if you use a free/card-limited web service, put the
API on a plan with a disk or move uploads to S3-compatible object storage and
change `UPLOAD_DIR`/the storage adapter accordingly.

Retention/cleanup:

```bash
# dry run
python -m scripts.cleanup_uploads --days 30

# apply
python -m scripts.cleanup_uploads --days 30 --apply
```

Schedule the apply command daily. Analysis results remain in MongoDB; this
deletes only original upload files that are unreferenced or older than the
retention window.

## 3. Build/check

```bash
pip install -r backend/requirements.txt
pytest -q
cd frontend && npm ci && npm test && npm run build
```

The frontend `postbuild` copies `dist/index.html` to `dist/404.html` so deep
routes such as `/dashboard` return the app shell. If your static host does not
serve `404.html` for unknown routes, enable SPA rewrite/`/* -> /index.html`.

## 4. Security behavior

- Rate limiting: register 5/min, login 10/min, upload 10/min, chat 20/min;
  300/hour default, in-memory per process. For multiple API workers/instances,
  configure a shared Redis `storage_uri`; the current blueprint runs a single
  API worker.
- Security headers: `nosniff`, `DENY` framing, referrer/permissions policies,
  HSTS and a restrictive CSP in production.
- `/docs`, `/redoc`, and `/openapi.json` are disabled when `APP_ENV=production`.
- Uploads are capped by `MAX_UPLOAD_MB` and dataset row/column/cell limits.
- JWT is still stored in browser `localStorage`; treat XSS as a high-severity
  issue. Consider HttpOnly cookies/CSP review before a broad public launch.

## 5. Email verification decision

**Required for public signup.** The current staging/internal deployment keeps
`EMAIL_VERIFICATION_REQUIRED=false` because no verified email provider is
configured. Do not open self-signup to the public until verification is
enabled and tested with the chosen provider (SMTP/Resend/other). If you need
public signup before that, use an invite/allowlist instead.

## 6. Monitoring and backups

- Monitor `/health/live` (process) and `/health/ready` (MongoDB); alert on
  repeated 503/5xx, high latency, upload failures, and NIM/chat errors.
- Use Atlas automated backups + point-in-time recovery. Test a restore.
- Optional offline copy with MongoDB Database Tools:
  `python -m scripts.backup_mongo`.
- Keep cleanup/log retention documented; delete old backups per policy.
- Before public launch: run the full test/build, deploy to staging, exercise
  login/upload/PDF/chat with a real account, verify CORS/CSP/404 routes, and
  confirm backups/restore and cleanup jobs.