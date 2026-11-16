# Create a local production-only StoryTellingEngine backup.
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot
$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { throw "Project virtual environment not found. Run setup.ps1 first." }
& $Python (Join-Path $ProjectRoot "backup_prod_data.py")
if ($LASTEXITCODE -ne 0) { throw "Production backup failed with exit code $LASTEXITCODE." }
