@echo off
rem Starts the FYP-I dashboard (database, API and website), then the browser, using scripts\start_demo.py.
rem Ctrl+C in this window stops the API and the website; stop_fyp1.bat stops everything, the database too.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo The Python environment is missing. In this folder, run these two commands once:
  echo   py -3.11 -m venv .venv
  echo   .venv\Scripts\python.exe -m pip install -r requirements.txt
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m scripts.start_demo %*
pause
