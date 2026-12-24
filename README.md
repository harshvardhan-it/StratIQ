# STRATIQ

<p align="center">
  <img src="docs/assets/readme-banner.png" alt="STRATIQ — Think Beyond Data" width="100%" />
</p>

<h3 align="center">Think Beyond Data.</h3>

<p align="center">
  <strong>Turn business data into explainable insights, evaluated strategies, and accountable decisions.</strong>
</p>

<p align="center">
  <a href="https://stratiq-web-uska.onrender.com"><strong>Launch STRATIQ</strong></a>
  &nbsp;·&nbsp;
  <a href="https://github.com/harshvardhan-it/StratIQ">Source Code</a>
</p>

**Instagram project post:** [View on Instagram](https://www.instagram.com/p/DhKANb9A96a/)

---

## Overview

**STRATIQ is an AI-powered Business Decision Intelligence platform** that helps teams move from understanding business performance to evaluating what they should do next.

Traditional analytics tools are effective at showing what happened. STRATIQ brings multiple layers of analysis together to help answer:

- What is happening in the business?
- Which metrics or patterns need attention?
- Where might risk be emerging?
- How could different strategies affect business outcomes?
- Which option should be considered, who owns the decision, and how did it perform?

Upload a business dataset and STRATIQ builds an evidence-backed analysis, lets you compare hypothetical strategies, and supports a governed decision workflow.

> **Core principle:** deterministic analytics own the numbers; AI explains the evidence. The language model does not calculate KPIs, manufacture forecasts, or override analytical results.

## Live application

**[Open STRATIQ](https://stratiq-web-uska.onrender.com)**

The application is deployed on Render. Availability of individual features depends on the deployment's database, storage, and NVIDIA NIM configuration. See [Deployment and known limitations](#deployment-and-known-limitations) before treating the hosted instance as a production service.

## Product workflow

~~~mermaid
flowchart TD
    A[Upload CSV / XLSX] --> B[Validate and prepare dataset]
    B --> C[Deterministic analysis pipeline]
    C --> D[KPIs and business insights]
    C --> E[Anomaly detection and risk]
    C --> F[Forecast and root-cause candidates]
    D --> G[Executive diagnosis]
    E --> G
    F --> G
    G --> H[Scenario Lab]
    H --> I[Decision evaluation]
    I --> J[Human approval]
    J --> K[Outcome tracking]
    G --> L[AI Workspace]
    L --> M[Executive PDF report]
~~~

## What STRATIQ does

### 1. Dataset ingestion and validation

- Accepts CSV and Excel (.xlsx) datasets.
- Enforces configurable upload, row, column, and cell limits.
- Inspects missing values, empty columns, duplicate rows, and unparseable dates.
- Prepares a working copy for analysis while preserving the original uploaded file.
- Uses median imputation for missing numeric values and mode-based filling for categorical values.

Default limits:

| Constraint | Default |
| --- | ---: |
| File size | 10 MB |
| Rows | 250,000 |
| Columns | 200 |
| Cells | 5,000,000 |

These limits are configurable through environment variables.

### 2. Business intelligence engine

STRATIQ derives business metrics and evidence-backed insights from the uploaded dataset.

- **KPI analysis:** sums, averages, minimums, maximums, latest values, and changes for numeric columns.
- **Business metrics:** revenue, expenses, derived profit, and profit margin when the required columns are available.
- **Trend insights:** identifies changes across time when a usable date/period column exists.
- **Category comparisons:** highlights high- and low-performing categories where suitable columns are present.
- **Data-quality insights:** makes missing or problematic data visible instead of silently ignoring it.

### 3. Anomaly detection and risk assessment

- Detects unusual numeric observations using robust statistics (median absolute deviation / robust z-scores).
- Produces an explainable risk score from weighted components:
  - Anomaly severity — 40%
  - Forecast risk — 30%
  - Margin trend — 20%
  - Data quality — 10%
- Classifies the resulting score into Low, Medium, or High risk bands.

Risk scores are analytical indicators based on the configured model; they are not guarantees of future business outcomes.

### 4. Forecasting and root-cause candidates

- Generates trend-based forecasts when the dataset contains sufficient usable time-series data.
- Surfaces candidate contributors using statistical relationships such as correlation.
- Keeps correlation distinct from causation: a relationship between two metrics does not prove that one caused the other.
- Reports when the available data is insufficient for a meaningful forecast or analysis.

### 5. Scenario Lab

Explore up to **8 strategies per scenario run** using explicit assumptions such as:

- Expense reduction
- Price change
- Sales-volume change
- Fixed-cost change

STRATIQ calculates bounded best-, base-, and worst-case outcomes using deterministic scenario logic. These are **hypothetical simulations**, not predictions or guarantees.

### 6. Decision evaluation and governance

STRATIQ adds an accountability layer between analysis and action.

- Compares strategy options using transparent weighted evaluation:
  - Financial impact — 45%
  - Risk — 30%
  - Feasibility — 25%
- Creates decision records with rationale, owner, and optional deadline.
- Supports a human approval or rejection step.
- Tracks outcomes against predicted values so teams can review decision performance.

STRATIQ supports decision-making; it does not autonomously execute business actions.

### 7. AI Workspace

The AI Workspace uses **NVIDIA Nemotron through NVIDIA NIM** to explain the structured analysis in conversational form.

The assistant is instructed to:

- Use only the supplied analytical context.
- Distinguish observed data, forecasts, and hypothetical scenarios.
- Explain findings through observation, business meaning, impact, and recommended action.
- State when the available evidence does not answer a question.
- Avoid presenting correlation as proven causation.

An NVIDIA NIM API key is required for live AI responses. Core deterministic analysis does not depend on the language model.

### 8. Executive PDF reports

Generate an executive PDF report from the available dataset analysis for sharing and review.

---

## Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | React 19, Vite, React Router |
| Backend | Python 3.12, FastAPI |
| Data processing | Pandas, NumPy, scikit-learn |
| Database | MongoDB Atlas, PyMongo |
| Authentication | JWT, bcrypt |
| AI inference | NVIDIA Nemotron via NVIDIA NIM (OpenAI-compatible API) |
| PDF generation | ReportLab |
| Backend testing | pytest, mongomock |
| Frontend testing | Vitest, Testing Library |
| Deployment | Render (API service + static frontend) |

## Architecture

~~~text
┌──────────────────────────────────────────────┐
│                 React Frontend               │
│  Dashboard · Scenario Lab · Decisions · AI   │
└──────────────────────┬───────────────────────┘
                       │ HTTPS / JSON
                       ▼
┌──────────────────────────────────────────────┐
│                 FastAPI Backend              │
│                                              │
│  Authentication · Dataset API · Reports      │
│  Scenario API · Decision Workflow · AI API   │
└──────────────┬───────────────────┬───────────┘
               │                   │
               ▼                   ▼
┌────────────────────────┐  ┌──────────────────┐
│ Deterministic Analytics│  │ NVIDIA NIM       │
│                        │  │ Nemotron         │
│ Validation             │  │                  │
│ KPIs and Insights      │  │ Explains only    │
│ Anomalies and Risk     │  │ structured       │
│ Forecast and Scenarios│  │ analysis context │
│ Decision Evaluation    │  └──────────────────┘
└────────────┬───────────┘
             │
             ▼
┌──────────────────────────────────────────────┐
│                  MongoDB                     │
│ Users · Datasets · Scenarios · Decisions     │
│ Evaluations · Conversation/analysis records  │
└──────────────────────────────────────────────┘
~~~

**Trust boundary:** analytical calculations and scenario evaluation are performed by application code. The AI provider receives a bounded, structured summary for explanation; it is not the source of numerical truth.

## Getting started

### Prerequisites

- Python 3.12
- Node.js and npm
- A MongoDB instance (local MongoDB or MongoDB Atlas)
- NVIDIA NIM API key (optional; required only for live AI chat)

### 1. Clone the repository

~~~bash
git clone https://github.com/harshvardhan-it/StratIQ.git
cd StratIQ
~~~

### 2. Configure the backend

Create and activate a virtual environment.

**Windows PowerShell:**

~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
Copy-Item .env.example .env
~~~

**macOS / Linux:**

~~~bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cp .env.example .env
~~~

Update .env with your MongoDB connection string and a strong local secret:

~~~env
APP_ENV=development
DEBUG=false

MONGODB_URI=mongodb://localhost:27017
DB_NAME=neurosync

SECRET_KEY=replace-with-a-long-random-secret

NIM_API_KEY=
NIM_BASE_URL=https://integrate.api.nvidia.com/v1
NIM_MODEL=qwen/qwen4-35b-a3b

ALLOWED_ORIGINS=http://localhost:5173
UPLOAD_DIR=uploads
~~~

Keep secrets out of source control. Use a unique, securely generated SECRET_KEY for every deployed environment.

### 3. Start the backend

From the repository root:

~~~bash
uvicorn backend.main:app --reload --port 8000
~~~

The API will be available at http://localhost:8000.

### 4. Start the frontend

Open a second terminal:

~~~bash
cd frontend
npm install
npm run dev
~~~

Open **http://localhost:5173**.

Register an account and upload a CSV or XLSX dataset to begin exploring the analysis workflow.

## Environment variables

| Variable | Purpose |
| --- | --- |
| APP_ENV | Runtime environment; use production for deployment. |
| DEBUG | Enables/disables debug mode. |
| MONGODB_URI | MongoDB connection URI. |
| DB_NAME | MongoDB database name. |
| SECRET_KEY | JWT signing secret. Must be strong and private. |
| ALGORITHM | JWT signing algorithm (default: HS256). |
| ACCESS_TOKEN_EXPIRE_MINUTES | JWT lifetime in minutes. |
| NIM_API_KEY | NVIDIA NIM API key; optional for non-AI analysis. |
| NIM_BASE_URL | OpenAI-compatible NVIDIA NIM endpoint. |
| NIM_MODEL | Model identifier available to your NIM account. |
| NIM_TIMEOUT_SECONDS | AI request timeout. |
| ALLOWED_ORIGINS | Comma-separated allowed frontend origins. |
| UPLOAD_DIR | Directory used to store uploaded source files. |
| MAX_UPLOAD_MB | Maximum upload size in MB. |
| MAX_ROWS | Maximum accepted dataset rows. |
| MAX_COLUMNS | Maximum accepted dataset columns. |
| MAX_CELLS | Maximum accepted dataset cells. |
| AI_MAX_MESSAGE_LENGTH | Maximum AI chat message length. |
| EMAIL_VERIFICATION_REQUIRED | Whether signup requires email verification. |

See [.env.example](.env.example) for the complete configuration template.

## API overview

The backend exposes FastAPI endpoints for authentication, datasets, scenario simulation, decision governance, AI chat, and PDF reports.

| Method | Endpoint | Description |
| --- | --- | --- |
| POST | /auth/register | Register an account |
| POST | /auth/login | Authenticate and receive a JWT |
| GET | /auth/me | Get the authenticated user |
| POST | /datasets/upload | Upload and analyze a dataset |
| GET | /datasets/ | List the current user's datasets |
| GET | /datasets/{dataset_id}/dashboard | Retrieve dataset analysis and dashboard data |
| POST | /datasets/{dataset_id}/scenarios | Run scenario simulations |
| POST | /datasets/{dataset_id}/decisions/evaluate | Evaluate strategy options |
| POST | /datasets/{dataset_id}/decisions | Create a pending decision |
| POST | /decisions/{decision_id}/approve | Approve a decision |
| POST | /decisions/{decision_id}/reject | Reject a decision |
| POST | /ai/chat | Ask the AI Workspace a question |
| GET | /datasets/{dataset_id}/reports/executive/pdf | Generate an executive PDF report |

Protected routes require:

~~~http
Authorization: Bearer <your-jwt>
~~~

Dataset and decision access is scoped to the authenticated user. For the complete request/response contract, inspect the backend routers and schemas in the source code.

## Running tests

Run backend tests from the repository root:

~~~bash
MONGODB_URI=mongodb://localhost:27017 SECRET_KEY=test-secret pytest -q
~~~

On Windows PowerShell:

~~~powershell
$env:MONGODB_URI = "mongodb://localhost:27017"
$env:SECRET_KEY = "test-secret"
python -m pytest -q
~~~

Run frontend tests and create a production build:

~~~bash
cd frontend
npm ci
npm test
npm run build
~~~

## Deployment and known limitations

STRATIQ is configured for a two-service Render deployment:

- **API:** FastAPI web service.
- **Frontend:** static Vite build.

Deployment configuration is maintained in [render.yaml](render.yaml). For setup, environment variables, health checks, storage, and operational guidance, see:

- [Deployment guide](docs/DEPLOYMENT.md)
- [Operations runbook](docs/OPERATIONS.md)

Important deployment considerations:

1. **MongoDB is required.** Configure a production MongoDB URI in Render before using authenticated application features.
2. **AI chat needs NVIDIA NIM credentials.** Without NIM_API_KEY, AI requests are unavailable; deterministic analysis remains separate.
3. **Uploads need persistent storage.** The current Render blueprint uses /tmp/uploads, which is ephemeral. Uploaded source files can be lost when the service restarts or redeploys. Configure a persistent disk or object storage before relying on long-term file retention.
4. **Email verification is not configured in the current staging blueprint.** Self-registration is not ready for unrestricted public launch until a verified email provider and verification flow are configured and tested. Use an invite/allowlist strategy if needed.
5. **Rate limiting is in-memory.** A shared limiter store such as Redis is needed for consistent limits across multiple API instances or workers.
6. **JWT storage:** the frontend currently stores the access token in browser localStorage. Review the XSS threat model and consider HttpOnly cookies before a broader public launch.
7. **Production verification matters.** Test authentication, upload, analysis, scenario evaluation, decision approval, PDF generation, CORS, health checks, and AI responses against the actual deployed services.

The hosted application is provided as a live demonstration. Do not interpret the presence of a public URL as proof that every external integration or production safeguard is configured.

## Project structure

~~~text
StratIQ/
├── backend/
│   ├── core.py              # Settings, MongoDB, auth and schemas
│   ├── engines.py           # Deterministic analytics and decision logic
│   ├── pipeline.py          # Dataset ingestion and analysis pipeline
│   ├── ai_service.py        # NVIDIA NIM integration and AI context
│   ├── routers.py           # API routes
│   └── main.py              # FastAPI application
├── frontend/
│   ├── src/
│   │   ├── components/      # Reusable UI components
│   │   └── pages/           # Application pages
│   └── package.json
├── docs/
│   ├── assets/              # README and product assets
│   ├── DEPLOYMENT.md        # Render deployment guide
│   └── OPERATIONS.md        # Health, backup and retention runbook
├── scripts/                 # Maintenance and operational scripts
├── tests/                   # Backend tests and fixtures
├── render.yaml              # Render service blueprint
├── .env.example             # Environment template
└── README.md
~~~

## Product principles

- **Evidence before explanation:** every insight should be traceable to analyzed data.
- **Deterministic numbers:** the LLM does not calculate or overwrite metrics.
- **Explainable risk:** risk components and weights are explicit.
- **Scenario transparency:** assumptions and hypothetical outcomes stay visible.
- **Human accountability:** decisions have rationale, ownership, and approval status.
- **Outcome feedback:** compare predicted and actual results instead of treating a recommendation as automatically successful.

## Roadmap

The product direction is to deepen decision intelligence rather than add dashboards for their own sake:

- Strengthen reliability, validation, and production operations.
- Improve executive-level diagnosis and decision explanations.
- Expand dataset-aware AI conversations while preserving evidence boundaries.
- Improve scenario comparison and outcome analysis.
- Add deeper root-cause exploration and richer executive reporting.

Only capabilities implemented in the current codebase are described as existing features above; roadmap items should be treated as future work.

## License

No license file is currently referenced in this repository. Unless a license is added, standard copyright restrictions apply; do not assume the code is open source for reuse.

---

<p align="center">
  <strong>STRATIQ</strong><br/>
  Think Beyond Data. Decide With Evidence.
</p>
