# ICU Capacity Intelligence

**Project title:** Predictive ICU Capacity Planning — Short-Term Adult ICU Occupancy Forecasting and Resource-Pressure Visualization.

A database-backed full-stack academic application built around the team's Texas adult ICU utilization forecasting project.


## Project team

| No. | Student name | University ID |
|---:|---|---|
| 1 | Seif Medhat Emam | 692400218 |
| 2 | Ashrakat Mahmoud Mohamed | 692400668 |
| 3 | Fatma Ismail Abdellatif | 692400401 |
| 4 | Rana Mamdouh Mohamed | 692400240 |
| 5 | Mariam Mohamed Mohamed | 692400674 |

**Official team number:** To be added before the final ZIP is renamed for submission.

**Roster compliance check:** The supplied capstone specification states a team size of 2-4 students per group (page 1). This roster contains five students. Confirm with the instructor/course coordinator that a five-member roster has been approved before final submission.

## Project report files

- `docs/PROJECT_REPORT_DRAFT.docx` — editable report draft with the supplied five-student roster.
- `docs/PROJECT_REPORT_DRAFT.pdf` — color PDF draft.
- `docs/PROJECT_REPORT_TEMPLATE.md` — Markdown report source/template.

The team number, actual student contribution details and Git evidence, and genuine screenshots from the running application are still required before this draft can be treated as the final report.

## 1. Architecture

| Layer | Technology | Responsibility |
|---|---|---|
| Frontend | React 18, Vite, Recharts, Lucide | Responsive dashboard, forecast lab, evaluation, data operations and role-aware navigation |
| Backend | FastAPI, Python, Pydantic | Versioned REST API, validation, authentication, RBAC, background reports and WebSocket notifications |
| Database | SQLite locally; PostgreSQL in cloud | Persistent users, source datasets, observations, models, backtests, runs, notifications, report jobs and audit logs |
| ORM / migrations | SQLAlchemy 2, Alembic | Relational models, foreign keys, constraints, indexes and schema migration |
| Model | scikit-learn Ridge pipeline + joblib | Retrospective seven-day Texas adult ICU utilization forecast |
| Security | Argon2, JWT, rotating refresh cookies, CORS, rate limiting | Authentication, session renewal and server-enforced roles |
| Testing | pytest, FastAPI TestClient, HTTPX | Backend and API integration tests |
| CI / Deployment | GitHub Actions, Vercel + Neon | Automated test workflow, single-origin Vercel deployment, managed PostgreSQL |


## 1A. Vercel website deployment

The current deployment-ready package includes a Vercel FastAPI entry point (`index.py`), a root Python dependency manifest, a custom Vercel build configuration, and a Vite build that FastAPI serves from the same HTTPS origin. Use Neon PostgreSQL through the Vercel Marketplace for persistent production storage.

**Read `VERCEL_DEPLOY_GUIDE.md` before deploying.** It explains how to create and seed the Neon database once, import the repository into Vercel, configure environment variables, and verify `/api/health`. Do not deploy the local SQLite file as the production database.

## 2. Main application functions

1. **Overview:** historical Texas utilization, reporting coverage, held-out forecasts, and chronological CV comparison.
2. **Forecast Lab:** choose an out-of-sample origin date, generate a seven-day forecast, compare against the fixed naïve reference, and save the result in the database.
3. **Model Evaluation:** compare Ridge, Random Forest, HistGradientBoosting and the naïve reference.
4. **Data & Operations:** inspect source datasets, upload/validate CSV data, query observations using server-side filters and pagination, review forecast runs, receive live notifications, and request downloadable background reports.
5. **System Administrator functions:** create accounts, assign roles and review audit events.
6. **API documentation:** Swagger UI at `/docs`; OpenAPI JSON at `/openapi.json`.

## 3. Database design and sample data

The local SQLite database is created at first setup at:

`backend/data/icu_capacity_demo.db`

The database file is intentionally not committed to Git. The Windows setup applies the current schema migrations and seeds this database from the CSV and model artifacts included in the repository. The database then remains on the laptop and stores its local demo users, patient records and appointments.

The normalized schema contains ten related tables:

