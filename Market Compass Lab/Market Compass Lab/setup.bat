@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto use_python
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)"
goto checked
:use_python
python -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)"
:checked
if errorlevel 1 goto missing
if not exist data mkdir data
echo Market Compass Lab is ready to start.
echo Double-click start.bat to open the dashboard.
pause
exit /b 0
:missing
echo Python 3.10 or newer was not found.
echo Install Python from https://www.python.org/downloads/windows/
echo Then run setup.bat again.
pause
exit /b 1
