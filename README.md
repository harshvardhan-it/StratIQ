# STRATIQ

![STRATIQ logo](frontend/public/stratiq-logo.png)

![STRATIQ dashboard banner](docs/assets/readme-banner.png)

**Think Beyond Data.**

**AI-Powered Business Decision Intelligence Platform** — turns raw business data into explainable insights, risk, forecasts, scenarios, and governed decisions.

This is a from-scratch rebuild (v4) developed locally; deployment notes are in `docs/DEPLOYMENT.md`.

## What it does

1. **Upload** a CSV/XLSX (up to 10 MB, 250k rows, 200 columns).
2. **Diagnosis** — validation, KPIs, insights, anomaly detection (robust z-score/MAD), explainable risk score, linear-trend forecast, root-cause candidates (correlation, explicitly not causation), recommendations.
3. **Scenario Lab** — compare up to 8 strategies with deterministic best/base/worst math (hypothetical, not forecasts).
4. **DecisionLoop** — transparent weighted evaluation (45% financial impact, 30% risk, 25% feasibility), decision records with rationale/owner/deadline, human approval, and outcome tracking (predicted vs actual, error).
5. **AI Workspace** — dataset-aware chat via NVIDIA Nemotron 3 Ultra (NVIDIA NIM), using only structured engine output as context.

The LLM never computes metrics and never invents values; deterministic engines own every number.

## Stack

- Frontend: React 19 + Vite (plain CSS design system: matte black, burgundy, gold)
- Backend: Python 3.12 + FastAPI
- Database: MongoDB Atlas (PyMongo)
- AI: NVIDIA Nemotron 3 Ultra via NVIDIA NIM (OpenAI-compatible)
- Reports: PDF via ReportLab
- Tests: pytest + mongomock

## Quick start (local)

Backend:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r backend/requirements.txt
copy .env.example .env   # then fill MONGODB_URI and SECRET_KEY
uvicorn backend.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev   # http://localhost:5173
```

Open http://localhost:5173, register, and upload `tests/fixtures/sample_business.csv`.

Without a MongoDB instance, the dev harness serves the API with an in-memory Mongo:

```bash
MONGODB_URI=mongodb://localhost:27017 SECRET_KEY=dev-secret-key-1234567890abcdef .venv\Scripts\python.exe dev/mock_server.py
```

## Environment variables

| Variable | Purpose |
| --- | --- |
| `MONGODB_URI` | MongoDB Atlas connection string (required) |
| `SECRET_KEY` | JWT signing key (set a real value in production) |
| `NIM_API_KEY` | NVIDIA NIM API key (empty = AI workspace returns 502) |
| `NIM_MODEL` | Nemotron model identifier for your NIM catalog |
| `NIM_BASE_URL` | OpenAI-compatible NIM endpoint |
| `ALLOWED_ORIGINS` | Comma-separated CORS origins |
| `MAX_UPLOAD_MB`, `MAX_ROWS`, `MAX_COLUMNS`, `MAX_CELLS` | Upload limits |

## API (selected)

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/auth/register`, `/auth/login` | JWT auth |
| POST | `/datasets/upload` | Upload + analyze |
| GET | `/datasets/{id}/dashboard` | Diagnosis aggregate |
| POST | `/datasets/{id}/decisions/evaluate` | Rank strategies |
| POST | `/datasets/{id}/decisions` | Create decision (pending approval) |
| POST | `/decisions/{id}/approve`, `/reject` | Governance |
| POST | `/decisions/{id}/outcome` | Record actuals vs predicted |
| POST | `/datasets/{id}/scenarios` | Scenario Lab run |
| POST | `/ai/chat` | Nemotron answer |
| GET | `/datasets/{id}/reports/executive/pdf` | PDF report |

All dataset/AI routes require a Bearer JWT and enforce per-user ownership.

## Tests

```bash
MONGODB_URI=mongodb://x SECRET_KEY=test .venv\Scripts\python.exe -m pytest tests -q
```

Coverage includes: auth, upload/validation, ownership isolation (404 for another user's data), scenario determinism/bounds, decision lifecycle (approve/reject/outcome), PDF validity, chat mocking, provider failure (502, no leakage), and engine unit tests.

## Status / limitations

- Verified locally: 24 automated tests pass; browser E2E verified upload → dashboard → evaluation → scenarios → workspace (AI unavailable until a NIM key is set).
- Not verified here: real MongoDB Atlas wire (needs `MONGODB_URI`) and live Nemotron calls (needs `NIM_API_KEY`).
- `dev/mock_server.py` is dev-only (in-memory Mongo) and must not be deployed.
- Uploaded files are stored on local disk; production should move them to object storage.
- No deployment or GitHub push has been performed. Both require your explicit approval after the 100% checklist.

## React Bits note

`reactbits.dev` was evaluated. Its free catalog does not expose component source without Pro, so the circular carousel in the UI is an in-house implementation rather than a copied component. No paid services are used.