- `users`
- `refresh_tokens`
- `datasets`
- `daily_observations`
- `model_registry`
- `backtest_predictions`
- `forecast_runs`
- `notifications`
- `report_jobs`
- `audit_logs`

During first setup, the seed step creates the demo accounts, loads the Texas ICU observations and held-out backtest records, and creates sample forecast/report history. The hospital-booking migration also creates the sample doctor catalogue. The API reads dashboard series, model results, forecast features, doctors and appointments from the local SQLite database. The trained forecasting model is loaded from the included trusted `joblib` model artifact.

To recreate the database from the supplied CSV and model artifacts:

```bash
python -m backend.seed_database --force
```

> `--force` clears and recreates local database rows. Do not use it against a populated production database.

## 4. Demo test accounts

The seeded accounts are for coursework demonstration only. Passwords are stored as Argon2 hashes. See `docs/ROLE_PERMISSION_MATRIX.md` for the hospital-style responsibility model and a defense demonstration sequence.

| Hospital-system role | Demo account name | Email | Password |
|---|---|---|---|
| **System Administrator** (`super_admin`) | ICU System Administrator | `admin@icuinsight.com` | `Admin@ICU2026!` |
| **ICU Operations Manager** (`staff`) | ICU Operations Manager | `staff@icuinsight.com` | `Staff@ICU2026!` |
| **Clinical Viewer** (`user`) | Clinical Viewer | `user@icuinsight.com` | `User@ICU2026!` |

### What each role does

These are application permissions for an academic, aggregate-data capacity-planning prototype; they are not real hospital credentials or patient-record permissions.

- **System Administrator:** owns platform access governance. Can create demo accounts and assign roles, inspect the audit trail, oversee approved source-data imports, view all team forecast runs, and request/download operational reports. This role is about maintaining the system, not making clinical decisions.
- **ICU Operations Manager:** owns the capacity-planning workflow. Can review aggregate utilization history and model evaluation, run and review forecasts across the team, import/validate approved aggregate CSV datasets, and generate/download forecast-history reports. Cannot create accounts or inspect the security audit trail.
- **Clinical Viewer:** can review aggregate dashboards and model-performance evidence, run a personal historical planning simulation, and see their own forecast history and notifications. Cannot import datasets, bulk-export source/backtest data, generate operational reports, manage accounts, or view the audit trail.

Public self-registration always creates a **Clinical Viewer** account. Elevated roles are assigned by the System Administrator from the Data & Operations workspace. Forecasts are historical research simulations only; this system is not connected to a hospital census or individual patient records.

Change or replace all demo credentials and the JWT secret before any public deployment. Do not reuse these credentials for real accounts.

### Role permissions

| Capability | System Administrator | ICU Operations Manager | Clinical Viewer |
|---|:---:|:---:|:---:|
| View aggregate dashboard and model evaluation | Yes | Yes | Yes |
| Run a personal +7-day historical simulation | Yes | Yes | Yes |
| View forecast history | All users | All users | Own runs only |
| View own notifications | Yes | Yes | Yes |
| Import/validate aggregate CSV data | Yes | Yes | No |
| Generate/download operational reports | Yes | Yes | No |
| Bulk export source/backtest CSVs | Yes | Yes | No |
| Create accounts and assign roles | Yes | No | No |
| View security audit trail | Yes | No | No |
| Access Data & Operations workspace | Yes | Yes | No |

## 5. Windows local setup

Prerequisites: Python 3.11–3.13, Node.js LTS, npm, and internet access for the first dependency installation. The setup script uses the `python` command (not the optional Windows `py` launcher), so make sure “Add python.exe to PATH” was selected in the Python installer.

1. Extract the ZIP into a normal folder, e.g. `C:\Projects\ICU_Capacity_Intelligence`.
2. Open the extracted `ICU_Capacity_Intelligence` folder in VS Code.
3. Double-click `setup_windows.bat` once while the laptop is online. It creates `.venv`, installs backend and frontend packages, applies the current database migrations, and creates/seeds the local SQLite database without clearing existing demo data.
4. Double-click `start_windows.bat`. It opens two command windows: one for FastAPI and one for Vite. **Keep both windows open.**
5. Open `http://localhost:5173` and sign in with one of the demo accounts above.

