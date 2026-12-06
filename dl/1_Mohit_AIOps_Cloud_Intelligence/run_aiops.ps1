$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$ProjectPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $ProjectPython)) { $ProjectPython = 'python' }
Write-Host 'Cloud Telemetry Lab: http://127.0.0.1:5001'
& $ProjectPython -m uvicorn service:app --app-dir src --host 127.0.0.1 --port 5001 --reload --reload-dir src
