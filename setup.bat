@echo off
cd /d %~dp0
python -m venv backend\.venv
backend\.venv\Scripts\pip install -r backend\requirements.txt
cd frontend && npm install
echo Setup complete. Run start_all.bat
