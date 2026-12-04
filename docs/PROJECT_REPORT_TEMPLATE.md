# Predictive ICU Capacity Planning
## Short-Term Adult ICU Occupancy Forecasting and Resource-Pressure Visualization

**Team Number:** [TEAM ID]  
**Course:** Full-Stack Web Programming Capstone Project  
**Department:** Computer Science  
**Academic Level:** [LEVEL / YEAR]  
**Submission Date:** [DATE]

### Students

| No. | Student Name | University ID |
|---:|---|---|
| 1 | Seif Medhat Emam | 692400218 |
| 2 | Ashrakat Mahmoud Mohamed | 692400668 |
| 3 | Fatma Ismail Abdellatif | 692400401 |
| 4 | Rana Mamdouh Mohamed | 692400240 |
| 5 | Mariam Mohamed Mohamed | 692400674 |

---

# Table of Contents

1. Introduction  
2. Objectives  
3. Motivation  
4. Contribution  
5. Methodology  
6. Database Design  
7. System Flowchart  
8. Website Screenshots and Main Functions  
9. Conclusion & Future Work

# Table of Figures

| Figure | Caption | Page |
|---|---|---:|
| 1 | Overall application dashboard | [PAGE] |
| 2 | Forecast Lab result and baseline comparison | [PAGE] |
| 3 | Model evaluation dashboard | [PAGE] |
| 4 | Data & Operations: dataset and observation explorer | [PAGE] |
| 5 | Database entity-relationship diagram | [PAGE] |
| 6 | Application workflow flowchart | [PAGE] |
| 7 | Role-based user management and audit trail | [PAGE] |

# 1. Introduction

ICU Capacity Intelligence is a full-stack academic web application that presents historical adult Intensive Care Unit (ICU) bed-utilization analytics and a seven-day forecasting workflow. The machine-learning research track uses corrected state-level daily hospital-capacity observations published by the U.S. Department of Health and Human Services (HHS), filtered to Texas (TX).

The forecasting origin is date *t*. Inputs observed on or before *t* are used to estimate adult ICU utilization at *t + 7 days*. The web application brings the research workflow into an authenticated user interface with a relational database, an API, saved forecast runs, data import, notifications, and generated reports.

**Research boundary:** The source is historical state-level data. It is not live hospital census, hospital-specific forecasting, patient-level prediction, validated clinical decision support, or automated bed allocation. The supplied Texas observations end on 20 April 2024.

# 2. Objectives

- Present the historical Texas adult ICU utilization series in an interactive analytical dashboard.
- Provide an auditable seven-day forecasting experience using the trained Ridge pipeline.
- Compare the selected machine-learning model with the fixed last-value / seven-day seasonal-naïve reference.
- Persist users, source datasets, observations, models, backtest predictions, forecast runs, notifications, reports, and audit records in a relational database.
- Enforce three backend user roles: System Administrator, ICU Operations Manager, and Clinical Viewer, with server-side permissions and role-aware navigation.
- Support dataset CSV import, real-time notifications, and asynchronous report generation.
- Provide a reproducible local setup and a cloud deployment blueprint.

# 3. Motivation

ICU capacity is a constrained operational resource. Historical utilization trends and short-horizon forecasts can help researchers and capacity-planning teams explore how utilization has changed and evaluate whether a forecasting method adds value over a simple baseline. A transparent application should show model error and limitations rather than presenting a forecast as certainty. The project therefore displays the Ridge result alongside the naïve reference and communicates the historical-data boundary in the interface.

# 4. Contribution

> The five student names and IDs below have been supplied. The team must still enter each student's actual completed tasks and evidence (commits, pull requests, or other records). Do not invent or assign contributions without confirmation.

| Student Name | Tasks Completed | Evidence / Commit or PR |
|---|---|---|
| Seif Medhat Emam | [To be completed by the student/team] | [Commit / PR link] |
| Ashrakat Mahmoud Mohamed | [To be completed by the student/team] | [Commit / PR link] |
| Fatma Ismail Abdellatif | [To be completed by the student/team] | [Commit / PR link] |
| Rana Mamdouh Mohamed | [To be completed by the student/team] | [Commit / PR link] |
| Mariam Mohamed Mohamed | [To be completed by the student/team] | [Commit / PR link] |

# 5. Methodology

## 5.1 Research and data workflow

The project uses the HHS state-level daily dataset. The raw file contains 81,335 rows and 135 columns in the supplied project run. The Texas series contains 1,376 valid daily observations spanning 15 July 2020 through 20 April 2024. The data-preparation workflow parses dates, filters TX, checks valid utilization values, sorts observations, and constructs calendar, ratio, and lag features.

