@echo off
setlocal
"%~dp0.venv\Scripts\python.exe" "%~dp0login.py"
set "login_exit=%errorlevel%"
pause
exit /b %login_exit%