**Offline use:** after the first setup completes successfully, the laptop can be disconnected from the internet. Start the project with `start_windows.bat` and use it at `http://localhost:5173`. The local copy uses its own SQLite database; cloud/Neon production accounts, patient records and appointments are not automatically downloaded or synchronized.

#### Open the site on a phone or another laptop on the same Wi-Fi

1. Keep both FastAPI and Vite running using `start_windows.bat`. Vite listens on `0.0.0.0:5173` and proxies `/api` and notification WebSocket requests to the local FastAPI process on `127.0.0.1:8000`. You do not need to expose port 8000 to the LAN.
2. On the Windows laptop, set the connected Wi-Fi network profile to **Private**.
3. Open PowerShell **as Administrator** in the project folder and run:

   ```powershell
   Set-ExecutionPolicy -Scope Process Bypass
   .\allow_lan_access_windows.ps1
   ```

4. Run `ipconfig` and note the `IPv4 Address` under **Wireless LAN adapter Wi-Fi** (for example `192.168.1.12`).
5. Connect the phone to the same Wi-Fi and open `http://YOUR-LAPTOP-IP:5173` (replace the example with the actual IPv4 address). The phone must not use a guest Wi-Fi that isolates devices.
6. To verify API proxying from the phone, open `http://YOUR-LAPTOP-IP:5173/api/health`. It should return JSON with `status: ok` and `database: connected`.

If Windows Firewall asks whether Node.js can communicate on private networks, allow it. If the page loads but API calls fail, verify both command windows are still running and use the `/api/health` link above.

For a single-origin presentation build, run:

```bat
build_and_start_windows.bat
```

Then open `http://127.0.0.1:8000`.

## 6. Manual setup (Windows / macOS / Linux)

### Backend

From the project root:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r backend/requirements.txt
python -m backend.seed_database
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

### Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev -- --host 0.0.0.0
```

Open `http://localhost:5173`. Vite proxies `/api` and WebSocket requests to the FastAPI backend on `127.0.0.1:8000`; the app uses same-origin HTTP-only cookies during local development. For mobile access on the same Wi-Fi, follow the LAN steps in the Windows section above.

## 7. API routes

All application routes are versioned under `/api/v1`.

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| GET | `/api/health` | Public | Coursework-required API and DB health check |
| GET | `/api/v1/health` | Public | Versioned API and DB health check |
| POST | `/api/v1/auth/register` | Public | Register a standard user account |
| POST | `/api/v1/auth/login` | Public | Sign in and issue auth cookies |
| POST | `/api/v1/auth/refresh` | Refresh cookie | Rotate refresh token and renew access cookie |
| POST | `/api/v1/auth/logout` | Authenticated | Revoke refresh token and clear cookies |
| GET | `/api/v1/auth/me` | Authenticated | Current user profile |
| POST | `/api/v1/auth/change-password` | Authenticated | Change password and revoke old sessions |
| GET | `/api/v1/dashboard` | Authenticated | DB-backed overview and chart data |
| GET / POST | `/api/v1/forecast/latest`, `/api/v1/forecast` | Authenticated | Latest archive forecast / create forecast |
| GET | `/api/v1/forecast/runs` | Authenticated | Paginated and filterable forecast run history |
| GET | `/api/v1/model-comparison` | Authenticated | Model registry and test metrics |
| GET | `/api/v1/observations` | Authenticated | Server-side observation filtering and pagination |
| GET | `/api/v1/datasets` | Authenticated | List registered datasets |
| POST | `/api/v1/datasets/upload` | Staff / Admin | Validate CSV and import observations |
| GET | `/api/v1/notifications` | Authenticated | User notifications |
| POST | `/api/v1/notifications/{id}/read` | Owner | Mark notification as read |
| WS | `/api/v1/ws/notifications` | Auth cookie | Live notification channel |
| POST / GET | `/api/v1/reports` | Staff / Admin; list authenticated | Queue and list background report jobs |
| GET | `/api/v1/reports/{id}/download` | Owner / elevated role | Download completed report CSV |
| GET / POST | `/api/v1/admin/users` | System Administrator | List and create accounts |
| GET | `/api/v1/admin/audit-logs` | System Administrator | View audit log |
| GET | `/api/v1/exports/texas-history.csv` | ICU Operations Manager / System Administrator | Export database observations |
| GET | `/api/v1/exports/test-predictions.csv` | ICU Operations Manager / System Administrator | Export backtest results |

