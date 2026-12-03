# RiceGuard AI — install as a Windows desktop application
# Creates Desktop + Start Menu shortcuts and verifies dependencies.

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

Write-Host "Installing RiceGuard AI desktop application..." -ForegroundColor Cyan
Write-Host "Project folder: $Root"

# --- Python check ---
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    Write-Host "ERROR: Python was not found on PATH." -ForegroundColor Red
    Write-Host "Install Python 3.11+ from https://www.python.org/downloads/ then re-run this installer."
    exit 1
}

$pyVer = & python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
Write-Host "Python: $pyVer ($($python.Source))"

# --- Dependencies ---
Write-Host "Installing Python packages from requirements.txt ..."
& python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: pip install failed." -ForegroundColor Red
    exit 1
}

# --- App icon (.ico from favicon) ---
$iconPath = Join-Path $Root "app\RiceGuardAI.ico"
$favicon = Join-Path $Root "frontend\assets\favicon.png"
Write-Host "Building application icon..."
& python -c @"
from pathlib import Path
from PIL import Image
src = Path(r'$favicon')
dst = Path(r'$iconPath')
dst.parent.mkdir(parents=True, exist_ok=True)
img = Image.open(src).convert('RGBA')
img.save(dst, format='ICO', sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])
print(dst)
"@

# --- Shortcuts ---
$desktop = [Environment]::GetFolderPath("Desktop")
$startMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\RiceGuard AI"
New-Item -ItemType Directory -Force -Path $startMenu | Out-Null

$wsh = New-Object -ComObject WScript.Shell

function New-RiceGuardShortcut {
    param(
        [string]$Path,
        [string]$TargetPath,
        [string]$Arguments,
        [string]$WorkingDirectory,
        [string]$IconLocation,
        [string]$Description
    )
    $sc = $wsh.CreateShortcut($Path)
    $sc.TargetPath = $TargetPath
    $sc.Arguments = $Arguments
    $sc.WorkingDirectory = $WorkingDirectory
    $sc.IconLocation = $IconLocation
    $sc.Description = $Description
    $sc.WindowStyle = 7  # minimized
    $sc.Save()
}

$pythonExe = (Get-Command python).Source
# Prefer pythonw.exe so the console stays hidden for the Start shortcut
$pythonw = Join-Path (Split-Path $pythonExe) "pythonw.exe"
if (-not (Test-Path $pythonw)) { $pythonw = $pythonExe }

$startArgs = "-m app.launcher start"
$stopArgs = "-m app.launcher stop"

New-RiceGuardShortcut `
    -Path (Join-Path $desktop "RiceGuard AI.lnk") `
    -TargetPath $pythonw `
    -Arguments $startArgs `
    -WorkingDirectory $Root `
    -IconLocation "$iconPath,0" `
    -Description "Start RiceGuard AI and open it in your browser"

New-RiceGuardShortcut `
    -Path (Join-Path $startMenu "RiceGuard AI.lnk") `
    -TargetPath $pythonw `
    -Arguments $startArgs `
    -WorkingDirectory $Root `
    -IconLocation "$iconPath,0" `
    -Description "Start RiceGuard AI and open it in your browser"

New-RiceGuardShortcut `
    -Path (Join-Path $startMenu "Stop RiceGuard AI.lnk") `
    -TargetPath $pythonExe `
    -Arguments $stopArgs `
    -WorkingDirectory $Root `
    -IconLocation "$iconPath,0" `
    -Description "Stop the RiceGuard AI background server"

# Also keep visible .bat launchers for troubleshooting
Copy-Item (Join-Path $Root "Start RiceGuard AI.bat") (Join-Path $startMenu "Start RiceGuard AI (console).bat") -Force

# --- Uninstaller helper ---
$uninstall = @"
@echo off
echo Removing RiceGuard AI desktop shortcuts...
del /q "%USERPROFILE%\Desktop\RiceGuard AI.lnk" 2>nul
rmdir /s /q "%APPDATA%\Microsoft\Windows\Start Menu\Programs\RiceGuard AI" 2>nul
echo Done. The project files in the htdocs folder were not deleted.
pause
"@
Set-Content -Path (Join-Path $Root "Uninstall RiceGuard AI.bat") -Value $uninstall -Encoding ASCII

Write-Host ""
Write-Host "Installation complete." -ForegroundColor Green
Write-Host "  Desktop shortcut : $desktop\RiceGuard AI.lnk"
Write-Host "  Start Menu       : $startMenu"
Write-Host "  Open the app     : double-click 'RiceGuard AI' on the Desktop"
Write-Host "  Or run           : python -m app.launcher start"
Write-Host ""
Write-Host "Default login accounts (from .env):"
Write-Host "  Admin  : admin / ChangeMe123!"
Write-Host "  Staff  : agristaff / Staff1234!"
Write-Host "  Farmer : farmer / Farmer123!"
