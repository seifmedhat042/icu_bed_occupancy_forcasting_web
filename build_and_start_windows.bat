@echo off
setlocal
cd /d "%~dp0"

rem Keep local development isolated from the production Neon database.
set "DATABASE_URL=sqlite:///backend/data/icu_capacity_demo.db"
set "COOKIE_SECURE=false"
if not exist ".venv\Scripts\python.exe" (
  echo Run setup_windows.bat first.
  pause
  exit /b 1
)
if not exist "frontend\node_modules" (
  echo Frontend dependencies are missing. Run setup_windows.bat first.
  pause
  exit /b 1
)
cd frontend
call npm run build
if errorlevel 1 (
  echo Frontend build failed.
  pause
  exit /b 1
)
cd ..
start "ICU Capacity Intelligence" /D "%~dp0" cmd /k ".venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000"
timeout /t 3 /nobreak >nul
start "" "http://127.0.0.1:8000"