Example forecast request:

```json
{
  "origin_date": "2024-04-13"
}
```

## 8. Database migrations

The first schema migration is in `migrations/versions/20261203_0001_initial_schema.py`.

```bash
alembic upgrade head
```

For a schema update, create a new Alembic revision and commit it with the model changes. The API startup also calls `create_all` to make local first-run setup easier; use Alembic revisions as the source of truth for controlled cloud schema updates.

## 9. Automated tests

Install development dependencies and run:

```bash
python -m pytest -q
```

The included API test suite currently contains **46 tests** covering health, authentication, role enforcement, database-backed dashboard data, forecast calculations and persistence, pagination, filtering, data import, notifications, background report jobs, user administration, refresh rotation and audit events.

## 10. Three integrated advanced workflows

1. **WebSocket notifications:** successful forecasts and report completion create persistent notifications and push them to the signed-in user over a WebSocket channel.
2. **Background report generation:** ICU Operations Manager / System Administrator can queue a server-side job that creates a CSV export, tracks queued/running/completed/failed status, and notifies the requester.
3. **CSV data import:** ICU Operations Manager / System Administrator can upload a CSV; the backend checks file type, size, required columns and valid utilization range before writing dataset metadata and observations to the relational database.

Uploaded CSV contents are validated in memory and the resulting observations are stored in the database. Generated report CSV contents are stored in the `report_jobs` table so they remain available across serverless invocations. The local development mode still creates `backend/persisted/` as a scratch folder, but production does not rely on local disk for durable data.

## 11. Cloud deployment

The recommended production target for this package is **Vercel + Neon PostgreSQL**. The React build and FastAPI API are served from the same Vercel origin, while Neon stores all persistent relational data.

This repository includes:

- `index.py` — Vercel FastAPI entry point.
- `requirements.txt` and `.python-version` — Python runtime configuration.
- `vercel.json` — frontend build, bundled Ridge model and built React assets, and Function settings.
- `VERCEL_DEPLOY_GUIDE.md` — exact Neon provisioning, one-time cloud seeding, GitHub import, Vercel environment variables and verification steps.
- `.github/workflows/ci.yml` — GitHub Actions backend test and frontend build workflow.

Deployment steps:

1. Create a PostgreSQL database through the Vercel Marketplace (Neon is the documented provider in this package).
2. From the local project root, set `DATABASE_URL` to the Neon pooled connection string, then run `alembic upgrade head` and `python -m backend.seed_database` once to populate the cloud database with the source observations, model registry, held-out predictions, sample forecast runs, demo users and sample report.
3. Push the project root to GitHub and import that repository into Vercel. The Vercel Root Directory must be `./`, not `frontend`.
4. Add `DATABASE_URL`, a strong unique `JWT_SECRET_KEY`, `COOKIE_SECURE=true`, `SEED_DATABASE=false`, and `PERSISTENT_STORAGE_DIR=/tmp/icu-capacity` as Vercel environment variables.
5. Deploy and verify the HTTPS site, `/api/health`, `/docs`, sign-in for all three roles, forecast persistence and report download.
6. Replace demo passwords / create new deployment demo accounts before defense.
7. Record the live HTTPS URL and production demo credentials in the final report and submission portal.

The older `render.yaml` is retained as an optional alternative deployment blueprint. Do not deploy both configurations against the same database unless you intentionally configure their origins and secrets.

**Important:** These files are deployment configuration, not proof of a live deployment. A team member must connect the GitHub and Vercel accounts, provision Neon, set production secrets, trigger deployment and verify the actual live URL. No credentials or cloud account access were provided in this chat, so no live deployment has been performed.

### Production hardening notes

