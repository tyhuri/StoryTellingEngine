# StoryTellingEngine — Fix Plan

## Release target — v1.0
The current audit is the v1.0 release-readiness audit. Continue through all routine checks and fixes; retain every regression item and explicitly document unresolved limitations. Do not commit, tag, push, deploy or otherwise release v1.0 without the user's explicit final approval. Any production backup policy, external mailbox change, firewall/bind change or process/tunnel intervention that requires a product/security decision must stop for user input.

Status: Implementation work for the frozen v1.0 scope is in audit; manual authenticated end-to-end and owner checks remain. Latest automated suite: 39 tests pass; targeted Python compilation and staged/unstaged `git diff --check` pass (only expected LF/CRLF notices). Local development and production smoke checks pass; public `/guest`, `/privacy` and `/public-api/health` return 200; unauthenticated admin APIs return 401. Read-only security audit reports 0 failures and 0 warnings. No commit, push, deployment or release was performed. Rocky dashboard exposure is constrained by an enabled Private-profile `LocalSubnet` firewall rule. Duplicate named-tunnel process resolved: only the scheduled-task-managed process remains after terminating the orphan; public health returned HTTP 200. No deployment, commit or push was performed.

## Working method
For each item: implement and verify routine work automatically, update the persistent regression checklist, then proceed to the next item. Ask the user only when a genuine product, scope, credential, external-service or irreversible-action decision is required. Keep existing checklist entries; when behaviour changes, mark the relevant item `needs retest` rather than deleting it.

## Phase 1 — User-facing text and behaviour

### 1. Language policy — DECIDED
Decision: the STE admin interface, guest authentication, guest workspace, character pages, maintenance page, email flows and system/API messages are Hungarian. The public STE landing page (`/guest`) is bilingual, defaults to Hungarian in a fresh browser, and provides an EN/HU switch with persistent selection. Its English version displays a disclaimer that the generator is primarily designed for Hungarian and the other pages/features are currently Hungarian-only. Generated stories remain available in all configured languages. The separate Tyhuri portfolio/landing page (`tyhuri.hu`) is outside this STE-only scope and must not be changed by this plan.

Implemented: admin login/dashboard, guest account/authentication/workspace/character pages, API errors, diagnostics and transactional email templates are Hungarian. The public STE `/guest` landing page defaults to HU in a fresh browser and has a persistent EN/HU switch; its EN version displays the Hungarian-first / Hungarian-pages disclaimer. Verified with an empty-storage Edge profile against production port 8788 and confirmed the public HTTPS route serves the updated HTML. The disabled-sharing landing state also has localized copy and hides the unusable CTA. Automated checks pass; visual checks covered landing, admin login/dashboard, guest login and maintenance at desktop/mobile widths. Full workflow/browser coverage remains `needs retest`.

Initial translation targets:
- `Email (optional for recovery)` → `E-mail-cím (jelszó-visszaállításhoz opcionális)`
- `Forgot password` → `Elfelejtett jelszó`
- `New password` → `Új jelszó`
- `Reset password` → `Jelszó visszaállítása`
- `Sign in` → `Bejelentkezés`
- `Administrator sign in` → `Adminisztrátori bejelentkezés`

### 2. Replace outdated Ollama footer — IMPLEMENTED
The admin footer is now populated from `/api/status`, showing the configured primary provider/model, Ollama fallback model and fallback availability when Gemini is primary, and local XTTS speech synthesis separately. The status API exposes `story_fallback_model` and `story_fallback_ready`; the UI labels Gemini as configured rather than claiming a live API health check. Verified on an isolated admin dashboard at desktop and mobile widths. Actual fallback generation still needs a separate test.

### 3. Correct sharing-disabled and maintenance descriptions — COPY IMPLEMENTED
Admin copy and public behavior now distinguish the states. Disabled sharing leaves the bilingual public landing visible with a localized notice, hides the login CTA, and blocks guest workspace/public APIs with 503. Maintenance mode serves the dedicated illustration page and returns 503 for guest pages/APIs; admin login remains available. Isolated route and desktop/mobile browser checks passed; production/tunnel path remains `needs retest`.

