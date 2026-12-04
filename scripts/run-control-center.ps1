# Starts the Control Center on http://127.0.0.1:8777 (localhost only). Ctrl+C stops it.
# First time: python -m venv .venv ; .venv\Scripts\python -m pip install -r backend\requirements.txt
$root = (Resolve-Path "$PSScriptRoot\..").Path
Set-Location $root
Start-Process "http://127.0.0.1:8777"
& "$root\.venv\Scripts\python.exe" -m backend
