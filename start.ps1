$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path ".venv\Scripts\python.exe")) { throw "Run setup.ps1 first." }
Write-Host "Starting StoryTellingEngine Test (Local) at http://0.0.0.0:8787" -ForegroundColor Cyan
Write-Host "Phone URL: http://192.168.1.89:8787"
Write-Host "Keep this PowerShell window open. Press Ctrl+C to stop."
$env:COQUI_TOS_AGREED = "1"
$env:STORY_MODEL = "qwen3:8b"
$env:STE_MAINTENANCE_FILE = Join-Path $PSScriptRoot "maintenance.json"
& ".venv\Scripts\python.exe" -m uvicorn app:app --host 0.0.0.0 --port 8787 --no-proxy-headers
