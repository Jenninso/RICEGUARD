@echo off
REM RiceGuard AI - allow phones on the same Wi-Fi to reach the HTTPS server on port 8443.
REM Right-click this file and choose "Run as administrator" (one time only).

net session >nul 2>&1
if errorlevel 1 (
  echo This needs administrator rights.
  echo Right-click allow_https_8443.bat and choose "Run as administrator".
  echo.
  pause
  exit /b 1
)

netsh advfirewall firewall delete rule name="RiceGuard HTTPS 8443" >nul 2>&1
netsh advfirewall firewall add rule name="RiceGuard HTTPS 8443" dir=in action=allow protocol=TCP localport=8443 profile=any
echo.
echo Done. Phones on this Wi-Fi can now reach https://YOUR-LAN-IP:8443
pause
