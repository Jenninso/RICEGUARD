@echo off
setlocal
REM RiceGuard AI - start the FastAPI backend on the port declared in .env (default 8010).
cd /d "%~dp0"

set "PORT=8010"
if exist ".env" for /f "usebackq tokens=1,* delims==" %%A in (".env") do if /i "%%A"=="PORT" set "PORT=%%B"

echo Starting RiceGuard AI API on http://127.0.0.1:%PORT% ...

REM Refuse to start a second copy when the port is already taken.
for /f "tokens=5" %%P in ('netstat -ano -p tcp ^| findstr /r /c:"LISTENING" ^| findstr /c:":%PORT% "') do (
    echo Port %PORT% is already in use by PID %%P - the API appears to be running.
    echo Open http://127.0.0.1:%PORT%/api/health to confirm.
    goto :eof
)

REM Check the dependencies the backend actually needs before launching.
python -c "import fastapi, uvicorn, sqlalchemy, passlib, bcrypt" 1>nul 2>&1
if errorlevel 1 (
    echo ERROR: required packages are missing. Install them with:
    echo     python -m pip install -r requirements.txt
    goto :eof
)

if exist "api.log" del "api.log"
start "RiceGuard AI API" /min cmd /c "python -m uvicorn backend.main:app --host 0.0.0.0 --port %PORT% > api.log 2>&1"

REM Wait for the port to come up (max ~15s) so you know immediately if startup failed.
set /a TRIES=0
:waitloop
set /a TRIES+=1
for /f "tokens=5" %%P in ('netstat -ano -p tcp ^| findstr /r /c:"LISTENING" ^| findstr /c:":%PORT% "') do goto :ready
if %TRIES% GEQ 30 goto :failed
>nul timeout /t 1 /nobreak 2>nul || >nul ping -n 2 127.0.0.1
goto :waitloop

:ready
echo.
echo API is listening on port %PORT%.
echo API page: http://127.0.0.1:%PORT%/
echo API docs: http://127.0.0.1:%PORT%/api/docs
echo Health  : http://127.0.0.1:%PORT%/api/health
echo Frontend: http://localhost/MACHINELEARNING/frontend/index.php
echo Logs    : %~dp0api.log
echo.
echo The API keeps running in its own window (minimized). Stop it with:
echo     taskkill /f /im python.exe     (or close the "RiceGuard AI API" window)
endlocal
exit /b 0

:failed
echo.
echo ERROR: the API did not start listening on port %PORT%.
echo Last lines of api.log:
echo ---------------------------------------------
if exist "api.log" type "api.log"
echo ---------------------------------------------
echo Common causes: PostgreSQL is not running, missing packages, or a port conflict.
endlocal
exit /b 1
