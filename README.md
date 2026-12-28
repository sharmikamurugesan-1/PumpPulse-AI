# PumpPulse AI — Industrial Pump Health Monitoring & Predictive Maintenance Backend

PumpPulse AI is a multi-tenant industrial predictive maintenance platform combining:
- **Django REST Framework backend** (`backend/django_backend/`): JWT auth, RBAC, strict organization-level isolation, equipment/sensor management, telemetry ingestion, AI diagnostics storage, alerts/notifications, maintenance work orders & schedules, audit logging, dashboard KPIs, and OpenAPI docs.
- **Flask AI Microservice** (`services/flask_ai_service/`): Sensor-quality screening, time-domain & FFT frequency-domain DSP feature extraction, cached anomaly detection (`IsolationForest`), uncertainty indicators, transparent feature explanations, and internal API key authentication.
- **Modular ML Pipeline** (`services/flask_ai_service/ml_pipeline/`): Separate preprocessing, feature engineering, dataset loading, reproducible training, evaluation, and inference modules.
- **PostgreSQL 16**: Primary relational database configured via `DATABASE_URL`.

## Architecture

```text
Client / Frontend
   │  (JWT Bearer Auth)
   ▼
Django REST API (:8000) ───────────► PostgreSQL (:5432)
   │  (X-Internal-API-Key, timeout, retry)
   ▼
Flask AI Microservice (:5001)
   ├── Sensor Quality Screening (NaN/Inf/flatline/noise/range)
   ├── DSP Feature Extraction (time-domain + FFT spectral features)
   ├── Cached ML Inference (IsolationForest anomaly scoring)
   └── Explanations (TreeSHAP if installed, else labeled z-score deviation)
```

## Quick Start with Docker Compose

1. Copy the root environment template and replace placeholder secrets:
   ```bash
   cp .env.example .env
   ```
2. Start PostgreSQL, Flask AI, and Django:
   ```bash
   docker compose up --build -d
   ```
3. Verify health:
   ```bash
   curl http://localhost:8000/api/v1/health/
   curl http://localhost:5001/api/v1/health
   ```
4. Interactive API documentation:
   - Swagger UI: `http://localhost:8000/api/docs/`
   - ReDoc: `http://localhost:8000/api/redoc/`
   - OpenAPI Schema: `http://localhost:8000/api/schema/`

## Local Development Setup

### 1. Flask AI Microservice
```bash
cd services/flask_ai_service
cp .env.example .env
pip install -r requirements.txt
python run.py
```

### 2. Django Backend (PostgreSQL primary DB)
```bash
cd backend/django_backend
cp .env.example .env   # Set DJANGO_SECRET_KEY and PostgreSQL DATABASE_URL
pip install -r requirements.txt
python manage.py migrate
# Optional: seed reproducible DEMO/SYNTHETIC records across all models
python manage.py seed_demo_data --seed 42
python manage.py runserver 0.0.0.0:8000
```

> **Note:** SQLite fallback is disabled by default. Only for isolated local unit tests when PostgreSQL is unavailable, set `DJANGO_ALLOW_TEST_SQLITE=true` explicitly.

## Key API Endpoints

### Authentication & Profile
- `POST /api/v1/auth/register/` — Register a new user (creates org if `organization_name` is given).
- `POST /api/v1/auth/token/` — Obtain JWT access & refresh token pair.
- `POST /api/v1/auth/token/refresh/` — Rotate refresh token (old token blacklisted).
- `POST /api/v1/auth/logout/` — Blacklist refresh token.
- `GET/PATCH /api/v1/auth/me/` — Current user profile.
- `POST /api/v1/auth/change-password/` — Update password.

