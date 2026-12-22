@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto no_python
py -3 -c "import sys, tkinter; assert sys.version_info >= (3, 10)" >nul 2>nul
if errorlevel 1 goto no_python
if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo.
echo Setup complete. Double-click start.bat to open OfficeDesk.
pause
exit /b 0
:no_python
echo Python 3.10 or newer with Tkinter was not found.
echo Install Python from https://www.python.org/downloads/windows/ and try again.
pause
exit /b 1
:failed
echo Setup failed. Check your internet connection and the error above.
pause
exit /b 1
