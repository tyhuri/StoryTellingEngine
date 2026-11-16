# StoryTellingEngine — Backup Restore Runbook

**Scope:** operator recovery for the development `data/` instance or production `data-prod/` instance on Windows.  
**Safety rule:** never restore over a running instance. Never use development archives to restore production, or vice versa.

This runbook is deliberately manual. It does not automate stopping services, replacing live data, or restarting the application.

## 1. Select the correct archive

| Instance | Source directory | Archive directory | Archive name |
|---|---|---|---|
| Development | `data/` | `backups/` | `storytellingengine-*.zip` |
| Production | `data-prod/` | `backups-prod/` | `storytellingengine-production-*.zip` |

Use the newest archive that predates the incident and is known to be good. Do not assume the newest archive is usable merely because it exists.

## 2. Verify and stage the archive

Open PowerShell in the project root and set the variables for the instance being restored.

### Production example

```powershell
$Root = (Get-Location).Path
$Archive = Get-ChildItem .\backups-prod\storytellingengine-production-*.zip |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1
if (-not $Archive) { throw "No production backup found." }

$Stage = Join-Path (Join-Path $Root "backups-prod") ("restore-staging-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $Stage | Out-Null
Expand-Archive -LiteralPath $Archive.FullName -DestinationPath $Stage

if (-not (Test-Path (Join-Path $Stage "guest_accounts.sqlite3"))) {
    throw "Archive does not contain the required production database."
}
```

### Development example

```powershell
$Root = (Get-Location).Path
$Archive = Get-ChildItem .\backups\storytellingengine-*.zip |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1
if (-not $Archive) { throw "No development backup found." }

$Stage = Join-Path (Join-Path $Root "backups") ("restore-staging-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $Stage | Out-Null
Expand-Archive -LiteralPath $Archive.FullName -DestinationPath $Stage

if (-not (Test-Path (Join-Path $Stage "guest_accounts.sqlite3"))) {
    throw "Archive does not contain the required development database."
}
```

If a specific historical archive is required, set `$Archive` to that exact file instead of selecting the newest one.

Verify ZIP and SQLite integrity without printing account data:

```powershell
@'
import sqlite3, sys, zipfile
from pathlib import Path
archive = Path(sys.argv[1])
stage = Path(sys.argv[2])
with zipfile.ZipFile(archive) as z:
    bad = z.testzip()
    if bad:
        raise SystemExit(f"ZIP integrity failed at: {bad}")
db = stage / "guest_accounts.sqlite3"
con = sqlite3.connect(db)
try:
    result = con.execute("PRAGMA integrity_check").fetchone()
    if not result or result[0] != "ok":
        raise SystemExit(f"SQLite integrity failed: {result}")
finally:
    con.close()
print("ZIP integrity: OK")
print("SQLite integrity: OK")
'@ | .\.venv\Scripts\python.exe - $Archive.FullName $Stage
if ($LASTEXITCODE -ne 0) { throw "Restore archive verification failed." }
```

Review the staged file list. Confirm that the archive belongs to the intended instance and contains the expected data files. Do not continue if verification fails.

## 3. Prepare a rollback copy

Before replacing anything, create a fresh backup of the current target instance:

- Development: `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\backup-now.ps1`
- Production: `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\backup-prod-now.ps1`

Confirm that the backup command succeeds. If it fails, stop and investigate before proceeding.

## 4. Stop the correct application instance

- Development listens on `0.0.0.0:8787` and uses `data/`.
- Production listens on `127.0.0.1:8788` and uses `data-prod/`.

Stop only the matching StoryTellingEngine Uvicorn process. Do not terminate a process based solely on its port if its command line does not identify this application. Confirm the relevant port has no listener before replacing data.

For development, account for the `StoryTellingEngine-HealthMonitor` scheduled task: it can automatically relaunch the development process. Coordinate a brief maintenance window so it cannot restart the process during the restore, then re-enable the monitor immediately afterward. Do not disable unrelated Rocky or Cloudflare tasks.

Do not stop the Cloudflare tunnel unless the incident specifically requires it. Production data restoration must not use the development data directory.

## 5. Replace the target data directory

Use the appropriate target and rollback name. The following is the production example; change the paths only when restoring development.

```powershell
$Target = Join-Path $Root "data-prod"
$Rollback = Join-Path $Root ("data-prod.pre-restore-" + (Get-Date -Format "yyyyMMdd-HHmmss"))

if (Test-Path $Target) {
    Move-Item -LiteralPath $Target -Destination $Rollback
}
# Stage and target are on the same volume; the directory rename avoids a cross-volume copy.
Move-Item -LiteralPath $Stage -Destination $Target
```

For development, use `data`, a rollback name beginning `data.pre-restore-`, and the staged development archive.

If the move fails at any point, do not improvise or delete the rollback directory. Restore the original directory name and investigate.

The archive restores application data only. It does not restore `.env`, API keys, Python packages, model weights, logs, scheduled tasks, DNS, Cloudflare configuration, or the Git working tree.

## 6. Start and validate the restored instance

Start only the restored instance using its existing startup procedure:

- Development: `.\start.ps1` — port 8787.
- Production: `.\start-prod.ps1` — port 8788.

Check the corresponding local health endpoint:

- Development: `http://127.0.0.1:8787/health`
- Production: `http://127.0.0.1:8788/health`

Then perform a controlled smoke test using a disposable test account: login, list a story/character/voice profile, and verify the relevant file/audio route. Do not use destructive tests against real accounts.

Keep the rollback directory until the restored instance has passed validation and the owner explicitly accepts the recovery. If validation fails, stop the instance, move the failed restored directory aside, and restore the rollback directory to its original name.

## 7. Cleanup

Only after successful validation and owner acceptance:

- Re-enable any scheduled task temporarily paused for the restore.
- Confirm the correct instance and Cloudflare route are healthy.
- Retain or securely remove the rollback directory according to the incident-retention decision.
- Remove the temporary staging directory if it still exists.

## Recovery limitations

Current scheduled backup archives are stored on the same Y: drive as the application. A failure of that drive can destroy both the application data and its backups. The owner explicitly accepts this limitation for the free v1.0 release and defers encrypted offline/off-site replication to v1.1. These archives must not be represented as off-site disaster recovery.

**Rehearsal evidence (2026-11-15):** a disposable development restore was exercised in the isolated Codex audit worktree with synthetic account/story data. The ZIP and SQLite integrity checks passed; the staged archive contained the synthetic account, story, sharing configuration and voice marker; the staged directory was swapped into a disposable app data path; the prior target remained intact as the rollback copy; and the application module loaded against the restored data with both health functions returning OK. No live database or service was used.

The disposable restore rehearsal did not start Uvicorn or exercise a real HTTP request because socket operations were blocked in that execution environment. A later controlled production rollout verified the live application's local health endpoint and public HTTP routes, but it was not a full restore-from-archive HTTP rehearsal. Off-site replication remains deferred by owner decision; current archives share the application's Y: drive.
