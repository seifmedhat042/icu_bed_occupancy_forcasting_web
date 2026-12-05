# Deploy ICU Capacity Intelligence to Vercel

This package uses **one Vercel deployment** for both the React frontend and FastAPI API. FastAPI serves the compiled React app from `frontend/dist`, so the browser and API share one HTTPS origin. This avoids cross-site authentication-cookie problems.

The production database is **PostgreSQL hosted by Neon through the Vercel Marketplace**. Do not use the bundled SQLite database in production: Vercel Functions have a read-only filesystem except for temporary `/tmp` storage.

## Architecture

- Vercel: React/Vite static build served by the FastAPI application, plus the FastAPI Python Function.
- Neon PostgreSQL: persistent relational database.
- `backend/artifacts/`: the trained Ridge pipeline and model metadata, bundled into the Function.
- Uploaded CSV rows and generated report content: persisted in PostgreSQL; no dependence on a local upload/report folder.

## 1. Create the Neon database

1. Sign in to Vercel.
2. Open **Storage / Marketplace** and add a PostgreSQL provider such as Neon.
3. Create a database and copy the **pooled** connection string. It should be a PostgreSQL URL and include SSL configuration such as `sslmode=require`.
4. Keep the connection string private. Do not commit it to Git or paste it into a public chat.

Vercel's former Vercel Postgres product is no longer offered as a standalone new database; new PostgreSQL databases are connected through Marketplace integrations.

## 2. Seed the cloud database once from your Windows laptop

Use the same project folder you will push to GitHub. Make sure Python dependencies are installed (`setup_windows.bat` already does this).

Open PowerShell in the project root and run:

```powershell
$env:DATABASE_URL = Read-Host "Paste the Neon pooled DATABASE_URL"
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m backend.seed_database
Remove-Item Env:DATABASE_URL
```

This creates the schema and imports the HHS Texas observations, model comparison records, held-out predictions, demo accounts, sample forecast history, and sample report into Neon. Do this **once** per new database. Do not use `--force` against a database containing data you need to keep.

If PowerShell reports a database connection error, check that the URL is the Neon pooled URL, includes `sslmode=require`, and that the database allows connections from your current network.

## 3. Push the project to GitHub

1. Create a new GitHub repository for the project.
2. Push the **contents of this project folder** to the repository root. Do not push `.venv`, `frontend/node_modules`, `.env`, `.env.local`, or any database password.
3. Keep `backend/data/COVID-19_Reported_Patient_Impact_and_Hospital_Capacity_by_State_Timeseries_20261017.csv` in the repository if you want the project to remain reproducible and re-seedable from the source CSV. It is approximately 57 MB; GitHub's single-file limit is 100 MB.

## 4. Import into Vercel

1. In Vercel choose **Add New → Project** and import the GitHub repository.
2. Set **Root Directory** to `./` (the repository root), not `frontend`.
3. Use the **FastAPI** framework preset. The repository includes a root `index.py` exporting `backend.main:app` and `vercel.json` with the frontend build command.
4. Do not set a separate Output Directory. FastAPI serves `frontend/dist` after the Vite build.
5. Add the following environment variables for **Production**, and also Preview if you plan to test preview deployments:

| Variable | Value |
|---|---|
| `DATABASE_URL` | Neon pooled PostgreSQL connection string |
| `JWT_SECRET_KEY` | A new random secret of at least 32 characters; generate one privately |
| `COOKIE_SECURE` | `true` |
| `SEED_DATABASE` | `false` |
| `RUN_DB_INIT` | `false` |
| `PERSISTENT_STORAGE_DIR` | `/tmp/icu-capacity` |

Do not set `VITE_API_URL`: the frontend and API share the same origin and it should use `window.location.origin`.

6. Deploy. The configured build command installs the frontend packages and runs `vite build`. The Vercel Python Function bundles the API, model artifact and `frontend/dist` assets.

## 5. Verify the deployment

After deployment, open these routes on the Vercel domain:

- `/` — login screen / application.
- `/api/health` — should return `status: ok`, `database: connected`, `api_version: v1`.
- `/docs` — FastAPI Swagger documentation.

Sign in with the seeded demo accounts from `README.md`. Test all three roles, run one forecast, generate a report as Admin or Operations Manager, and download the report. The database must remain seeded after a redeploy.

## Important Vercel notes

- The Vercel Python runtime is a Function, not a long-running VM. The application is configured to skip schema creation and **not to re-seed** on each cold start; apply schema migrations before deployment. The Neon database is seeded separately in step 2.
- Vercel Functions have a request body limit. This build limits dataset CSV uploads to 4 MB so uploads fail with a clear validation error rather than an opaque platform 413. Larger CSVs need a direct-to-object-storage upload flow (for example Vercel Blob) or a separately hosted API.
- The app writes uploaded observations and generated report CSV content to PostgreSQL. It does not rely on the function's temporary filesystem for durable data.
- WebSocket notifications are supported by Vercel Functions, but in-memory connection state is local to a Function instance. The notification records are also persisted in PostgreSQL, so users can refresh the notifications list; cross-instance real-time fan-out at higher scale should use a shared service such as Redis.
- This is an academic retrospective state-level forecasting prototype, not a live hospital census or clinical decision-support system.

## Local development remains unchanged

Run `setup_windows.bat`, then `start_windows.bat`. Local mode continues to use the included SQLite demonstration database and the Vite development server.
## Dependency file note

The repository-root `requirements.txt` intentionally contains a flattened copy of `backend/requirements.txt`. Vercel reads the root file for its Python Function; do not replace it with a nested `-r backend/requirements.txt` include. If runtime dependencies change, update both files and keep their package pins in sync.
