<#
  Starts GameSense (backend on port 5000, website on port 5173) and opens the browser. Works from ANY folder:
    powershell -ExecutionPolicy Bypass -File C:\Gamesense\GameSense\start.ps1

  Anything already running on those ports is reused, not started twice.
  Options: -NoBrowser (do not open the browser), -Hidden (no extra windows).
#>
param([switch]$NoBrowser, [switch]$Hidden)
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$py   = Join-Path $root "backend\.venv\Scripts\python.exe"

if (-not (Test-Path $py) -or -not (Test-Path (Join-Path $root "frontend\node_modules"))) {
    Write-Host "Setup has not been run yet. Run this first:" -ForegroundColor Yellow
    Write-Host "  powershell -ExecutionPolicy Bypass -File `"$root\setup.ps1`""
    exit 1
}

function Test-Port($port) { [bool](Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) }
function Wait-Ready($test) {
    # Poll for up to 60 seconds. (Use 127.0.0.1, not "localhost": on Windows PowerShell "localhost" can take
    # ~2 seconds to resolve because IPv6 is tried first.)
    $sw = [Diagnostics.Stopwatch]::StartNew()
    while ($sw.Elapsed.TotalSeconds -lt 60) {
        if (& $test) { return $true }
        Start-Sleep -Seconds 1
    }
    return $false
}
$style = if ($Hidden) { "Hidden" } else { "Normal" }

if (Test-Port 5000) {
    Write-Host "Backend is already running on port 5000 - reusing it."
} else {
    Write-Host "Starting the backend..."
    $cmd = "`$Host.UI.RawUI.WindowTitle = 'GameSense backend (port 5000)'; Set-Location '$root\backend'; & '$py' run.py"
    Start-Process powershell -WindowStyle $style -ArgumentList "-NoExit", "-Command", $cmd
}

if (Test-Port 5173) {
    Write-Host "Website is already running on port 5173 - reusing it."
} else {
    Write-Host "Starting the website..."
    $cmd = "`$Host.UI.RawUI.WindowTitle = 'GameSense website (port 5173)'; Set-Location '$root\frontend'; npm run dev"
    Start-Process powershell -WindowStyle $style -ArgumentList "-NoExit", "-Command", $cmd
}

$backendOk  = Wait-Ready { try { (Invoke-WebRequest "http://127.0.0.1:5000/api/health" -UseBasicParsing -TimeoutSec 5).StatusCode -eq 200 } catch { $false } }
$frontendOk = Wait-Ready { Test-Port 5173 }
if (-not $backendOk)  { Write-Host "The backend did not start. Look at the 'GameSense backend' window for the error." -ForegroundColor Red }
if (-not $frontendOk) { Write-Host "The website did not start. Look at the 'GameSense website' window for the error." -ForegroundColor Red }
if (-not ($backendOk -and $frontendOk)) { exit 1 }

Write-Host ""
Write-Host "GameSense is running:" -ForegroundColor Green
Write-Host "  Website : http://localhost:5173"
Write-Host "  Backend : http://localhost:5000/api/health"
Write-Host "To stop it:  powershell -ExecutionPolicy Bypass -File `"$root\stop.ps1`""
if (-not $NoBrowser) { Start-Process "http://localhost:5173" }
