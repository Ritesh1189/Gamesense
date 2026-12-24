<#
  Runs every test (Python + client). Works from ANY folder:
    powershell -ExecutionPolicy Bypass -File C:\Gamesense\GameSense\test.ps1
  The Python tests take about five minutes.
#>
$root = $PSScriptRoot
$py   = Join-Path $root "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "Run setup.ps1 first." -ForegroundColor Yellow; exit 1
}
Push-Location $root
try {
    Write-Host "== Python tests (backend, game logic, API) ==" -ForegroundColor Cyan
    & $py -m pytest tests -q -p no:cacheprovider
    $pythonCode = $LASTEXITCODE
    Write-Host ""
    Write-Host "== Client tests ==" -ForegroundColor Cyan
    & node --test "tests/frontend/*.test.mjs"
    $nodeCode = $LASTEXITCODE
} finally { Pop-Location }
Write-Host ""
if ($pythonCode -eq 0 -and $nodeCode -eq 0) { Write-Host "ALL TESTS PASSED" -ForegroundColor Green; exit 0 }
Write-Host "SOME TESTS FAILED" -ForegroundColor Red; exit 1
