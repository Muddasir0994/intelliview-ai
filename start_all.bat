@echo off
cd /d %~dp0
start "IntelliView Backend" cmd /k "cd backend && .venv\Scripts\uvicorn app.main:app --host 0.0.0.0 --port 8000"
start "IntelliView Frontend" cmd /k "cd frontend && npm run dev"
echo Frontend http://localhost:5173 Backend http://localhost:8000 Docs http://localhost:8000/docs
