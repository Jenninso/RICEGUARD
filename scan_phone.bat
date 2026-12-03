@echo off
setlocal
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
where python >nul 2>&1
if errorlevel 1 (
  echo Python was not found on PATH. Install Python 3, then run this again.
  exit /b 1
)
python "%~dp0scripts\scan_phone.py" %*
set "RC=%ERRORLEVEL%"
exit /b %RC%
