@echo off
REM One-click installer wrapper for RiceGuard AI desktop app
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install_desktop_app.ps1"
if errorlevel 1 (
  echo.
  echo Install failed.
  pause
  exit /b 1
)
echo.
echo Press any key to start RiceGuard AI now...
pause >nul
python -m app.launcher start
if errorlevel 1 pause
