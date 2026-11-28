@echo off
rem Starts the FYP-I dashboard: the database (Docker), the API and the website, then the browser.
rem Double-click this file (or run it in a terminal). Press Ctrl+C in this window to stop the API and the
rem website; stop_fyp1.bat stops everything, the database too. Step F4; the work is done by
rem scripts\start_demo.py.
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