## Phase 2 — Repository and deployment integrity

### 4. Review and track required static assets — REVIEWED/STAGED
Confirmed and staged the five required assets: `static/guest-app.html`, `static/maintenance.html`, `static/maintenance-scene.svg`, and both built-in voice WAVs. The original SVG was an invalid 6-byte placeholder; it has been replaced with a valid self-contained vector illustration and XML-validated. `.gitignore` explicitly allows only the two bundled voice references. No `data/`, `data-prod/`, `.env`, user recordings or generated user content was staged.

### 5. Review the Git working tree — REVIEWED
Reviewed modified/untracked files, `.gitignore`, `.env.example`, and staged assets. Only the five required static assets are staged; implementation and test changes remain unstaged for review. No `.env`, `data/`, `data-prod/`, recordings, generated audio or secrets were staged. `git diff --check` is clean apart from Git's line-ending conversion notices. No commit or push.

### 6. Reconcile README and main branch — REVIEWED
README changes were reviewed; the referenced `tyhuri-site/` directory exists. The README now documents separate development and production backup tasks, their 03:15 / 03:30 schedules, 21-day retention, and same-drive limitation. Main-branch synchronization and release commit remain pending; no merge or push.

## Phase 3 — Email and privacy accuracy

### 7. Verify Brevo sender configuration — SENDER ACTIVE; API PERMISSIONS UPDATED
The configured sender is `noreply@story.tyhuri.hu`; Reply-To is `info@story.tyhuri.hu`. After the user updated the existing API key permissions, API checks succeeded for `/v3/account` and `/v3/senders`. Brevo reports `noreply@story.tyhuri.hu` exists with sender ID `2` and `active=true`; no duplicate sender was created. With explicit user approval, one clearly labelled Hungarian transactional test email was submitted to `crypto.tyhuri@gmail.com` through the project's `email_service.send_email()` function. Brevo accepted it and returned message ID `<202611142240.94417200277@smtp-relay.mailin.fr>`. The first test message arrived in Gmail Inbox but showed `?` in place of accented characters. Root cause was the one-off PowerShell-to-Python stdin encoding used to construct that test payload (not the UTF-8 email service source). A second test was submitted using explicit Unicode escapes, including a full Hungarian accent sample (`á é í ó ö ő ú ü ű`); Brevo accepted it with message ID `<202611142242.76997844323@smtp-relay.mailin.fr>`. The user confirmed the second message arrived with correct Hungarian accented characters. Transactional sending, inbox delivery and UTF-8 subject/body rendering are verified. Reply-To mailbox delivery remains untested. Previously confirmed: `story.tyhuri.hu` is verified/authenticated; DKIM and branded-tracking records are present; the domain has no dedicated IP, so do not add an SPF record blindly. The parent-domain DMARC policy is `p=none`; Brevo reports the subdomain DMARC check as valid, while a public DNS-over-HTTPS lookup did not find a separate `_dmarc.story.tyhuri.hu` record. MX routes through Cloudflare. Transactional API submission, inbox receipt and UTF-8 Hungarian subject/body rendering are verified. Reply-To mailbox delivery remains untested.

### 8. Review privacy notice against actual data handling — FACTUAL REVIEW UPDATED
The notice describes generated-audio cleanup on account deletion (shared cache files remain only while another account still owns them), Brevo delivery only after sender verification, and separate 21-day development and production backup scopes. The development task remains at 03:15 targeting `data/` and `backups/`; the approved production task is separate at 03:30 targeting `data-prod/` and `backups-prod/`. Production archives use SQLite online backup, ZIP integrity verification and 21-day retention. Both destinations are on Y:, so neither protects against drive failure; off-site replication remains a separate future decision. Initial production backup completed and contained the live SQLite snapshot and `sharing.json`; no guest media files were present in the production data tree at test time. Brevo transactional delivery and UTF-8 Hungarian rendering are verified; Reply-To routing remains untested. This is a factual consistency review, not legal certification.

