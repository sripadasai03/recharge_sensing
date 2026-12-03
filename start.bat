@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
 echo First run setup.bat.
 pause
 exit /b 1
)
start "ReChargeSense API" cmd /k ".venv\Scripts\python.exe -m uvicorn backend.main:app --reload --port 8000"
start "ReChargeSense Website" /D "%~dp0frontend" cmd /k "npm run dev"
echo Open http://localhost:5173 in your browser.
pause
