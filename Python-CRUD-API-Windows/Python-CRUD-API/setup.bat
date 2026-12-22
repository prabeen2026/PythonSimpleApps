@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto no_python
py -3 -c "import sys; assert sys.version_info >= (3, 10)" >nul 2>nul
if errorlevel 1 goto no_python
if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install -r requirements-dev.txt
if errorlevel 1 goto failed
echo Setup complete. Run start.bat to launch the API.
pause
exit /b 0
:no_python
echo Python 3.10 or newer with the Python launcher is required.
echo Download it from https://www.python.org/downloads/windows/
pause
exit /b 1
:failed
echo Setup failed. Check the error above and your internet connection.
pause
exit /b 1
