# StoryTellingEngine

A local-first storytelling web application with Gemini-based story generation, XTTS-v2 speech synthesis, reusable voice profiles, character libraries, guest accounts, and a mobile-friendly browser interface.

## Features
- Admin and registered guest workspaces
- Separate character libraries for the administrator and each guest account
- Story generation with selectable characters and configurable generation options
- XTTS-v2 speech generation and playback
- Saved stories and reusable voice profiles
- LAN access from phones and other devices on the trusted home network
- Optional external guest access through the configured sharing/tunnel layer

## Requirements
- Windows 10/11
- Python 3.11
- NVIDIA GPU recommended for local XTTS-v2 inference
- Gemini API credentials for cloud story generation
- Optional Cloudflare Tunnel configuration for external guest access

## Setup
1. Clone this repository.
2. Run .\setup.ps1 in PowerShell.
3. Configure local secrets and settings in .env as required by the application.
4. Run .\start.ps1.
5. Open http://localhost:8787 on the host PC, or use the host's LAN IP from another device on the same network.

Do not expose the application directly to the public internet. Use the supported sharing/tunnel configuration and keep authentication enabled.

## Runtime data and secrets
The following are intentionally excluded from Git:
- .env and credentials
- data/ including guest accounts, saved stories, voice profiles, recordings and generated audio
- Python virtual environments and caches
- Downloaded AI model weights
- Logs, temporary files and local backups

Back up data/ separately. It contains user content and account data and should not be committed to a source repository.

## Model licensing
Review the applicable licenses and terms for XTTS-v2, PyTorch, Gemini and any other model or API used before deployment or distribution.

## Email verification and account recovery

Guest accounts can optionally attach an email address. Email ownership must be
verified before that address can be used for password recovery. Password-reset
links are single-use and expire after 30 minutes; successful resets revoke all
active sessions. Verification links expire after 24 hours.

Configure these values in your local .env file:

    BREVO_API_KEY=
    BREVO_SENDER_EMAIL=noreply@tyhuri.hu
    BREVO_SENDER_NAME=StoryTellingEngine
    BREVO_REPLY_TO=
    APP_PUBLIC_URL=https://story.tyhuri.hu

Create a Brevo API key (not an SMTP key) under SMTP & API -> API Keys.
The key is only read by the server and must never be placed in browser code or
committed to Git. Email delivery remains disabled until BREVO_API_KEY is set.
Use a real, monitored BREVO_REPLY_TO mailbox if replies should be handled.

## Public site and health check

The root route serves the Tyhuri project landing page. The StoryTellingEngine
operator UI is available at /app, and registered guests use /guest.
The /health endpoint returns a compact service status document.

Run a local health check from PowerShell:

    .\health-check.ps1

For a read-only audit of StoryTellingEngine, the Rocky dashboard, the Rocky phone companion, local port ownership, both Cloudflare tunnel processes, the named-tunnel scheduled task, and public domain delegation, run:

    .\deployment-audit.ps1

The audit does not start, stop, restart, or reconfigure any service, port, tunnel, or DNS record. The Rocky dashboard uses port 8766; the Rocky phone companion uses HTTPS on port 8770; StoryTellingEngine uses port 8787.

The application listens on port 8787. For external access, use the configured
Cloudflare Tunnel and keep the sharing gate enabled; do not publish the app
port directly to the Internet.

### Cloudflare named tunnel diagnostics

The admin application's **Megosztás** page reports the Windows
`StoryTellingEngine-CloudflareTunnel` scheduled task state, the matching
`cloudflared.exe` process IDs, the last task result and configured hostname.
Use **Tunnel újraindítása** there to stop and start the named-tunnel task.
The restart endpoint is local-admin-only; it does not expose tunnel controls
through the public guest interface. The application intentionally does not
spawn a second Quick Tunnel when a named tunnel config exists.

## Local backup and recovery

Create an immediate backup from PowerShell:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\backup-now.ps1

Backups are written to the ignored backups directory. The archive includes
a SQLite-consistent guest-account database snapshot, guest voice profiles,
generated audio, administrator characters and sharing settings. Archives older
than 21 days are removed automatically by the backup job. Backups remain local;
copy them to a separate disk or trusted cloud backup for disaster recovery.