### Core Resources (All Organization-Isolated)
- `/api/v1/organizations/` — Organizations (Admin CRUD, members read-only own org).
- `/api/v1/users/` — Users (Admin only, org-scoped).
- `/api/v1/audit-logs/` — Immutable tenant audit trail (read-only).
- `/api/v1/equipment/` — Pumps, motors, and industrial assets.
- `/api/v1/sensors/` — Sensor registration, configuration, thresholds, and status.
- `/api/v1/telemetry/` — Scalar telemetry readings + `POST /api/v1/telemetry/bulk/` + `start`/`end` range filtering.
- `/api/v1/telemetry-batches/` — Waveform arrays + `POST /api/v1/telemetry-batches/{id}/analyze/`.
- `/api/v1/diagnostics/` — Stored AI diagnostic reports + `POST /api/v1/diagnostics/run-inference/`.
- `/api/v1/alerts/` — Alerts + `POST .../acknowledge/` and `POST .../resolve/`.
- `/api/v1/notifications/` — In-app notifications + `POST .../mark-read/`.
- `/api/v1/maintenance/` — Work orders + `POST .../complete/`.
- `/api/v1/maintenance-schedules/` — Preventive maintenance schedules.
- `/api/v1/reports/` — Performance reports.
- `GET /api/v1/dashboard/summary/` — Aggregated org KPIs.
- `GET /api/v1/health/` — Django, PostgreSQL, and Flask AI health check.

### Example: Run AI Inference via Django
```bash
curl -X POST http://localhost:8000/api/v1/diagnostics/run-inference/ \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "sensor": 1,
    "values": [0.1, 0.5, 0.7, 0.4, -0.2, -0.6, -0.7, -0.3, 0.1, 0.5, 0.7, 0.4, -0.2, -0.6, -0.7, -0.3],
    "sampling_rate_hz": 1000.0,
    "unit": "mm/s",
    "idempotency_key": "pump1-batch-001"
  }'
```

### Flask AI Endpoints
- `GET /api/v1/health` — Service & model status.
- `GET /api/v1/model-info` — Model metadata, feature order, limitations, and RUL status.
- `POST /api/v1/signal-features` — Signal quality checks + time/frequency features (no ML scoring).
- `POST /api/v1/analyze` — Full quality check, DSP features, anomaly scoring, confidence/uncertainty, and explanation.

## Machine Learning Pipeline & Honest Limitations

Train with a **real industrial CSV dataset**:
```bash
cd services/flask_ai_service
python -m ml_pipeline.train --csv path/to/industrial_features.csv --label-column label --version industrial-1.0
```

Train with the **demonstration synthetic generator** (CI/testing only — NEVER claimed as industrial accuracy):
```bash
cd services/flask_ai_service
python -m ml_pipeline.train --demo-synthetic --version demo-0.2
```

### Documented Limitations
1. **Model Validation:** The bundled artifact was trained on a small dataset and must be retrained/validated on site-specific labeled industrial data (e.g., CWRU Bearing, NASA IMS Bearing, or plant SCADA/vibration logs) before production reliance.
2. **Anomaly Scores vs. Probabilities:** `IsolationForest` decision scores are not calibrated fault probabilities. `confidence_score` is a heuristic combining decision-boundary margin and sensor-quality score.
3. **Explainability:** The service uses genuine `TreeSHAP` only when the optional `shap` package is installed and compatible with the loaded tree estimator. Otherwise it returns a clearly labeled `baseline_zscore_deviation` heuristic (never misrepresented as SHAP).
4. **Remaining Useful Life (RUL) / Degradation Forecasting:** Intentionally **not** implemented on synthetic data. Valid RUL forecasting requires labeled run-to-failure time-series datasets with known failure timestamps.
5. **Supervised Fault Classification:** Enabled automatically only when a verified non-synthetic labeled dataset artifact is trained and present in `model_artifacts/`.

### 3. React Frontend (`frontend/pumppulse-web/`)
```bash
cd frontend/pumppulse-web
cp .env.example .env   # Points to Django API (http://localhost:8000) — no secrets
npm install
npm run dev            # http://localhost:3000
npm run build          # TypeScript check + Vite production build
npm test               # Vitest component & navigation tests
```

## Running Tests

### Flask AI & ML Pipeline Tests
```bash
cd services/flask_ai_service
python -m pytest -v
```

### Django Backend & Integration Tests
```bash
cd backend/django_backend
# With PostgreSQL:
DATABASE_URL=postgres://pumppulse:pass@localhost:5432/pumppulse_db DJANGO_SECRET_KEY=test-secret python -m pytest -v

# Isolated unit tests without a running PostgreSQL server:
DJANGO_ALLOW_TEST_SQLITE=true DJANGO_SECRET_KEY=test-secret python -m pytest -v
```
