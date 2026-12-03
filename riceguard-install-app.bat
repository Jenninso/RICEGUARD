@echo off
setlocal
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
where python >nul 2>&1
if errorlevel 1 (
  echo Python was not found on PATH. Install Python 3, then run this again.
  pause
  exit /b 1
)
echo Building RiceGuard AI app for the current laptop IP...
python "%~dp0android\build_apk.py"
if errorlevel 1 (
  pause
  exit /b 1
)
python "%~dp0scripts\install_app_to_phone.py" --launch %*
set "RC=%ERRORLEVEL%"
pause
exit /b %RC%
