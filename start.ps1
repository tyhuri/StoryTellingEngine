$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path ".venv\Scripts\python.exe")) { throw "Run setup.ps1 first." }
Write-Host "Starting XTTS web app at http://0.0.0.0:8787" -ForegroundColor Cyan
Write-Host "Phone URL: http://192.168.1.89:8787"
Write-Host "Keep this PowerShell window open. Press Ctrl+C to stop."
$env:COQUI_TOS_AGREED = "1"
$env:STORY_MODEL = "qwen3:8b"
& ".venv\Scripts\python.exe" -m uvicorn app:app --host 0.0.0.0 --port 8787

[executed on device: DESKTOP-8R8F2QC (2f3a2701-f849-4861-bbe4-270bdf22fdda)]