- The Vercel Functions filesystem is read-only except for temporary `/tmp` scratch storage. This package stores report CSV data and uploaded observations in PostgreSQL rather than relying on local disk.
- Vercel's default Function request payload limit is 4.5 MB. This package therefore limits CSV upload size to 4 MB on Vercel; larger source files should use direct object-storage uploads or a separately hosted ingestion service.
- The WebSocket notifications endpoint is retained. Its in-memory connection manager is instance-local; the notification records are persisted in PostgreSQL. Cross-instance real-time fan-out at higher scale should use a shared service such as Redis.
- Current in-process rate limiting is suitable for a single-instance academic demo. Use a shared Redis-backed rate limiter if the API scales horizontally.
- `SEED_DATABASE=false` prevents the full historical CSV from being re-imported during every serverless cold start. Run the one-time seed command from `VERCEL_DEPLOY_GUIDE.md` before using the deployed app.
- Configure HTTPS-only cookies, keep secrets outside Git, rotate demo passwords and do not use wildcard CORS origins with credentials.

## 12. Model and data interpretation

- Forecast target: Texas adult ICU utilization at `origin_date + 7 days`.
- Source dataset: HHS state-level daily series; 81,335 raw rows and 54 distinct state values in the supplied CSV.
- Texas: 1,376 valid observations from 2020-07-15 through 2024-04-20.
- Selected model: Ridge Regression (default), the strongest of the three required ML candidates in the current training CV comparison.
- Ridge CV MAE: 1.2345 percentage points.
- Naïve CV MAE: 1.1827 percentage points.
- Ridge held-out Test MAE: 1.2616 percentage points; RMSE: 1.6464 pp; R²: 0.3293.
- Naïve held-out Test MAE: 1.1227 percentage points; RMSE: 1.5729 pp; R²: 0.3879.
- The fixed naïve reference outperformed Ridge in this evaluated run; the UI reports this transparently.
- Same-day feature availability is assumed retrospectively because the source does not provide publication timestamps.
- 85%, 90% and 95% planning bands are illustrative only, not validated clinical alerts.

## 13. Project structure

```text
ICU_Capacity_Intelligence/
├── backend/
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── security.py
│   ├── platform_api.py
│   ├── seed_database.py
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── data/
│   │   ├── icu_capacity_demo.db
│   │   └── COVID-19_Reported_Patient_Impact_and_Hospital_Capacity_by_State_Timeseries_20261017.csv
│   ├── artifacts/
│   │   ├── best_icu_forecasting_pipeline.joblib
│   │   ├── best_icu_forecasting_metadata.json
│   │   ├── final_test_metrics.json
│   │   ├── final_test_model_vs_naive.csv
│   │   ├── model_comparison.csv
│   │   ├── validation_benchmark_including_naive.csv
│   │   └── test_predictions.csv
│   └── persisted/ (uploads and generated reports at runtime)
├── frontend/
│   ├── src/App.jsx
│   ├── src/LoginScreen.jsx
│   ├── src/WorkspacePage.jsx
│   ├── src/styles.css
│   ├── package.json
│   └── vite.config.js
├── migrations/ and alembic.ini
├── tests/test_api.py
├── docs/PROJECT_REPORT_TEMPLATE.md
├── docs/REQUIREMENTS_TRACEABILITY.md
├── .github/workflows/ci.yml
├── render.yaml
├── setup_windows.bat
├── start_windows.bat
└── build_and_start_windows.bat
```


## Sign-in behavior and phone / LAN access

### Why the app may open without asking for a password
The app restores a valid authenticated session from its HTTP-only refresh cookie. This is intentional and the refresh cookie lasts up to 7 days. To return to the login screen, use the **Sign out** icon in the top-right account area. On the next visit, sign in with one of the demo accounts listed above. The login form no longer pre-fills administrator credentials.

