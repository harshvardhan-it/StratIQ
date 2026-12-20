# STRATIQ Branding Migration — NeuroSync → STRATIQ

Date: 2026-12-19 (README banner added 2026-12-20)
Scope: project-wide, user-facing branding only. No business logic, formulas, forecasting, API paths, DB schemas, env var names, auth/JWT or dependencies were changed. The logo is a user-supplied image; it was resized/copied for web and PDF use, not redrawn. The README banner is a user-supplied dashboard image, included as-is.

## 1. Inspection

- 52 non-excluded files inspected (45 tracked + `.env`, this report, four logo assets, and the README banner). Before: 21 files / 55 case-insensitive `neuro` hits.
- Searched for `NeuroSync`, `Neurosync`, `NEUROSYNC`, `NeuroSync AI`, and the old tagline `Think. Decide. Improve.`
- Excluded per the brief: `node_modules/`, `.git/`, `venv/`, `.venv/`, `__pycache__/`, `dist/`, `build/`, `coverage/`, lock internals and binaries. `frontend/dist` was rebuilt and inspected separately.
- No logo/favicon/app-icon assets existed before this pass. The supplied 2048×2048 RGBA circular emblem was used as the logo; derived 512/180/64 px images were created for the app/PDF/favicons. The supplied 843×220 dashboard image was added to the README as a banner.
- Final search: 40 hits in non-excluded files — 23 intentional tracked identifiers (listed below), 15 self-referential mentions inside this migration report (historical/scope), and 2 in `.env` (MongoDB database name and Atlas cluster hostname; values redacted). Zero capitalised `NeuroSync` and zero old-tagline hits remain in tracked files.
- Old tagline remaining after the migration: none.

## 2. Files changed

17 existing files modified + 6 new files (four logo assets, the README banner, and this report) = 23 touched; the provisional `favicon.svg` was removed.

| Area | Files | Changes |
| --- | --- | --- |
| Frontend | `frontend/index.html` | Title `STRATIQ — Think Beyond Data.`, theme-color, description, PNG favicon 64, apple-touch-icon 180 |
| Frontend | `frontend/src/App.jsx` | Sidebar logo image (`/stratiq-logo.png`) instead of `S`, loading text, error-boundary log, per-route titles, base title when logged out |
| Frontend | `frontend/src/pages/AuthPage.jsx` | Logo image instead of `S`, `STRATIQ`, tagline, full descriptor, workspace subtitles |
| Frontend | `frontend/src/api.js` | PDF download filename `stratiq-executive-<id>.pdf` |
| Frontend | `frontend/src/pages/WorkspacePage.jsx` | `STRATIQ AI` subtitle, assistant avatar logo image instead of `S` |
| Frontend | `frontend/src/styles.css` | `.brand-logo` (34px) and `.message-avatar-logo` (30px) styles |
| Backend | `backend/main.py` | FastAPI title/description, startup/shutdown logs, `/health`, `/health/live`, `/health/ready`, `/` service/message |
| Backend | `backend/ai_service.py` | System prompt identity → `STRATIQ AI` |
| Backend | `backend/routers.py` | PDF download filename `stratiq-executive-<id>.pdf` |
| Backend | `backend/services/report.py` | PDF logo header image, metadata title, report heading, closing disclaimer → STRATIQ |
| Backend | `backend/core.py`, `backend/engines.py` | Module docstrings |
| Docs | `README.md` | Logo image, dashboard banner, title, tagline, identity line, deployment-status sentence |
| Docs | `docs/DEPLOYMENT.md` | Product name and Render service/URL examples |
| Deploy/config | `render.yaml` | Service names `stratiq-api` / `stratiq-web`, disk `stratiq-uploads`, URL comments |
| Scripts | `scripts/backup_mongo.py` | Docstring, backup folder prefix `stratiq-<timestamp>` |
| Scripts | `scripts/cleanup_uploads.py` | CLI description |
| Assets | `frontend/public/stratiq-logo.png` (new, 512) | 200.1 KB app/README logo |
| Assets | `frontend/public/favicon.png` (new, 64) | 8.7 KB favicon |
| Assets | `frontend/public/apple-touch-icon.png` (new, 180) | 41.4 KB touch icon |
| Assets | `backend/assets/stratiq-logo.png` (new, 512) | 200.1 KB logo copy embedded in PDF |
| Assets | `docs/assets/readme-banner.png` (new, 843×220) | 195,118-byte README dashboard banner |
| Removed | `frontend/public/favicon.svg` | Provisional `S` monogram removed |
| Report | `docs/BRANDING-MIGRATION.md` (new) | This migration report (historical old-brand references only) |

## 3. Verification (actually executed)

