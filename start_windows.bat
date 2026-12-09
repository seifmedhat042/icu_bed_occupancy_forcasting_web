@echo off
setlocal EnableExtensions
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
  echo Frontend packages are missing. Run setup_windows.bat first.
  pause
  exit /b 1
)

for /f "tokens=5" %%P in ('netstat -ano ^| findstr /R /C:":8000 .*LISTENING"') do set API_PID=%%P
if defined API_PID (
  echo WARNING: Port 8000 may already be in use. Close the old backend window first.
)
for /f "tokens=5" %%P in ('netstat -ano ^| findstr /R /C:":5173 .*LISTENING"') do set VITE_PID=%%P
if defined VITE_PID (
  echo WARNING: Port 5173 may already be in use. Close the old Vite window first.
)

start "ICU API - FastAPI" /D "%~dp0" cmd /k ""%~dp0.venv\Scripts\python.exe" -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000"
start "ICU Web App - Vite" /D "%~dp0frontend" cmd /k "npm run dev -- --host 0.0.0.0"

echo.
echo ============================================================
echo ICU CAPACITY INTELLIGENCE IS STARTING
echo Frontend: http://localhost:5173
echo Backend:  http://127.0.0.1:8000/docs
echo API calls from phones/laptops on your Wi-Fi are proxied by Vite.
echo Keep BOTH opened terminal windows running.
echo ============================================================

timeout /t 5 /nobreak >nul
start "" "http://localhost:5173"
