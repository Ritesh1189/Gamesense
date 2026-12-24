<#
  Stops GameSense (whatever is listening on the backend and website ports). Works from ANY folder:
    powershell -ExecutionPolicy Bypass -File C:\Gamesense\GameSense\stop.ps1
#>
param([int[]]$Ports = @(5000, 5173))
$found = $false
foreach ($port in $Ports) {
    $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    foreach ($c in $conns) {
        Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
        Write-Host "Stopped the program using port $port."
        $found = $true
    }
}
if (-not $found) { Write-Host "Nothing was running on ports $($Ports -join ', ')." }
