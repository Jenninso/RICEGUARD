@echo off
echo Removing RiceGuard AI desktop shortcuts...
del /q "%USERPROFILE%\Desktop\RiceGuard AI.lnk" 2>nul
rmdir /s /q "%APPDATA%\Microsoft\Windows\Start Menu\Programs\RiceGuard AI" 2>nul
echo Done. The project files in the htdocs folder were not deleted.
pause