## Current execution state
1. Language policy, bilingual STE landing page, Hungarian email templates and API/UI messages implemented; latest full suite has 32 passing tests. Remaining full-workflow and production-browser checks are marked in the regression checklist.
2. Runtime provider/model footer implemented and verified on an isolated admin dashboard.
3. Sharing-disabled and maintenance behavior/copy corrected and tested on an isolated instance.
4. Required static assets reviewed and staged; invalid maintenance SVG repaired.
5. Working tree and README reviewed. No commit, push or main-branch merge performed.
6. Privacy notice updated against actual storage/deletion and backup behavior.
7. Brevo sender `noreply@story.tyhuri.hu` is active (ID 2); transactional email acceptance, Gmail inbox receipt and UTF-8 Hungarian subject/body rendering are verified. Reply-To delivery remains untested. The latest test suite has 32 passing tests. Approved tunnel cleanup completed: only the scheduled-task-managed named tunnel remains; public health returned HTTP 200. Development email isolation is implemented and the development server restarted: email is off by default, with `STE_EMAIL_ENABLED=true` as explicit opt-in; production remains on by default. Remaining user actions include Reply-To routing verification and final Git/release review. Production backup coverage is implemented; same-drive storage means off-site disaster recovery remains unconfigured.

## Guardrails
- No production deployment or live-site changes without explicit approval.
- No email sending without explicit approval and a designated test recipient.
- No Gmail connector.
- The broader functional audit has been resumed at the user's explicit request; continue until a genuine decision or external action requires user input.
- Continue automatically through routine implementation, code review, tests and checklist updates. Stop only at a genuine user decision or an action requiring explicit approval.


## Audit continuation — 2026-11-15
- Production backup code now fails closed if the production database is absent, uses collision-resistant archive names and cleans partial ZIPs on failure. Automated tests cover archive isolation, SQLite restore integrity and retention. Full suite: 32 passing tests.
- Production backup was manually re-run successfully. Daily task is enabled for 03:30 and last result is 0. Both backup tasks use Interactive-only logon; execution while logged off is not guaranteed.
- Local and public smoke checks passed: /guest, /privacy, and public health routes returned 200; unauthenticated public /api/status returned 401.
- Privacy notice updated to 2026-11-15 and now describes both backup scopes and same-drive risk. README reconciled.
- Security finding: an enabled generic python.exe inbound firewall rule permits TCP/UDP on any port from any remote address on the Private profile. Active Ethernet is Private. Map exact executable paths and narrow the rule to intended service ports and LocalSubnet after confirming intended access. No firewall change made.
- STE development port 8787 remains bound to 0.0.0.0 with a Private-profile inbound rule; this is intentional for LAN access but depends on correct network profile and LAN isolation.
- No email, credentials, DNS, firewall, bind, deployment, commit or push changes were made.

- Privacy notice now explicitly says deleted account data may remain in already-created backup archives until scheduled cleanup; the intended retention is 21 days, but missed Interactive-only task runs can extend it.
- Health monitor: fixed repeated false tunnel restarts. The S4U scheduled monitor could not enumerate the cloudflared process even while Task Scheduler reported the tunnel task Running. The monitor now treats Task Scheduler state as authoritative and uses process enumeration only for orphan cleanup/diagnostics; a genuine restart is polled for up to 12 seconds. Parser validation passed. A scheduled-context test at 02:33 logged the tunnel task healthy and confirmed its LastRunTime did not change (no restart).
- Health-monitor log contention verified: a deliberate overlapping second instance exited cleanly under the global mutex without writing to monitor.log; no recent Add-Content/file-sharing errors. The scheduled task runs hidden.
- Reliability limitation: StoryTellingEngine-HealthMonitor is also configured for Interactive logon; it will not run while the user is logged off. Converting it to S4U/unattended execution is a separate task-principal decision and was not changed.


## Audit continuation — 2026-11-15

