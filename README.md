# PumpPulse AI — Industrial Asset Health & Maintenance Intelligence

**PumpPulse AI** is a full-stack, multi-tenant industrial predictive maintenance platform combining a deep-teal SaaS React interface, a secure Django REST Framework backend, a PostgreSQL relational database, and a dedicated Flask AI/DSP microservice evaluated on genuine public rotating-machinery vibration data from the **Case Western Reserve University (CWRU) Bearing Data Center**.

---

## Live Deployment & Repository

- **GitHub Repository:** https://github.com/sharmikamurugesan-1/PumpPulse-AI
- **Frontend Deployment Config:** Vercel (`frontend/pumppulse-web/vercel.json`) — *connect your Vercel account to publish a live public URL (not yet deployed from this environment; see [Vercel Deployment](#vercel-deployment)).*
- **Backend & PostgreSQL Deployment Config:** Render Blueprint (`render.yaml`) & Docker Compose (`docker-compose.yml`).

---

## Overview

### Problem Statement
Unplanned industrial pump and rotating-equipment failures cause costly downtime, safety hazards, and reactive maintenance waste. Many teams rely on isolated spreadsheets or single-threshold alarms without signal quality checks, spectral diagnostics, auditable workflows, or tenant separation.

### Solution
PumpPulse AI unifies:
1. **Multi-tenant asset & sensor management** with strict organization-level isolation.
2. **Condition monitoring & sensor-quality screening** (missing, NaN/Inf, flatline, impulsive noise, out-of-range detection).
3. **DSP & ML diagnostics** through an isolated Flask microservice (time-domain + Hann-windowed FFT spectral features, `IsolationForest` anomaly scoring, and optional supervised 4-class bearing fault classification).
4. **Maintenance workflows** connecting AI anomaly detections directly to alerts, notifications, preventive schedules, work orders, reports, and audit logs.

---

## System Architecture

```mermaid
flowchart LR
    UI["React + TypeScript + Vite<br/>(Deep-Teal SaaS UI :3000)"]
    DJ["Django REST API<br/>(JWT + RBAC + Multi-Tenancy :8000)"]
    PG["PostgreSQL 16<br/>(Primary Database :5432)"]
    FL["Flask AI Microservice<br/>(DSP / FFT / ML :5001)"]

    UI -->|"JWT Bearer / HTTPS"| DJ
    DJ -->|"ORM / Migrations"| PG
    DJ -->|"X-Internal-API-Key<br/>Timeout + Retry"| FL
    FL -->|"Cached Artifacts<br/>(cwru-1.0)"| ML["IsolationForest + RandomForest"]
```

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 18, TypeScript 5.6, Vite 6, Axios, pure SVG data visualizations, Vitest + Testing Library |
| **Backend API** | Python 3.12, Django 5, Django REST Framework, SimpleJWT (rotation + token blacklist), `django-filter`, `drf-spectacular` (OpenAPI/Swagger/ReDoc), Gunicorn |
| **Database** | PostgreSQL 16 (`psycopg2-binary`, `dj-database-url`) with explicit indexes, constraints, and `Organization`-scoped isolation |
| **AI Microservice** | Flask 3, Pydantic v2, NumPy, SciPy, Pandas, scikit-learn 1.9, Joblib |
| **DevOps** | Docker, Docker Compose, Nginx, Vercel (`vercel.json`), Render (`render.yaml`) |

---

## UI Design System

Inspired by layered deep-teal industrial capsule surfaces:

| Token | Hex | Usage |
| --- | --- | --- |
| Deep Background | `#071C27` | Canvas background with subtle top-left radial teal lighting |
| Dark Teal | `#123747` | Sidebar, primary cards, modals, inputs |
| Mid Teal | `#245568` | Active navigation, hover states, gradients |
| Muted Blue-Teal | `#477C8B` | Primary CTA gradients, active pill accents |
| Soft Muted Teal | `#91B3B9` | Secondary typography, icons, chart series |
| Soft White | `#DCE9E8` | Primary high-contrast typography |

### Frontend Modules (9 Complete Pages)
1. **Overview** — Live KPIs, operational health ring, recent telemetry trend, assets needing attention, and recent alerts.
2. **Assets** — Equipment register with search/status/type filters, register asset & sensor modals, and asset detail view.
3. **Condition Monitoring** — Sensor selector, live reading ingestion, threshold-overlaid SVG trend chart, data-quality trust panel, and historical table.
4. **AI Diagnostics** — Submit signal waveforms through Django → Flask, inspect DSP/FFT features, quality checks, uncertainty indicator, honest explanation method, and analysis history.
5. **Maintenance** — Active alert triage, due-today/overdue KPIs, priority queue, and preventive maintenance schedules.
6. **Work Orders** — Tabbed lifecycle (`All`, `Open`, `In progress`, `Completed`), create modal, `Start`, and `Complete` with technician findings.
7. **Alerts & Events** — Severity/status filtering with `Acknowledge` and `Resolve` actions.
8. **Reports** — Live KPI snapshots, saved performance reports, and print/PDF export.
9. **Workspace & Admin** — Organization summary, live integration health (`/api/v1/health/`), ADMIN user management, and tenant-scoped audit trail.

---

## Dataset Sources, Attribution & Provenance

### Genuine Public Research Dataset: CWRU Bearing Data Center (`cwru-1.0`)
- **Source:** [Case Western Reserve University (CWRU) Bearing Data Center](https://engineering.case.edu/bearingdatacenter/download-data-file)
- **Files Integrated (12 kHz Drive-End Accelerometer, 0 HP, ~1797 RPM):**
  - `97.mat` — Normal baseline (238 windows)
  - `105.mat` — Inner Race fault, 0.007 in (118 windows)
  - `118.mat` — Ball fault, 0.007 in (119 windows)
  - `130.mat` — Outer Race fault, 0.007 in @6:00 (119 windows)
- **Total Processed Windows:** `594` non-overlapping `1024`-sample windows (`services/flask_ai_service/data/cwru/cwru_features.csv`).
- **Scope & Attribution Note:** CWRU recordings are **motor bearing test-rig vibration measurements**, not pump-specific hydraulic telemetry. They are clearly attributed and separated from synthetic test records.

### Seeded Workspace Records (`seed_demo_data`)
- Generated reproducibly via `python manage.py seed_demo_data --seed 42` to populate realistic interconnected organizations, pumps, sensors, readings, alerts, work orders, schedules, and reports in local dev environments. All seeded records are tagged `[DEMO/SYNTHETIC]` internally in database fields and metadata.

---

## AI / ML Pipeline & Verified Evaluation Results

Trained via `python -m ml_pipeline.cwru_loader` using **scikit-learn 1.9.1** with a **temporal block split per recording** (first 70% non-overlapping windows train = `414`, last 30% test = `180`) to prevent adjacent-window overlap leakage.

### Unsupervised Anomaly Detection (`IsolationForest`, fit strictly on Normal train windows)

| Metric | Value (Test Split, n=180) |
| --- | --- |
| Accuracy | `0.9833` |
| Precision | `0.9730` |
| Recall | `1.0000` |
| F1-Score | `0.9863` |
| ROC-AUC | `1.0000` |
| Confusion Matrix `[[TN, FP], [FN, TP]]` | `[[69, 3], [0, 108]]` |

### Supervised 4-Class Bearing Fault Classification (`RandomForestClassifier`, `class_weight="balanced"`)

| Metric | Value (Test Split, n=180) |
| --- | --- |
| Accuracy | `1.0000` |
| Macro Precision / Recall / F1 | `1.0000` |
| Labels | `normal`, `inner_race_fault`, `ball_fault`, `outer_race_fault` |
| Confusion Matrix | `[[72,0,0,0],[0,36,0,0],[0,0,36,0],[0,0,0,36]]` |

> **Generalization & Limitations:** All 4 CWRU recordings come from the same test rig at a single load condition (0 HP, ~1797 RPM). High single-condition metrics **do not** guarantee cross-machine or cross-load industrial pump accuracy. Retrain and validate on site-specific equipment data before production reliance. **Remaining Useful Life (RUL)** forecasting is intentionally disabled because CWRU contains seeded fault snapshots, not run-to-failure lifespans.

---

## API Reference (Django Primary API)

Interactive OpenAPI docs are served at `/api/docs/` (Swagger UI), `/api/redoc/` (ReDoc), and `/api/schema/`.

| Group | Endpoints |
| --- | --- |
| **Health** | `GET /api/v1/health/` (Django, PostgreSQL, Flask AI) |
| **Auth** | `POST /api/v1/auth/register/`, `POST /api/v1/auth/token/`, `POST /api/v1/auth/token/refresh/`, `POST /api/v1/auth/logout/`, `GET/PATCH /api/v1/auth/me/`, `POST /api/v1/auth/change-password/` |
| **Tenants & Admin** | `/api/v1/organizations/`, `/api/v1/users/` (ADMIN), `/api/v1/audit-logs/` (read-only) |
| **Assets & Sensors** | `/api/v1/equipment/`, `/api/v1/sensors/` |
| **Telemetry** | `/api/v1/telemetry/`, `POST /api/v1/telemetry/bulk/`, `/api/v1/telemetry-batches/`, `POST /api/v1/telemetry-batches/{id}/analyze/` |
| **AI Diagnostics** | `/api/v1/diagnostics/`, `POST /api/v1/diagnostics/run-inference/` |
| **Alerts & Notifications** | `/api/v1/alerts/`, `POST .../acknowledge/`, `POST .../resolve/`, `/api/v1/notifications/`, `POST .../mark-read/` |
| **Maintenance** | `/api/v1/maintenance/`, `POST .../complete/`, `/api/v1/maintenance-schedules/` |
| **Reports & KPIs** | `/api/v1/reports/`, `GET /api/v1/dashboard/summary/` |

---

## Security & Reliability

- **Multi-tenant isolation:** Every model extends `TenantIsolatedModel` and every ViewSet uses `TenantIsolatedViewSetMixin` + `IsSameOrganization`.
- **RBAC:** `ADMIN`, `OPERATOR`, and `VIEWER` roles enforced server-side.
- **JWT Security:** Rotating refresh tokens with server-side blacklisting (`token_blacklist`).
- **Internal Service Protection:** Django authenticates to Flask via `X-Internal-API-Key` with timeouts and exponential backoff retries; React never communicates directly with Flask or receives internal keys.
- **Secrets Management:** All secrets come from environment variables (`.env` files are gitignored; `.env.example` templates contain placeholders only).

---

## Project Structure

```text
PumpPulse-AI/
├── backend/django_backend/
│   ├── accounts/          # Custom User, JWT, RBAC, register/logout/profile
│   ├── organizations/     # Multi-tenant Organization, AuditLog, isolation, seed_demo_data
│   ├── equipment/         # Pumps, motors, specs & constraints
│   ├── sensors/           # Sensor registration, thresholds & status
│   ├── telemetry/         # Scalar readings (bulk) & waveform batches
│   ├── diagnostics/       # AI DiagnosticReport & Django->Flask orchestration
│   ├── alerts/            # Alerts & Notifications with acknowledge/resolve
│   ├── maintenance/       # WorkOrders & MaintenanceSchedules
│   ├── reports/           # PerformanceReports & dashboard KPI summary
│   ├── config/            # Settings, URLs, AI client, health check, throttles
│   ├── tests/             # API, auth, RBAC, isolation & integration tests
│   └── Dockerfile
├── services/flask_ai_service/
│   ├── app/               # Flask routes, schemas & analysis service
│   ├── ml_pipeline/       # preprocessing, feature_engineering, cwru_loader, train, evaluate, inference
│   ├── data/cwru/         # Processed CWRU features CSV (raw .mat gitignored)
│   ├── model_artifacts/   # Freshly trained cwru-1.0 artifacts & metadata.json
│   ├── tests/             # Flask API, signal quality & ML pipeline tests
│   └── Dockerfile
├── frontend/pumppulse-web/
│   ├── src/api/           # Central Axios client with JWT refresh
│   ├── src/context/       # AuthContext (supports optional local auto-auth)
│   ├── src/components/    # Common UI & live SVG TrendChart
│   ├── src/pages/         # All 9 deep-teal SaaS modules + AuthPage
│   ├── vercel.json        # Vercel Vite build & SPA rewrites
│   ├── nginx.conf         # Containerized SPA + /api proxy
│   └── Dockerfile
├── docker-compose.yml     # PostgreSQL 16 + Flask AI + Django + Frontend
├── render.yaml            # Render Blueprint for Flask + Django + PostgreSQL
└── README.md
```

---

## Local Installation & Execution

### Option 1: Docker Compose (Recommended with PostgreSQL)
```bash
cp .env.example .env
docker compose up --build -d
# Seed demo records (optional):
docker compose exec django-backend python manage.py seed_demo_data --seed 42
```

### Option 2: Manual Local Services
```bash
# 1. Flask AI Microservice
cd services/flask_ai_service
cp .env.example .env
pip install -r requirements.txt
python run.py

# 2. Django Backend (PostgreSQL required; set DJANGO_ALLOW_TEST_SQLITE=true only for local tests)
cd backend/django_backend
cp .env.example .env
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo_data --seed 42
python manage.py runserver 0.0.0.0:8000

# 3. React Frontend
cd frontend/pumppulse-web
cp .env.example .env
npm install
npm run dev
```

### Re-downloading & Re-training on CWRU Data
```bash
cd services/flask_ai_service
# Place 97.mat, 105.mat, 118.mat, 130.mat in data/cwru/ (from CWRU Bearing Data Center)
python -m ml_pipeline.cwru_loader
```

---

## Running Tests

```bash
# Flask AI & ML pipeline tests
cd services/flask_ai_service && python -m pytest -v

# Django backend & end-to-end integration tests
cd backend/django_backend
DJANGO_SECRET_KEY=test-secret DJANGO_ALLOW_TEST_SQLITE=true python -m pytest -v

# React production build & Vitest component tests
cd frontend/pumppulse-web && npm run build && npm test
```

---

## Deployment

### Vercel Deployment (Frontend)
1. Import `sharmikamurugesan-1/PumpPulse-AI` into Vercel.
2. Set **Root Directory** to `frontend/pumppulse-web` (uses included `vercel.json`).
3. Add Environment Variable:
   - `VITE_API_BASE_URL` = your deployed Django backend URL (e.g., `https://pumppulse-django-backend.onrender.com`).
4. Deploy. Do **not** point `VITE_API_BASE_URL` to `localhost`.

### Backend Deployment (Render / Docker Host)
1. Deploy `render.yaml` Blueprint to provision **PostgreSQL**, **Flask AI**, and **Django Backend** with generated secrets.
2. Set `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` on Django to your live Vercel URL.

---

## Known Limitations & Future Roadmap
- **Public live hosting:** Vercel CLI and GitHub CLI authentication are not signed in on this machine, so the live Vercel URL and GitHub About metadata require user sign-in to finalize.
- **Cross-machine ML generalization:** Current `cwru-1.0` evaluation uses 4 single-load CWRU bearing recordings; expand to Paderborn, NASA IMS run-to-failure, and plant-specific pump datasets for broader validation and RUL modeling.
- **Explainability:** Optional `shap` dependency enables genuine `TreeSHAP`; otherwise the API returns a clearly labeled `baseline_zscore_deviation` explanation.

---

## Licence & Dataset Attribution
- Application code: MIT-style educational/portfolio repository.
- CWRU Bearing Data Center dataset: Publicly hosted by Case Western Reserve University for academic and research use. Preserve original attribution when redistributing derived features.