### Open the app from a phone on the same Wi-Fi
1. Keep both services running on the laptop: FastAPI on `127.0.0.1:8000` and Vite on port `5173`. The Vite server listens on `0.0.0.0` and proxies `/api` requests to the local FastAPI service, so the phone should use the Vite URL, not `localhost:8000`.
2. On the laptop, run `ipconfig` and find **IPv4 Address** under **Wireless LAN adapter Wi-Fi**. Use that exact address; do not assume every Vite `Network` URL belongs to Wi-Fi if multiple adapters are listed.
3. Connect the phone to the same non-guest Wi-Fi network and open `http://<LAPTOP_WIFI_IPV4>:5173`. For example: `http://192.168.1.12:5173`. Do not use `localhost` on the phone.
4. Test the API proxy from the phone at `http://<LAPTOP_WIFI_IPV4>:5173/api/health`. It should return JSON with `status: ok` and `database: connected`.
5. If the phone cannot connect, allow **Node.js** / Vite through Windows Defender Firewall on **Private networks**. Alternatively, from an elevated PowerShell window on the laptop, run:

```powershell
New-NetFirewallRule -DisplayName "ICU Insight Vite 5173" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 5173 -Profile Private
```

Do not expose port 8000 directly for this local demo; the phone's API requests should pass through the Vite `/api` proxy. Guest Wi-Fi, client/AP isolation, VPNs, or a different Wi-Fi network can prevent device-to-device access.

## Sign out
The application displays a **Sign out** control in the left sidebar under the historical dataset card and in the top navigation bar. Selecting it calls the backend logout endpoint and returns the browser to the login screen. If you do not see the new control after replacing files, stop the Vite server with `Ctrl+C`, restart it, and hard-refresh the browser with `Ctrl+Shift+R`.


## 12. Early warning, what-if scenarios, and operational recommendations

The advanced planning workspace adds three connected capabilities:

- **Early Warning & Smart Alerts:** the latest saved +7-day forecast can be evaluated against shared, configurable occupancy thresholds. Defaults are 70% (Warning), 85% (Critical), and above 95% (High Risk); these are example planning values, not medical standards. Forecast creation also evaluates its predicted target. Alerts are deduplicated by dataset, forecast origin and target date, persisted with severity and timestamps, and tracked through Open → Acknowledged → Resolved. System Administrators and ICU Operations Managers can update thresholds and handle alerts; all signed-in roles can view alert history.
- **What-If Scenario Simulator:** allows a user to adjust admissions, staffed bed capacity, average length of stay, and discharges. The result compares the baseline Ridge +7-day utilization with a transparent proportional demand/capacity adjustment. It is a bounded planning approximation, not a newly trained prediction or patient-level simulator.
- **Operational Recommendations:** produces explainable, rule-based review prompts from the available forecast and configured warning threshold, including estimated occupied beds and approximate additional staffed beds to consider reviewing.

New API routes:

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| GET / PUT | `/api/v1/alerts/settings` | Authenticated / Staff & Admin | Read or update shared occupancy thresholds |
| POST | `/api/v1/alerts/evaluate` | Authenticated | Evaluate the latest archived forecast against thresholds |
| GET | `/api/v1/alerts/history` | Authenticated | Filter and view alert history and response statuses |
| POST | `/api/v1/alerts/{id}/acknowledge` | Staff & Admin | Acknowledge an alert |
| POST | `/api/v1/alerts/{id}/resolve` | Staff & Admin | Mark an alert as resolved |
| POST | `/api/v1/scenarios/simulate` | Authenticated | Compare baseline forecast with what-if assumptions |
| GET | `/api/v1/insights` | Authenticated | Return explainable operational recommendations |

Migration: `migrations/versions/20261206_0004_occupancy_alerts.py`. Apply it to an existing cloud database with `alembic upgrade head` before deploying this feature branch.

**Important scope limitation:** the selected model produces one +7-day forecast point. It does not produce daily forecasts for the next three days, so the alert message names the +7-day target date and never claims a 3-day warning. The application uses retrospective Texas state-level data and is not connected to a live ICU census. Thresholds, scenario outputs and recommendations are operational planning aids only; they are not validated clinical alerts, medical standards, or automatic care / staffing decisions.


## Patient booking demo account (Preview only)

A patient demo account is provisioned on the dedicated Preview deployment when
`ENABLE_PATIENT_DEMO_ACCOUNT=true` is set for the
`feature/hospital-booking-system-preview` branch:

- Email: `patient@icuinsight.com`
- Password: `Patient@ICU2026!`
- Role: `patient`

The startup provisioning creates or updates only this account and its patient
profile. It does not reseed or overwrite the ICU analytics dataset.
