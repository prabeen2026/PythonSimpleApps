@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto use_python
py -3 app.py
goto finished
:use_python
python app.py
:finished
if errorlevel 1 echo Check that Python 3.10 or newer is installed and port 8010 is free.
pause
