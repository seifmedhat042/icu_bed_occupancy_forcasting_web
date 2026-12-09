@echo off
setlocal EnableExtensions
cd /d "%~dp0"

rem Always use the laptop-local SQLite database for Windows setup.
set "DATABASE_URL=sqlite:///backend/data/icu_capacity_demo.db"
set "COOKIE_SECURE=false"

echo ============================================================
echo ICU CAPACITY INTELLIGENCE - FIRST TIME SETUP
echo ============================================================

if not exist ".venv\Scripts\python.exe" (
  echo [1/6] Checking Python installation...
  where python >nul 2>&1
  if errorlevel 1 (
    echo ERROR: Python command was not found.
    echo Install Python 3.11, 3.12, or 3.13 from https://www.python.org/downloads/windows/
    echo During installation, enable "Add python.exe to PATH".
    pause
    exit /b 1
  )
  python -c "import sys; print('Detected:', sys.version.split()[0]); sys.exit(0 if (3,11) <= sys.version_info[:2] <= (3,13) else 1)"
  if errorlevel 1 (
    echo ERROR: This project requires Python 3.11, 3.12, or 3.13.
    pause
    exit /b 1
  )
  echo [2/6] Creating the local Python environment...
  python -m venv .venv
  if errorlevel 1 (
    echo ERROR: Could not create .venv.
    pause
    exit /b 1
  )
) else (
  echo [1/6] Existing Python virtual environment found.
  echo [2/6] Reusing .venv.
)

echo [3/6] Installing backend packages...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 (
  echo ERROR: pip upgrade failed. Check your internet connection and retry.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
if errorlevel 1 (
  echo ERROR: Backend dependency installation failed.
  pause
  exit /b 1
)

echo [4/6] Installing frontend packages...
where npm >nul 2>&1
if errorlevel 1 (
  echo ERROR: npm was not found. Install Node.js LTS from https://nodejs.org/ then reopen VS Code.
  pause
  exit /b 1
)
pushd frontend
call npm install
if errorlevel 1 (
  popd
  echo ERROR: Frontend dependency installation failed. Check your internet connection and retry.
  pause
  exit /b 1
)
popd

echo [5/6] Applying database migrations...
".venv\Scripts\python.exe" -m alembic upgrade head
if errorlevel 1 (
  echo ERROR: Database migration failed.
  pause
  exit /b 1
)

echo [6/6] Creating and seeding the local SQLite demo database...
".venv\Scripts\python.exe" -m backend.seed_database
if errorlevel 1 (
  echo ERROR: Database setup failed. Confirm backend\data and backend\artifacts exist.
  pause
  exit /b 1
)

echo.
echo SETUP COMPLETE.
echo The local SQLite database is ready with sample data and demo accounts.
echo Next: double-click start_windows.bat.
echo.
pause
