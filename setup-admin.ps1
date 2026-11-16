$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path ".venv\Scripts\python.exe")) { throw "Run setup.ps1 first." }
$env:STE_ENV = "production"
$env:STE_DATA_DIR = Join-Path $PSScriptRoot "data-prod"
$env:STE_ADMIN_EMAIL = "petroczi.gyorgy@gmail.com"
& ".venv\Scripts\python.exe" "provision_admin.py"
