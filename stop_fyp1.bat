@echo off
rem Stops the FYP-I dashboard: the API and the website, wherever they were started (their ports are in
rem core\config.py), then removes the database container. Its data volume stays, so
rem start_fyp1.bat brings everything back quickly. Step F4; the work is done by
rem scripts\start_demo.py --stop.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo The Python environment is missing. In this folder, run these two commands once:
  echo   py -3.11 -m venv .venv
  echo   .venv\Scripts\python.exe -m pip install -r requirements.txt
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m scripts.start_demo --stop
pause
