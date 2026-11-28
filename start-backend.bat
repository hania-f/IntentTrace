@echo off
cd /d "%~dp0backend"
if exist env.bat call env.bat
if not exist .venv\Scripts\python.exe (
  echo Creating Python environment...
  python -m venv .venv || py -3 -m venv .venv
)
.venv\Scripts\python.exe -m pip install -q -r requirements.txt
.venv\Scripts\python.exe -m uvicorn main:app --port 8000
pause