## 5.2 Forecasting method

- Problem type: supervised time-series regression.
- Target: adult ICU utilization at *t + 7 days*.
- Selected ML candidate: Ridge Regression (default settings), selected among the required ML candidates by chronological training CV.
- Other required candidates: Random Forest Regressor and HistGradientBoosting Regressor.
- Validation: expanding TimeSeriesSplit with five folds and a seven-observation gap.
- Reference baseline: latest observed utilization at forecast origin. For an exact seven-day forecast horizon, it is identical to the seven-day seasonal-naïve value.
- Evaluation metrics: MAE, RMSE and R².

### Reported result from the executed revised notebook

| Model / Reference | CV MAE | Held-out Test MAE | Held-out Test RMSE | Test R² |
|---|---:|---:|---:|---:|
| Ridge Regression | 1.2345 pp | 1.2616 pp | 1.6464 pp | 0.3293 |
| Naïve reference | 1.1827 pp | 1.1227 pp | 1.5729 pp | 0.3879 |

Ridge is the best candidate among the three required ML algorithms in the current run; the fixed naïve reference has lower CV and test MAE. State this transparently in the defense.

## 5.3 Tools and technologies

| Layer | Technology |
|---|---|
| Frontend | React 18, Vite, Recharts, Lucide icons, responsive CSS |
| Backend | Python, FastAPI, Uvicorn, Pydantic |
| Database / ORM | SQLite for local demo; PostgreSQL for managed cloud deployment; SQLAlchemy 2 |
| Database migrations | Alembic |
| Authentication | Argon2 password hashing, JWT access cookie, rotating opaque refresh token |
| Machine Learning | pandas, NumPy, scikit-learn, saved Ridge pipeline, joblib |
| Real-time | WebSocket notifications |
| Background work | FastAPI background tasks for report generation |
| Testing | pytest, FastAPI TestClient, HTTPX |
| Deployment configuration | Vercel FastAPI Function, Neon PostgreSQL Marketplace integration, GitHub Actions CI workflow |

# 6. Database Design

The application uses a normalized relational schema with ten related entities. Foreign keys maintain referential integrity; indexes support common role, date, status, and ownership filters. SQLite is bundled for the local demonstration. The Vercel deployment uses Neon PostgreSQL provisioned through the Vercel Marketplace; the local SQLite file is retained for offline demonstration.

## 6.1 Entities

1. **users** — user identity, password hash, active status and role.
2. **refresh_tokens** — hashed refresh credentials, expiration and revocation.
3. **datasets** — source metadata, state, coverage period, and uploader.
4. **daily_observations** — daily utilization and operational source measures linked to a dataset.
5. **model_registry** — model family, selected status, validation/test scores and model metadata.
6. **backtest_predictions** — actual, Ridge and naïve values for each held-out forecast origin.
7. **forecast_runs** — user-created forecast runs linked to user, model and dataset.
8. **notifications** — persistent user notifications, read status and type.
9. **report_jobs** — queued/running/completed/failed report generation jobs.
10. **audit_logs** — recorded security-sensitive and administrative actions.

## 6.2 Entity-relationship diagram

![Database ERD](database_erd.png)

Editable diagram source: `database_erd.dot` and the Mermaid schema below.

```mermaid
erDiagram
    USERS ||--o{ REFRESH_TOKENS : owns
    USERS ||--o{ FORECAST_RUNS : creates
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ REPORT_JOBS : requests
    USERS ||--o{ AUDIT_LOGS : performs
    USERS ||--o{ DATASETS : uploads
    DATASETS ||--o{ DAILY_OBSERVATIONS : contains
    DATASETS ||--o{ FORECAST_RUNS : sources
    MODEL_REGISTRY ||--o{ BACKTEST_PREDICTIONS : evaluates
    MODEL_REGISTRY ||--o{ FORECAST_RUNS : generates

    USERS {
      int id PK
      string email UK
      string full_name
      string password_hash
      string role
      bool is_active
    }
    REFRESH_TOKENS {
      int id PK
      int user_id FK
      string token_hash UK
      datetime expires_at
      datetime revoked_at
    }
    DATASETS {
      int id PK
      string name
      string source
      string state
      int observation_count
      date start_date
      date end_date
      int uploaded_by_id FK
    }
    DAILY_OBSERVATIONS {
      int id PK
      int dataset_id FK
      string state
      date observed_on
      float adult_icu_utilization
      float utilization_coverage
      float total_staffed_adult_icu_beds
    }
    MODEL_REGISTRY {
      int id PK
      string name
      string family
      bool is_selected
      float cv_mae_pp
      float test_mae_pp
      text metadata_json
    }
    BACKTEST_PREDICTIONS {
      int id PK
      int model_id FK
      date origin_date
      date target_date
      float actual_utilization
      float predicted_utilization
      float naive_utilization
    }
    FORECAST_RUNS {
      int id PK
      int user_id FK
      int model_id FK
      int dataset_id FK
      date origin_date
      date target_date
      float ridge_prediction
      float naive_prediction
    }
    NOTIFICATIONS {
      int id PK
      int user_id FK
      string title
      bool is_read
    }
    REPORT_JOBS {
      int id PK
      int user_id FK
      string status
      string file_path
    }
    AUDIT_LOGS {
      int id PK
      int user_id FK
      string action
      string entity_type
      datetime created_at
    }
```

