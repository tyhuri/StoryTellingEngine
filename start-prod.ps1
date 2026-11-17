$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path ".venv\Scripts\python.exe")) { throw "Run setup.ps1 first." }
$env:STE_ENV = "production"
$env:STE_DATA_DIR = Join-Path $PSScriptRoot "data-prod"
$env:STE_MAINTENANCE_FILE = Join-Path $PSScriptRoot "maintenance.json"
$env:COQUI_TOS_AGREED = "1"
$env:STORY_MODEL = "qwen3:8b"
Write-Host "Starting StoryTellingEngine Production (Live) on http://127.0.0.1:8788" -ForegroundColor Cyan
& ".venv\Scripts\python.exe" -m uvicorn app:app --host 127.0.0.1 --port 8788 --no-proxy-headers
