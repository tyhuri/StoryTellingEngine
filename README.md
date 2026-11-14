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

## Local and public URLs (HTTP / HTTPS)

StoryTellingEngine listens on port 8787 using plain HTTP:
- Host PC: `http://localhost:8787`
- Trusted LAN devices: `http://192.168.1.89:8787` (use the PC's current LAN IP)

The root route opens the admin dashboard for localhost/LAN access; `/app` is
an equivalent admin entry point. The Uvicorn listener on port 8787 does not
speak TLS, so do not open `https://192.168.1.89:8787` or
`https://localhost:8787`.

For browser-trusted HTTPS, use the Cloudflare named-tunnel hostname:
- Public guest site: `https://story.tyhuri.hu/guest`
- Public hostname root: redirects to `/guest`
- Public access is restricted to guest routes by the Cloudflare access middleware.

Cloudflare terminates HTTPS and forwards requests by hostname: `story.tyhuri.hu`
to the isolated production instance at `http://127.0.0.1:8788`, while
`tyhuri.hu` and `www.tyhuri.hu` serve the Tyhuri landing page through the local
development instance at `http://127.0.0.1:8787`. No TLS certificate or private
key is stored in the application. Keep both application instances and the
named tunnel running; keep the production guest-sharing gate enabled.
The Quick Tunnel is only a temporary fallback for development when the named
tunnel is offline.

The /health endpoint returns a compact service status document.

Run a local health check from PowerShell:

    .\health-check.ps1

For a read-only audit of StoryTellingEngine, the Rocky dashboard, the Rocky phone companion, local port ownership, both Cloudflare tunnel processes, the named-tunnel scheduled task, and public domain delegation, run:

    .\deployment-audit.ps1

The audit does not start, stop, restart, or reconfigure any service, port, tunnel, or DNS record. The Rocky dashboard uses port 8766; the Rocky phone companion uses HTTPS on port 8770; StoryTellingEngine uses port 8787.

Development listens on LAN port 8787; isolated production listens on loopback
port 8788 using `start-prod.ps1` and `data-prod/`. The named Cloudflare Tunnel
routes `story.tyhuri.hu` to production port 8788 and the Tyhuri apex/www landing
hosts to development port 8787. Do not publish either application port directly
to the Internet.

### Cloudflare named tunnel diagnostics

The admin application's **Megosztás** page reports the Windows
`StoryTellingEngine-CloudflareTunnel` scheduled task state, the matching
`cloudflared.exe` process IDs, the last task result and configured hostname.
Use **Tunnel újraindítása** there to stop and start the named-tunnel task.
The restart endpoint is local-admin-only; it does not expose tunnel controls
through the public guest interface. The application intentionally keeps the
named tunnel separate from its temporary Quick Tunnel fallback.

## Security checks

Run a read-only security posture check from PowerShell:

    .\security-audit.ps1

The application adds no-sniff, anti-framing and no-referrer response headers,
disables API response caching, trusts Cloudflare's client-IP header only when
the TCP peer is the local tunnel proxy, and applies bounded rate limits to
public authentication, recovery, upload and generation endpoints. Rate-limit
state is in memory and resets when the app restarts. Direct public-Internet
peers are rejected; a forwarded Cloudflare client-IP header is trusted only
when the connection itself comes from the local tunnel proxy.

Development admin access remains trusted-LAN-only. Production admin access
uses the separate Argon2id administrator account and an HttpOnly, Secure,
SameSite=Lax session cookie; the public guest hostname does not expose admin
pages or APIs without that session. Keep the Windows host and LAN on a trusted
network; do not forward ports 8787, 8788, 8766 or 8770 from the Internet.
Public guests use `https://story.tyhuri.hu/guest`. The Rocky dashboard and
phone companion remain independent; do not change their ports or services.

## Automatic monitoring and recovery

Install the per-user health monitor:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install-monitoring.ps1

It runs at sign-in and every five minutes. It logs StoryTellingEngine, the
named Cloudflare tunnel, Rocky dashboard and Rocky phone companion health to
`logs/monitor.log`. If StoryTellingEngine is down and port 8787 is free, it
starts it using the project virtual environment. If its health endpoint stays
unresponsive for three checks, it restarts only a process whose command line
matches this application's Uvicorn entry point. Unknown port owners are never
terminated. The existing named-tunnel scheduled task is started if needed.
Rocky is monitored but not restarted, to avoid duplicating its independent
launch flows.

The monitor is installed for the current Windows user and runs only while that
user is signed in. Remove it with:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\uninstall-monitoring.ps1

Optional Android push alerts use ntfy. Add a private topic to the local
`.env` file (never commit it):

    NTFY_TOPIC=your-private-topic
    NTFY_SERVER=https://ntfy.sh

Subscribe to the same topic in the ntfy Android app. Alerts are sent only when
a service changes between healthy and failed states, including recovery; no
topic means monitoring remains local-only and writes to the log.

Monitor state and logs are local diagnostics and are excluded from Git.

## Local backup and recovery

Create an immediate backup from PowerShell:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\backup-now.ps1

Backups are written to the ignored backups directory. The archive includes
a SQLite-consistent guest-account database snapshot, guest voice profiles,
generated audio, administrator characters and sharing settings. Archives older
than 21 days are removed automatically by the backup job. Backups remain local;
copy them to a separate disk or trusted cloud backup for disaster recovery.
