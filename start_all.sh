#!/usr/bin/env bash
cd "$(dirname "$0")"
mkdir -p uploads logs
(cd backend && exec ../backend/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000) > logs/backend.log 2>&1 &
echo $! > logs/backend.pid
(cd frontend && exec npm run dev) > logs/frontend.log 2>&1 &
echo $! > logs/frontend.pid
echo "Frontend http://localhost:5173  Backend http://localhost:8000  Docs http://localhost:8000/docs"
