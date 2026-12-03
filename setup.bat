@echo off
cd /d "%~dp0"
echo Installing Python packages...
if not exist .venv\Scripts\python.exe python -m venv .venv
if not exist .venv\Scripts\python.exe (
 echo Python is not installed correctly.
 pause
 exit /b 1
)
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 (echo Python setup failed.& pause& exit /b 1)
echo.
echo Installing website packages...
cd frontend
call npm install
if errorlevel 1 (echo Website setup failed.& pause& exit /b 1)
cd ..
echo Setup complete. Run data.bat next.
pause
