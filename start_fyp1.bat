@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo The Python environment is missing. In this folder, run these two commands once:
  echo   py -3.11 -m venv .venv
  echo   .venv\Scripts\python.exe -m pip install -r requirements.txt
  pause
  exit /b 1
)
if not exist ".env" (
  echo The settings file .env is missing.
  echo Copy .env.example, name the copy .env, and replace CHANGE_ME in both places with your own password.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m scripts.start_dashboard %*
pause
