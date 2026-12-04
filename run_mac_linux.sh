#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
source .venv/bin/activate
pip install -r backend/requirements.txt
python -m backend.seed_database

if [ ! -d "frontend/node_modules" ]; then
  (cd frontend && npm install)
fi

python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000 &
API_PID=$!
trap 'kill $API_PID 2>/dev/null || true' EXIT
cd frontend
npm run dev
