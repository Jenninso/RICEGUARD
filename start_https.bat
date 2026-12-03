@echo off
REM RiceGuard AI - HTTPS server for Android phones (port 8443).
REM Runs next to the normal API on port 8010 (the PC keeps using 8010).
REM The phone opens https://<laptop-Wi-Fi-IP>:8443/login.php and can then install the app
REM and use the camera. Install certs\riceguard-ca.crt on the phone once (see scripts\https_setup.py).
cd /d "%~dp0"

echo Preparing HTTPS certificate for the current Wi-Fi IP...
python scripts\https_setup.py
if errorlevel 1 (
  echo.
  echo Could not create the certificate. Check the messages above.
  pause
  exit /b 1
)

echo.
echo Starting RiceGuard AI over HTTPS on port 8443. Keep this window open.
echo Close this window to stop the server.
echo.
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8443 --ssl-keyfile certs\server.key --ssl-certfile certs\server.crt
pause
