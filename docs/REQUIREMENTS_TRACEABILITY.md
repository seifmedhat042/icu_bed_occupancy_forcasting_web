# Requirements Traceability — ICU Capacity Intelligence

This matrix combines the team's written submission checklist and the uploaded **Full-Stack Web Programming Capstone Project — Technical Specification, Six-Month Milestone Schedule, and Assessment Rubric** (Level 3 Computer Science, 4 pages).

## A. Written project demo and submission checklist

| Requirement | Implementation / evidence | Current status |
|---|---|---|
| Live demo of main project functions | Authenticated Overview, Forecast Lab, Model Evaluation, Data & Operations screens | Implemented locally; rehearse before defense |
| Database contains sample data | Bundled `backend/data/icu_capacity_demo.db`, seeded users, 1,376 observations, models, 274 backtest records, 4 saved runs, 1 completed downloadable report, and notifications | Implemented |
| Front-End | React + Vite + Recharts responsive UI | Implemented; local npm build still needs to be run after dependency install |
| Back-End | FastAPI versioned REST API under `/api/v1` | Implemented |
| Database: store and retrieve | SQLAlchemy ORM; SQLite local DB; PostgreSQL URL support for cloud | Implemented locally; configure managed PostgreSQL for production |
| Compressed ZIP with source and DB | `TeamID_ProjectName.zip`; includes source, model files, CSV, SQLite DB, seed data, README and report template | Packaged; rename the placeholders with the actual team ID and approved project name before submission |
| README with test account credentials | Root `README.md` | Implemented |
| Report in specified order | `docs/PROJECT_REPORT_TEMPLATE.md` includes required sequence and placeholders | Draft template; student identities, contribution, and real screenshots must be added |
| Printed color report and PDF copy | Print/submit checklist included in report template | Team action required |
| Folder cover details | Cover-page placeholders in report template | Team action required |
| All members attend / assigned slot | Defense checklist | Team action required |

## B. Uploaded Level 3 capstone PDF

| PDF requirement | Evidence in this project | Status / caveat |
|---|---|---|
| React-style component architecture, client-side navigation, protected route | React components, in-app SPA navigation, authenticated application gate and role-aware navigation | Implemented |
| Responsive 1440 / 768 / 375 viewports and keyboard accessibility | Responsive CSS breakpoints, semantic labels, focus-visible styling, responsive tables | Implemented in source; perform final device/browser QA |
| Interactive dashboard, pagination, multi-criteria filters, validation | Dashboard charts; paginated observations and runs; date/utilization filters; validated forms | Implemented |
| REST API versioning and centralized error responses | `/api/v1`; FastAPI validation and HTTP exceptions | Implemented |
| Secure registration/login; salted password hashing; JWT and refresh rotation | Argon2 password hashes; signed short-lived JWT in HttpOnly cookie; hashed, rotating refresh token in DB | Implemented |
| Three distinct roles with backend enforcement | `super_admin` (System Administrator), `staff` (ICU Operations Manager), `user` (Clinical Viewer); role dependencies on APIs and role-aware navigation | Implemented |
| Three advanced non-trivial workflows | WebSocket notifications; background report generation; CSV upload/validation/import | Implemented |
| 6–8 normalized entities with relationships | 10 related relational entities (see schema/ERD) | Implemented |
| Foreign keys, migrations, seed scripts, indexes | SQLAlchemy FK/unique/index definitions; Alembic initial migration; deterministic seed script | Implemented; verify upgrade on target cloud DB |
| OWASP-aligned basics, ORM parameterization, XSS handling, CORS, env secrets, rate limits | SQLAlchemy ORM; React escaping; configurable CORS; secrets in environment; request rate limiter; secure cookies | Implemented baseline; conduct deployment security review before production |
| 15+ automated tests | `tests/test_api.py` | 40 backend API integration tests passing locally; add/run browser-level UI tests during final frontend QA |
| Git hosting, branches, PRs, balanced contribution history | CI workflow included | Team must create repository, branch, commit and PR history |
| Managed cloud database and HTTPS deployment | Render Blueprint provisions web service + managed PostgreSQL + persistent disk | Deployment config included; actual cloud deployment requires team's account and successful environment setup |
| CI/CD and health endpoint | GitHub Actions checks; Render auto-deploy blueprint; `/api/health` and `/api/v1/health` | Config included; connect repository and verify deploy |
| OpenAPI / Swagger docs | FastAPI `/docs` and `/openapi.json` | Implemented |

## C. Important boundary

The model is a retrospective Texas state-level forecasting prototype. The supplied HHS series ends on 2024-04-20. It is not a live census, hospital-specific model, patient-level tool, validated clinical alert, or automated bed allocation system. The application preserves the notebook result that the fixed naïve reference outperformed Ridge on the evaluated CV and held-out test windows.

## D. Items that cannot be completed from the files alone

1. Team ID, actual student names and university IDs, and per-student contribution records.
2. GitHub/GitLab repository creation and real commit/PR history.
3. Cloud provider account, production secrets, managed database provisioning, DNS/domain, and live HTTPS URL.
4. Final browser screenshots captured from the team's deployed build and a defense rehearsal.

The frontend npm install/build was not completed in this offline preparation environment; run `npm install`, frontend tests (if added by the team), and `npm run build` on a network-connected laptop. Do not mark the cloud deployment or final report as complete until those actions have been performed and verified.