- Backend: `pytest tests -q` → **33 passed**.
- Frontend: `npm run build` → success (2.29 s; 298.59 kB JS); `npm test` → **2/2 passed**.
- Built `dist/`: `stratiq-logo.png`, `favicon.png`, `apple-touch-icon.png` present; `favicon.svg` gone; title `STRATIQ — Think Beyond Data.`; no `NeuroSync` string. Internal `neurosync_token` / `neurosync_dataset` keys remain by design.
- Logo assets: source 2048×2048 RGBA; derived 512 (200.1 KB), 180 (41.4 KB), 64 (8.7 KB). PDF embeds a 512×512 RGB image + smask (`pdfimages -list`); PDF is 283,347 bytes.
- README banner: `docs/assets/readme-banner.png` is 843×220, 195,118 bytes, and is linked from the README.
- API: `/` → `STRATIQ API Running`; `/health` and `/health/live` → `service: STRATIQ`; `/openapi.json` title `STRATIQ API` with the new description; `/docs` contains `STRATIQ API`.
- PDF: HTTP 200, `Content-Disposition: attachment; filename="stratiq-executive-<id>.pdf"`; extracted text starts with `STRATIQ — Executive Report`; PDF metadata title `STRATIQ Executive Report`; no `NeuroSync` in the PDF text; logo image embedded.
- AI: `POST /ai/chat` → `I am STRATIQ AI, a decision-intelligence explainer...`
- UI: login and dashboard render the logo image (`/stratiq-logo.png`, naturalWidth 512) plus `S / STRATIQ / Think Beyond Data.`; the login screen carries the full descriptor; per-route titles are set (`Executive Command Center · STRATIQ`, `Scenario Lab · STRATIQ`, `AI Workspace · STRATIQ`) and a logged-out protected route falls back to `STRATIQ — Think Beyond Data.`; the assistant avatar shows the logo image (512×512) after a message; DOM contains no `NeuroSync` and no `.brand-mark`; favicon/apple-touch resolve to the PNG icons.
- Re-run at final QA: **33 passed**; frontend build 2.29 s; **2/2** tests; `/`, `/health`, `/openapi.json`, `/docs` all STRATIQ; PDF image/text/metadata and AI identity re-verified against the running stack.
- QA note: the headless browser tool displayed an extra `🐴` prefix in some tab titles that does not exist in the served HTML, source, or built bundle; the files are clean.

## 4. Internal identifiers intentionally retained (23 tracked hits)

These are not product branding; changing them would break compatibility or data references.

- MongoDB database name `neurosync`: `backend/core.py` default, `.env.example`, `render.yaml`, `scripts/backup_mongo.py` default, `tests/conftest.py`, `docs/OPERATIONS.md` restore path. Reason: existing data/compatibility.
- Logger names: `neurosync` (`main.py`), `neurosync.ai` (`ai_service.py`), `neurosync.api` (`routers.py`). Reason: log/monitoring contracts.
- localStorage keys: `neurosync_token` (`AuthContext.jsx`, `api.js`) and `neurosync_dataset` (`App.jsx`, `DashboardPage.jsx`). Reason: active sessions and last-selected dataset; changing would log users out/reset selection.
- npm package name `neurosync-frontend` (`package.json`, `package-lock.json`). Reason: internal package identity, not user-facing; changing would need lockfile sync.
- `.gitignore` entry `neurosync.db` — local artifact filename.
- Atlas cluster hostname in the local `.env` contains `neurosync` — infrastructure name; changing it means a new cluster.
- Git history and the remote repository name are outside the working tree and were not rewritten.

## 5. Assets

- The supplied 2048×2048 circular emblem is the logo. It is used in the sidebar, login/register header, workspace header, assistant avatar, PNG favicon/apple-touch icon, README, and PDF header.
- The supplied 843×220 dashboard image is the README banner at `docs/assets/readme-banner.png` (195,118 bytes), linked from the top of `README.md`.
- Derived logo files: `frontend/public/stratiq-logo.png` (512), `favicon.png` (64), `apple-touch-icon.png` (180), `backend/assets/stratiq-logo.png` (512). The provisional `favicon.svg`/`S` monogram was removed.
- The logo is raster PNG; no vector source was provided. If an SVG/hires version exists, use it for crisp scaling; otherwise the 512/180/64 derivatives are adequate for the app, icons, and PDF.
- No PWA manifest, app-icon set beyond the PNGs, Dockerfile, docker-compose file, or lint script exists; deployment is Render via `render.yaml`.

## 6. Issues / notes

- The supplied filename contains `dashboard_...`, but the image content is a circular emblem (not a UI screenshot); it was used as the logo as requested.
- The README banner is a dashboard image; the repository is private. Before making it public, review it for sensitive figures/data.
- The published repository is `harshvardhan-it/StratIQ` (private) with a single clean commit; the old `harshvardhan-it/NeuroSync` repository is no longer present. The old commits exist only in the pre-deletion backup/local reflog, not in the new repo.
- The local folder remains `D:\Projects\NeuroSync` (not renamed).
- No lint script is defined (build + tests are the available checks), and there is no PWA manifest or Dockerfile.
- The app has no separate landing page, header, footer, toast system, or tooltip component; AuthPage is the entry and the sidebar is the persistent chrome. Empty states, loading states, chat suggestions and report generation were inspected and contain no old brand.
- Pre-existing Scenario Lab issues were left untouched (branding only): worst-case inversion for negative expense reduction, bounds that diverge from the UI's stated rule, no 8-strategy cap / empty-list validation, and the README's "up to 8" claim.
- The mock server was restarted during verification, so in-memory datasets were reset; re-upload a CSV to use the UI again.

## 7. Final acceptance

The project identifies itself consistently as **STRATIQ / Think Beyond Data. / AI-Powered Business Decision Intelligence Platform**, with the supplied logo in the UI, favicons, README, README banner, and PDF headers, across the README, browser title, sidebar, login/loading screens, per-route titles, AI prompt and chat UI, PDF metadata/content/image, API docs/health/root, deployment docs and Render blueprint. It is published as private `harshvardhan-it/StratIQ` with a single clean commit.
