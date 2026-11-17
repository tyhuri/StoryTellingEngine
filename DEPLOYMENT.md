# StoryTellingEngine Deployment Note

Updated: 2026-11-17

## Consistent names

| Name | Role | Local address | Public address | Startup owner |
|---|---|---|---|---|
| **Production (Live)** | Public guest-facing site | `http://127.0.0.1:8788` | `https://story.tyhuri.hu/guest` | `StoryTellingEngine-ProductionStartup` |
| **Test (Local)** | Development and local/LAN test site | `http://localhost:8787` | None | `StoryTellingEngine-HealthMonitor` |
| **StoryTellingEngine Cloudflare Tunnel** | HTTPS route from Cloudflare to Production | `127.0.0.1:8788` origin | `story.tyhuri.hu` | `StoryTellingEngine-CloudflareTunnel` |
| **Tyhuri landing page** | Main `tyhuri.hu` and `www.tyhuri.hu` site | Not hosted on this PC | Cloudflare Pages | Cloudflare Pages deployment |

Scheduled task names keep the common `StoryTellingEngine-` prefix. Use **Production (Live)** for port 8788 and **Test (Local)** for port 8787 in notes and status reports.

## Where each site runs

The installed application and runtime data are currently rooted at `Y:\_temp\StoryTellingEngine\XTTS-Phone-Prototype`. This legacy checkout folder name is retained for compatibility; the GitHub product and repository are named **StoryTellingEngine**. Cloudflare Pages serves the separate Tyhuri landing page. Cloudflare DNS and the named tunnel route the story subdomain to **Production (Live)** on this PC; the story application itself is not stored on Cloudflare Pages.

**Test (Local)** listens on port 8787 on the host/LAN and uses `data/`. **Production (Live)** listens only on loopback port 8788 and uses the isolated `data-prod/` directory. Do not publish ports 8787 or 8788 directly to the Internet.

## Startup after a restart

These tasks run for the current Windows user at sign-in:

- `StoryTellingEngine-ProductionStartup` starts `start-prod.ps1` from this directory. It serves Production (Live) on port 8788 using `.venv`, `.env`, and `data-prod/`.
- `StoryTellingEngine-HealthMonitor` runs at sign-in and every five minutes. It starts or recovers Test (Local) on port 8787 and starts the named tunnel task if it is stopped.
- `StoryTellingEngine-CloudflareTunnel` starts the named Cloudflare tunnel from `bin/cloudflared.exe` using the per-user config at `%USERPROFILE%\.cloudflared\config.yml`.
- `StoryTellingEngine-DailyBackup` runs `backup-now.ps1` for `data/` and writes archives under `backups/`.
- `StoryTellingEngine-ProductionBackup` runs `backup-prod-now.ps1` for `data-prod/` and writes archives under `backups-prod/`.

The currently installed task actions and their working directories point to the legacy `XTTS-Phone-Prototype` path: the startup and monitor tasks invoke `start-prod.ps1` and `monitor.ps1`; the two backup tasks invoke the corresponding `backup-*.ps1` scripts; and the tunnel task invokes `bin/cloudflared.exe`. The backup scripts derive both data and archive directories from their own install root. The tunnel config is outside the checkout at `%USERPROFILE%\.cloudflared\config.yml`, with hostname `story.tyhuri.hu` and service `http://127.0.0.1:8788`. No scheduled task or tunnel setting was changed for this refactor.

The public story site is available after the Windows user signs in and the production app and tunnel are healthy. The main `tyhuri.hu` landing page does not depend on this PC.

## Requirements

- Windows 10/11 and Python 3.11.
- The project drive `Y:` must be mounted and accessible to the signed-in user.
- The project `.venv` must exist with dependencies from `requirements.txt` installed.
- The private `.env` file must remain in the project root. Set `GEMINI_API_KEY` when Gemini story generation is enabled; keep all credentials out of source control and this note.
- Required local XTTS/model files must remain available on the PC.
- Cloudflare Tunnel config and credentials must remain in the signed-in user's `.cloudflared` folder. The tunnel ingress for `story.tyhuri.hu` must target `http://127.0.0.1:8788`.
- Production and Test data remain separate: `data-prod/` and `data/`.

## Manual starts and checks

From PowerShell:

```powershell
Set-Location 'Y:\_temp\StoryTellingEngine\XTTS-Phone-Prototype'
.\start-prod.ps1   # Production (Live), port 8788, data-prod/
.\start.ps1        # Test (Local), port 8787, data/
.\health-check.ps1 # checks the local Test instance
.\deployment-audit.ps1
```

The app health endpoints are `http://127.0.0.1:8787/health` and `http://127.0.0.1:8788/health`. The public guest entry point is `https://story.tyhuri.hu/guest`.

If `tyhuri.hu` loads while the story site does not, check Production port 8788 first, then the `StoryTellingEngine-CloudflareTunnel` task and its configured hostname. Do not change DNS or guest-sharing/maintenance settings as a startup workaround.

## Legacy checkout folder migration

Do not rename the installed `XTTS-Phone-Prototype` directory as part of a source-only refactor. The name is misleading, but active scheduled-task actions reference it directly, and the tunnel executable is loaded from it. Existing data and backup archives are also rooted there through `$PSScriptRoot`.

If the owner later approves a folder migration, treat it as a coordinated deployment operation rather than a Git rename:

1. Schedule a maintenance window; stop only the StoryTellingEngine app and the five associated tasks, preserving their exact task names.
2. Copy the full install tree to the new path first, including `data/`, `data-prod/`, `backups/`, `backups-prod/`, `.env`, `.venv/`, `bin/cloudflared.exe`, and ignored runtime files. Verify source and destination; do not delete the old tree or user data.
3. Update all task action paths and any configured working directories for `StoryTellingEngine-ProductionStartup`, `StoryTellingEngine-HealthMonitor`, `StoryTellingEngine-CloudflareTunnel`, `StoryTellingEngine-DailyBackup`, and `StoryTellingEngine-ProductionBackup`. Keep the task names and schedules unchanged.
4. Keep `%USERPROFILE%\.cloudflared\config.yml`, hostname `story.tyhuri.hu`, public URL, ports, and the tunnel origin `http://127.0.0.1:8788` unchanged. Confirm that the copied `bin/cloudflared.exe` matches the task action.
5. Start and verify both local health endpoints, the named tunnel, and both backup scripts in their correct data roots. Retain the old tree as rollback until owner acceptance; only then decide whether it can be retired.

This migration has not been performed. The active installation, tasks, backup archives, and tunnel configuration were only inspected; production services were not restarted or reconfigured.

