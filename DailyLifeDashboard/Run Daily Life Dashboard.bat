@echo off
setlocal
cd /d "%~dp0"
py -3 app.py
if errorlevel 1 (
  echo.
  echo Could not start the app. Install Python 3 from https://www.python.org/downloads/windows/ and enable "Add python.exe to PATH", then try again.
  pause
)
