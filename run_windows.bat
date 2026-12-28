@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Activate your virtual environment first. See README.md
  pause
  exit /b 1
)
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
