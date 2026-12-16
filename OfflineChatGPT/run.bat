@echo off
cd /d "%~dp0"
py app.py
if errorlevel 1 (
    echo.
    echo Could not start the app. Install Python 3.10 or newer and enable the Python Launcher.
    pause
)
