@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
 echo Run setup.bat first.
 pause
 exit /b 1
)
if exist data\real_sites.geojson (
 echo Updating soil and rock information for your existing scored map...
 .venv\Scripts\python.exe -m geospatial.refresh
) else (
 echo Building the Hyderabad maps and adding available factors...
 .venv\Scripts\python.exe -m geospatial.prepare
)
echo.
pause
