@echo off
REM Starts the Aankdo API on http://localhost:8000 (first run installs packages)
cd /d "%~dp0backend"
if not exist .venv (
  echo Creating Python virtual environment...
  python -m venv .venv
  call .venv\Scripts\activate.bat
  pip install -r requirements-dev.txt
) else (
  call .venv\Scripts\activate.bat
)
if not exist .env copy .env.example .env
uvicorn app.main:app --reload --port 8000
