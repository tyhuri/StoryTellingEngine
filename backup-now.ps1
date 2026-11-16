# Create a local StoryTellingEngine data backup.
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot
$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { throw "Project virtual environment not found. Run setup.ps1 first." }
& $Python (Join-Path $ProjectRoot "backup_data.py")
if ($LASTEXITCODE -ne 0) { throw "Backup failed with exit code $LASTEXITCODE." }