# 7. System Flowchart

![Application system flow](system_flow.png)

Editable diagram source: `system_flow.dot` and the Mermaid flowchart below.

```mermaid
flowchart TD
    A[User opens web application] --> B{Authenticated?}
    B -- No --> C[Login]
    C --> D[Argon2 password verification]
    D -->|Valid| E[Issue JWT and refresh cookie]
    D -->|Invalid| C
    B -- Yes --> F[Role-protected workspace]
    E --> F
    F --> G[React frontend calls /api/v1]
    G --> H[FastAPI validates request and role]
    H --> I[(Relational Database)]
    I --> J[Read Texas observations and model metadata]
    J --> K[Build lag/calendar/ratio features]
    K --> L[Saved Ridge pipeline predicts +7 days]
    L --> M[Persist forecast run and notification]
    M --> N[WebSocket pushes notification]
    F --> O[ICU Operations Manager / System Administrator CSV import]
    O --> P[Validate schema and utilization range]
    P --> I
    F --> Q[ICU Operations Manager / System Administrator requests report]
    Q --> R[Background report job]
    R --> I
    R --> S[CSV report saved]
    S --> N
```

# 8. Website Screenshots and Main Functions

> Replace the screenshot placeholders with clear screenshots captured from the final running app. Each figure should show the browser window, the relevant page, and readable labels. Do not use mock screenshots.

## 8.1 Login and role selection

[INSERT SCREENSHOT: Login screen with demo account roles]

## 8.2 Overview dashboard

[INSERT SCREENSHOT: Dashboard KPIs, utilization chart, reporting coverage, test forecast and CV comparison]

## 8.3 Forecast Lab

[INSERT SCREENSHOT: Selected forecast origin, +7 day target, Ridge/Naïve/Actual values, and saved run]

## 8.4 Model Evaluation

[INSERT SCREENSHOT: Ridge, Random Forest and HistGradientBoosting validation/test comparison]

## 8.5 Data & Operations

[INSERT SCREENSHOT: Source datasets, CSV import, observation filters, pagination and forecast history]

## 8.6 Reports and notifications

[INSERT SCREENSHOT: Completed background report, download link, and notification list]

## 8.7 System Administrator console

[INSERT SCREENSHOT: User roles and audit trail]

# 9. Conclusion & Future Work

ICU Capacity Intelligence integrates historical ICU capacity analytics and a seven-day forecast workflow into a database-backed full-stack application. It provides authenticated role-based access, persisted datasets and forecast runs, server-side filtering/pagination, CSV import, WebSocket notifications, and asynchronous report generation. The system deliberately compares the selected Ridge candidate against a fixed naïve reference and does not hide that the naïve method achieved lower MAE on the executed run.

Future work includes obtaining a current, authorized data feed; validating reporting publication delays; extending evaluation to more states or defensible facility-level data; adding forecast uncertainty intervals and calibration; moving uploads and reports to managed object storage; using a Redis-backed distributed rate limiter and task queue for multi-instance scaling; and completing production monitoring and security review.

---

## Final submission and folder checklist

- [ ] Replace the [TEAM ID] placeholder after confirming the official team number. Student names and IDs are already entered.
- [ ] Complete each contribution row using actual work and Git evidence.
- [ ] Capture real screenshots after running the final version.
- [ ] Add page numbers and verify Table of Contents and Table of Figures.
- [ ] Export the final report to PDF.
- [ ] Print the report in color and place it in a folder.
- [ ] Put project title, team number, student names and IDs on the folder cover.
- [ ] Submit the ZIP, source repository link, live HTTPS URL and three demo account credentials as requested by the course.
- [ ] Ensure every team member attends the assigned defense slot and can explain their code.
