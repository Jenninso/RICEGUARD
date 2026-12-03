@echo off
setlocal
cd /d "%~dp0"
python -m app.launcher start
if errorlevel 1 pause
endlocal
