<#
  GameSense one-time setup. Safe to run again. Works from ANY folder:
    powershell -ExecutionPolicy Bypass -File C:\Gamesense\GameSense\setup.ps1

  It: creates the Python environment, installs packages, writes backend\.env with fresh random secrets,
  creates the database and demo data, and installs the frontend packages.
#>
$ErrorActionPreference = "Stop"
$root     = $PSScriptRoot
$backend  = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"
$venv     = Join-Path $backend ".venv"
$py       = Join-Path $venv "Scripts\python.exe"

function Step($n, $text) { Write-Host ""; Write-Host "[$n/4] $text" -ForegroundColor Cyan }
function Check($what)    { if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: $what" -ForegroundColor Red; exit 1 } }

foreach ($tool in @("node", "npm")) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        Write-Host "Missing '$tool'. Install Node.js 18+ from https://nodejs.org and run this again." -ForegroundColor Red; exit 1
    }
}

Step 1 "Python environment and packages"
if (-not (Test-Path $py)) {
    if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
        Write-Host "Missing 'python'. Install Python 3.11+ from https://python.org (tick 'Add to PATH') and run this again." -ForegroundColor Red; exit 1
    }
    & python -m venv $venv
    Check "creating the Python environment"
} else {
    Write-Host "Python environment already exists - reusing it."
}
& $py -m pip install --quiet --disable-pip-version-check -r (Join-Path $backend "requirements.txt")
Check "installing Python packages"

Step 2 "Settings file (backend\.env)"
function New-Secret { (& $py -c "import secrets; print(secrets.token_hex(32))").Trim() }
$envFile = Join-Path $backend ".env"
if (-not (Test-Path $envFile)) {
    $lines = @(
        "FLASK_ENV=development",
        "SECRET_KEY=$(New-Secret)",
        "JWT_SECRET_KEY=$(New-Secret)",
        "CORS_ORIGINS=http://localhost:5173",
        "JWT_ACCESS_MINUTES=60",
        "# Address printed in each report's QR code. Set it to your real website address when you deploy.",
        "# PUBLIC_BASE_URL=http://localhost:5173",
        "# Uncomment and edit to use PostgreSQL. Left commented, a local SQLite file is used.",
        "# DATABASE_URL=postgresql+psycopg2://gamesense:password@localhost:5432/gamesense"
    )
    Set-Content -Path $envFile -Value $lines -Encoding ASCII
    Write-Host "Created .env with new random secrets."
} else {
    # Replace only the placeholder secrets copied from .env.example; never touch anything you set yourself.
    $changed = $false
    $new = foreach ($line in (Get-Content $envFile)) {
        if ($line -match '^SECRET_KEY=change-me') { $changed = $true; "SECRET_KEY=$(New-Secret)" }
        elseif ($line -match '^JWT_SECRET_KEY=change-me') { $changed = $true; "JWT_SECRET_KEY=$(New-Secret)" }
        else { $line }
    }
    if ($changed) { Set-Content -Path $envFile -Value $new -Encoding ASCII; Write-Host "Replaced placeholder secrets in .env with random ones." }
    else { Write-Host ".env already has your own secrets - left unchanged." }
}

Step 3 "Database and demo data"
$env:FLASK_APP = "run.py"
Push-Location $backend
try {
    & $py -m flask db upgrade
    Check "creating the database tables"
    & $py scripts\seed_dev.py
    Check "adding demo data"
} finally { Pop-Location }

Step 4 "Frontend packages (this can take a minute)"
Push-Location $frontend
try {
    & npm install --no-audit --no-fund
    Check "installing frontend packages"
} finally { Pop-Location }

Write-Host ""
Write-Host "Setup finished." -ForegroundColor Green
Write-Host "Start the website with:"
Write-Host "  powershell -ExecutionPolicy Bypass -File `"$root\start.ps1`""