### Firewall owner decision (not applied)
- Identified the unrelated Python 3.13 static HTTP server (PID 30240) serving the AI Desktop Assistant project directory on TCP 8765, bound to 0.0.0.0.
- Its executable-specific Private-profile inbound firewall policy is broader than required. Recommended retained-service policy: TCP local port 8765 only, RemoteAddress LocalSubnet; disable/remove the paired UDP rule. If the server is no longer needed, stop it and disable both rules instead.
- Awaiting explicit owner decision before firewall or process changes. This is outside StoryTellingEngine application scope.

### Audit tooling
- Corrected security-audit.ps1 to recognize valid deny responses (401/403/404) and not falsely require the independent Rocky dashboard to bind loopback when its firewall policy is LAN-scoped.
- Re-run result: 0 failures, 0 warnings.
- Full unit suite: 32 passed.


## Audit continuation — 2026-11-15 (layout regression)
- Root cause: a late global overflow-safety rule reset `main` to `width:100%; max-width:100%` across the site. This overrode each page's intended max-width and, on the wide guest/admin workspaces, combined with the fixed desktop side navigation to make the content column overlap/extend beyond the viewport. The same cascade removed the original width constraints on admin user management, guest character pages, public landing and privacy pages.
- Restored explicit content widths for guest workspace (760px), admin dashboard (760px), admin user management (1100px), character management (900/920px), public guest landing (900px) and privacy (850px). Kept narrow-screen layouts fluid. Restored the wide-screen workspace column and increased the sidebar-to-content gutter to prevent overlap.
- Added narrow-screen containment for flex/grid min-content sizing and made the admin login card fit the mobile grid track. Admin user table keeps its intended horizontal-scroll container.
- Created timestamped local `.bak` copies before the first layout edits. No data, credentials or user content changed.
- Visual browser checks: public guest landing, admin login, admin user management, guest character login state and admin dashboard preview at desktop and narrow/mobile widths. Admin dashboard/guest workspace previews were loaded from the actual static files; API status indicators in the offline static preview are expected and are not service-health results. Admin dashboard sidebar now has a visible gutter; mobile navigation remains horizontally scrollable; forms/cards fit the mobile viewport; user table scrolls within its wrapper.
- Full project unittest suite: 32 passed. `git diff --check` clean apart from expected LF/CRLF conversion notices.
- Static files are shared by the running dev and production processes, so these UI-only file changes are served without restarting either process. No commit, push or v1.0 release action was performed.
- Remaining: authenticated live-session click-through on guest workspace/admin dashboard and real Android device verification remain part of the broader end-to-end checklist.

- Follow-up visual finding: the guest workspace service-availability notice had a flex row with a flex-basis:100% status element but no desktop wrapping, collapsing the notice copy to one word per line. Enabled wrapping so the message and recovery button share the first row and status sits below; moved the fixed guest side navigation below the notice to avoid overlay when the notice is visible. Desktop and mobile browser screenshots now show normal notice text, an unobstructed sidebar and correctly sized workspace cards.

## Navigation consistency repair — 2026-11-15
- Root cause: the guest character route (/guest/characters) served a separate legacy HTML page with its own top-horizontal navigation and independent layout CSS, while home, voice profiles, story writing and library used the shared guest workspace shell. This was a routing/template split, not just a stray CSS rule.
- Kept the character-management page's existing working CRUD/authentication implementation, but aligned its brand header, desktop fixed left navigation, content column, active-page state, service notice and mobile sticky horizontal navigation with the shared guest workspace.
- Aligned the standalone admin character-management and user-management pages with the admin dashboard's fixed desktop left navigation and mobile sticky horizontal navigation. Updated admin character links to the same destinations and labels as the dashboard. Hid navigation scrollbars without disabling touch/trackpad scrolling.
- Added timestamped backups for the three edited HTML pages. No account data, character data, credentials or production records were changed.
- Route smoke checks: development returned HTTP 200 for guest characters/story/voices/library/workspace, admin characters/users and dashboard. Production returned HTTP 200 for all guest routes; protected admin character/user routes correctly rejected unauthenticated access, and /app returned the admin login page.
- Desktop/mobile browser visual checks completed for guest character management, admin character management and admin user management. Authenticated CRUD interaction and real Android-device checks remain outstanding.
