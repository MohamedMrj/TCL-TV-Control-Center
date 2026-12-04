# Starts the TCL TV Control Center on http://127.0.0.1:8777 (localhost only) and opens it in the browser.
# If it is already running, only opens the browser. Close this window (or Ctrl+C) to stop it.
# First-time setup: python -m venv .venv ; .venv\Scripts\python -m pip install -r backend\requirements.txt
$root = (Resolve-Path "$PSScriptRoot\..").Path
Set-Location $root
$Host.UI.RawUI.WindowTitle = 'TCL TV Control Center (close this window to stop)'
$url  = 'http://127.0.0.1:8777'
$py   = "$root\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) { Write-Host "Missing $py - run the first-time setup in this script's header." -ForegroundColor Red; Read-Host 'Press Enter'; exit 1 }

function Test-App { try { (Invoke-WebRequest "$url/api/status" -UseBasicParsing -TimeoutSec 3).StatusCode -eq 200 } catch { $false } }
if (Test-App) { Start-Process $url; Write-Host 'Control Center is already running - opened in browser.'; Start-Sleep 2; exit 0 }
if (Get-NetTCPConnection -LocalPort 8777 -State Listen -ErrorAction SilentlyContinue) {
    Write-Host 'Port 8777 is used by another program (not the Control Center). Not starting.' -ForegroundColor Red; Read-Host 'Press Enter'; exit 1 }

$job = Start-Job { param($py,$root) Set-Location $root; & $py -m backend 2>&1 } -ArgumentList $py,$root
for ($i = 0; $i -lt 40 -and -not (Test-App); $i++) { Start-Sleep -Milliseconds 500 }
if (Test-App) { Start-Process $url; Write-Host "Control Center running at $url"; Write-Host 'Keep this window open. Close it to stop.' }
else { Write-Host 'Server did not start:' -ForegroundColor Red }
try { while ($true) { Receive-Job $job; Start-Sleep 1; if ($job.State -ne 'Running') { Receive-Job $job; break } } }
finally {
    Stop-Job $job -ErrorAction SilentlyContinue
    # Stop only what listens on OUR port (plus its venv launcher parent); never other projects' Python processes.
    Get-NetTCPConnection -LocalPort 8777 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { taskkill /PID $_.OwningProcess /T /F | Out-Null }
    Remove-Job $job -Force -ErrorAction SilentlyContinue
}
