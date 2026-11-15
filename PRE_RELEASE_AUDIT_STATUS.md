# StoryTellingEngine v1.0 — Pre-release audit status

**Audit date:** 2026-11-15  
**Status:** NOT RELEASE-READY  
**Scope:** Read-only inspection of the local development/production instances, current checkout, public routes, tests, and scheduled tasks.  
**No production configuration, service, account, firewall rule, database, or user content was changed.**

## Verified results

| Area | Result | Evidence |
|---|---|---|
| Python automated tests | PASS | 32 unittest tests passed; 0 failures/errors |
| Python syntax | PASS | `py_compile` and `compileall` completed successfully |
| Dependency consistency | PASS | `pip check`: no broken requirements |
| Frontend static integrity | PASS | 15 HTML pages scanned; 16 inline scripts parsed by Node; no duplicate IDs or missing `/static/` assets |
| Git whitespace validation | PASS | `git diff --check` reported no whitespace errors |
| Local development health | PASS | `127.0.0.1:8787/health` returned 200 |
| Local production health | PASS | `127.0.0.1:8788/health` returned 200 |
| Public guest route | PASS | `story.tyhuri.hu/guest` returned 200 |
| Public privacy route | PASS | `story.tyhuri.hu/privacy` returned 200 |
| Public liveness route | PASS | `story.tyhuri.hu/public-api/health` returned 200 |
| Production admin boundary | PASS | Unauthenticated `/app` returned 303 to `/admin-login`; admin APIs and admin pages returned 401 |
| Public admin/share diagnostics | PASS | Unauthenticated share settings, tunnel, status, maintenance, user and character endpoints returned 401 |
| Public security headers | PASS | `nosniff`, `DENY`, `no-referrer`, and Permissions-Policy observed |
| Production backup | PASS | Latest ZIP opened and tested; SQLite integrity check returned `ok`; sharing JSON parsed |
| Service separation | PASS | Development listens on LAN port 8787; production listens only on 127.0.0.1:8788 |

## Release blockers / unresolved checks

### 1. XTTS speech model is not loaded
Both local health endpoints report `speech_model_loaded=false`. The UAT audio test is therefore blocked. Do not accept speech generation until the model loads and real synthesis/playback tests pass.

### 2. Scheduled tasks require an interactive logon
The health monitor, development backup, and production backup tasks are configured with `LogonType=Interactive`. Their latest runs succeeded, but unattended execution while the Windows user is logged off is not guaranteed. The Cloudflare Tunnel task uses S4U and is currently running.

Changing these task principals may affect access to the mapped Y: drive and requires a deliberate operational decision. No task configuration was changed.

### 3. Git release integration is unresolved
The active local branch is `feat/tyhuri-main-landing`, tracking its remote exactly. It is 50 commits ahead of `main` and 3 commits behind `main`. The working tree has substantial modified, staged, and untracked files, including application code, UI pages, tests, backup tooling and audit materials.

No reset, stash, checkout, merge, commit, push, or cleanup was performed. The release branch must be reconciled without losing local work.

### 4. Manual acceptance remains outstanding
The existing `tests/USER_ACCEPTANCE_TESTS_V1.0.md` is the manual acceptance plan. Desktop/mobile UI, account lifecycle, email delivery, real story generation, voice playback, cross-account isolation, and final user journeys still require owner verification.

### 5. Security audit script did not finish
The read-only `security-audit.ps1` progressed through secret hygiene, response headers, external admin denial and firewall profile checks, then stalled at its listener-inspection stage. Listener state was independently inspected with `netstat`; no configuration changes were made. Revisit the script/runtime issue before treating the complete audit as passed.

## Release recommendation

**NO-GO for v1.0.** The automated and static checks are encouraging, but audio acceptance is blocked, scheduled-task unattended behavior is unresolved, Git integration is not release-clean, and manual UAT remains outstanding.

## Actions deliberately not taken

- No changes to production services, task definitions, firewall rules, DNS, Cloudflare, accounts, or data.
- No commits or merges to the active local working branch.
- No release tag, deployment, or public release.
- No destructive tests against real accounts or production user content.


## Additional audit pass — 2026-11-15

### Confirmed additional results

- Re-verified the latest development backup: ZIP integrity passed, SQLite integrity returned `ok`, and all expected account tables were present.
- Re-verified the latest production backup: ZIP integrity passed, SQLite integrity returned `ok`, and all expected account tables were present.
- Confirmed both backup sets currently exist locally (3 development archives, 5 production archives). They are stored on the same Y: drive, so this is not an independent disaster-recovery copy.
- Tracked-source secret-pattern scan returned no matches for the tested API-key/private-key/password patterns. This is a heuristic scan, not proof that no secrets exist.
- `pip-audit` and Safety are not installed in the project virtual environment. No packages were installed during this audit.
- Re-ran `git diff --check`: PASS. Current checkout has 39 changed/staged/untracked paths; no cleanup was performed.

### Confirmed security hardening defect

The HTTP middleware in `app.py` adds security headers only after `call_next(request)`. Several early-return branches bypass that header-setting block, including:
- maintenance-mode 503 responses for guest pages and public APIs;
- unauthenticated production `/api/*` 401 responses;
- production `/api/resource-mode` 404 responses;
- production origin-check 403 responses;
- unauthenticated production static-HTML 404 responses.

Consequently, these responses do not consistently receive the configured `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, and `Permissions-Policy` headers; early public API maintenance responses also bypass the middleware's no-store cache headers. This is a confirmed consistency/hardening defect, not evidence of an authentication bypass. No code was changed because the local checkout contains substantial unrelated uncommitted work; the fix should be isolated and regression-tested before release.

### Additional review observations

- Guest password-reset requests return the same generic response whether an eligible account exists or not; rate limits are present on registration, login, verification, reset, email changes and resend flows.
- Guest session tokens are stored as SHA-256 hashes, have a seven-day expiry, and password reset revokes existing sessions. Admin sessions have an eight-hour expiry and are also stored as token hashes.
- Guest story, character, voice-profile and audio access paths reviewed use account ownership checks. No cross-account disclosure was established by this source review; the manual two-account isolation test remains required.
- Email delivery is disabled in development by default and production-enabled only when configured by environment. Brevo API errors are logged server-side; client responses are generic for account recovery.


### Privacy-notice review

The published privacy notice was compared with the account, email, AI-provider, storage and backup implementation reviewed so far.

- The notice's descriptions of local XTTS processing, Gemini/Ollama text generation, Brevo transactional email, account-scoped local storage, session lifetimes, and separate 21-day development/production backup jobs broadly match the inspected implementation.
- The notice explicitly says account deletion does not retroactively remove already-created backup archives, and notes that log retention is not uniformly defined. This is consistent with the current backup design.
- **Owner confirmation required before release:** the public notice currently publishes the data controller's full postal address. Confirm that this is the correct address and that publishing it is intentional. The address is not reproduced in this audit report.
- This is an implementation consistency review, not a legal GDPR assessment. The stated legal bases, controller details, processor terms, and international-transfer wording should receive appropriate legal review before a public launch.


### Local remediation applied — security response headers

The confirmed early-response header defect was corrected in the local working copy of `app.py`:
- Added one shared response-header function.
- Applied it to all six early JSON/HTML response paths and normal responses.
- API responses now consistently receive `Cache-Control: no-store` and `Pragma: no-cache`, in addition to the four existing security headers.

Verification after the edit:
- `py_compile`: PASS.
- Full unittest suite: 32 passed, 0 failures/errors.
- Direct middleware integration checks: maintenance-mode 503 responses and production unauthenticated API 401 responses carry the expected headers.
- `git diff --check`: PASS.

**Deployment status:** local source only. No running service was restarted, no live instance was changed by this edit, and no commit/push/merge was made. The fix remains part of the already-dirty local working tree and must be reviewed and included deliberately during release integration.


## Further remediation pass — 2026-11-15

### Public error-detail disclosure corrected locally

The public guest routes could expose internal diagnostics in error responses:
- story-generation failures could include upstream model response details;
- speech-generation failures could include exception details;
- guest voice upload/replacement/section-concatenation failures could include FFmpeg stderr, local paths or other processing diagnostics.

The local working copy now logs the diagnostic detail server-side and returns generic Hungarian error messages to guests. Expected client-side 4xx validation messages remain intact.

Three regression tests were added for server-error sanitization, preservation of client validation errors, and generic handling of unexpected exceptions.

### Development backup integrity corrected locally

The development backup script previously allowed a ZIP to be produced when the required SQLite database was missing, and did not verify the resulting archive. It now:
- fails closed if the development data directory or required database is missing;
- uses SQLite online backup and checks `PRAGMA integrity_check`;
- verifies ZIP integrity and confirms the database is present;
- removes an incomplete archive if backup/verification fails;
- retains the existing 21-day pruning behavior.

Three isolated temporary-directory tests were added for archive integrity/content, missing-database failure, and retention pruning. No live backup archive or user data was modified by these tests.

### Verification after both remediation changes

- Full unittest suite: **38 passed, 0 failures/errors**.
- Python compilation: PASS for changed application/backup modules.
- Middleware integration checks for early maintenance 503 and unauthenticated production API 401 responses: PASS.
- Public error-sanitization regression tests: PASS.
- Development and production backup tests use temporary data roots and pass.
- `git diff --check`: PASS (Git emits existing LF-to-CRLF working-copy warnings only).

### Restore readiness

Production and development backup creation and integrity checks are covered. A fully rehearsed operator restore against a disposable isolated instance remains outstanding. No live restore was attempted. The repository still lacks a single, explicit step-by-step restore runbook; add/review one before release.


## Backup/recovery and public error hardening — 2026-11-15

- Added `RESTORE_RUNBOOK.md` on this release-preparation branch. It separates development and production recovery, verifies ZIP/SQLite integrity, stages restores on the target volume, requires a pre-restore backup, and documents rollback and post-restore checks. It is an operator procedure, not an automated restore script.
- Development backup creation is now fail-closed and verifies the SQLite snapshot and resulting ZIP, matching the production backup's safety posture.
- Added isolated development-backup tests. The full local test suite now contains **38 passing tests**.
- Guest-facing story, speech and voice-upload processing errors now return generic messages rather than exposing upstream model diagnostics, FFmpeg stderr or local paths. Diagnostic details remain in server logs. Three regression tests cover this behavior.
- The working copy's README has a deployment-description inconsistency that still needs reconciliation: one section says the apex/www landing site is served by Cloudflare Pages, while another says those hostnames route to the development application on port 8787. The actual DNS/Cloudflare route must be confirmed before editing this statement.

No production instance was restarted or modified. No live backup was restored. The local changes remain uncommitted in the dirty working tree.


### Scheduled continuation

A recurring ChatGPT audit task has been configured to continue the STE pre-release audit every four hours. It inherits the current conversation's execution environment; the next scheduled check is shown by the automation scheduler. If the Desktop Commander computer is disconnected or unavailable at a scheduled run, that run must report the limitation rather than claim to have inspected the local checkout. The recurring task is not a Windows scheduled task and does not wake the PC.


## Routing and scheduled-task verification — 2026-11-15

### Cloudflare routing investigation

- The local `.cloudflared/config.yml` contains a catch-all ingress service pointing to `http://127.0.0.1:8788`; it does not contain hostname-specific ingress rules.
- The Windows Cloudflare Tunnel task invokes `cloudflared tunnel run storytelling-engine` using that config. The task is S4U and was running during inspection.
- DNS resolution for `tyhuri.hu`, `www.tyhuri.hu`, and `story.tyhuri.hu` returned Cloudflare anycast A/AAAA addresses. Those answers confirm proxied Cloudflare DNS, but do not identify whether each hostname is routed through Pages or a Tunnel.
- The public pages could not be independently inspected with the available web fetch path during this pass. No Cloudflare dashboard/API route inventory was available.
- **Conclusion: apex/www origin remains unverified.** The README contradiction is real, but neither statement should be selected as authoritative until the Cloudflare dashboard's Pages custom-domain and Tunnel published-hostname configuration is checked. No DNS or tunnel configuration was changed.

Cloudflare documents that a published Tunnel application maps a public hostname to a local service; a tunnel's local connector configuration alone does not prove the complete public hostname inventory. See [Cloudflare Tunnel routing](https://developers.cloudflare.com/tunnel/concepts/routing/).

### Scheduled-task recheck

- Cloudflare Tunnel: S4U; currently running.
- Health monitor: Interactive; Ready; last result 0.
- Development backup: Interactive; Ready; last result 0.
- Production backup: Interactive; Ready; last result 0.

This confirms the three application maintenance/backup tasks still depend on an interactive logon. The existing recommendation remains: do not change them to S4U until mapped-drive availability and task execution context are deliberately validated.

### Current repository state

The active checkout remains `feat/tyhuri-main-landing`, tracking its remote branch. The working tree still contains staged, modified, and untracked files. No Git state-changing operation was performed during this pass.

### Audit limitations

- Public HEAD checks did not return a usable response in this pass; previously recorded successful public GET checks remain the evidence for guest/privacy/liveness routes.
- No dependency vulnerability scanner is installed in the project environment. No package installation was performed.
- No Cloudflare configuration, task definition, DNS record, service, account, or application data was modified.


## Dependency vulnerability assessment — 2026-11-15

The project virtual environment was queried directly (read-only). Installed versions match the pinned `requirements.txt`:

| Package | Installed version |
|---|---:|
| FastAPI | 0.115.12 |
| Starlette | 0.46.2 |
| python-multipart | 0.0.20 |
| Transformers | 4.57.1 |
| Uvicorn | 0.34.2 |

### Confirmed dependency exposures

**HIGH — Starlette CVE-2025-62727 (unauthenticated denial of service)**

- Installed Starlette 0.46.2 is in the affected range (>=0.39.0 and <0.49.1).
- The application mounts `StaticFiles` and uses `FileResponse`, the response paths identified in the advisory.
- Fixed in Starlette 0.49.1.
- References: https://nvd.nist.gov/vuln/detail/CVE-2025-62727 and https://github.com/advisories/GHSA-7f5h-v6xp-fcq8

**HIGH — Starlette CVE-2026-48818 (Windows UNC-path SSRF / NTLM credential exposure)**

- Installed Starlette 0.46.2 is affected: the advisory covers versions through 1.0.1 and is fixed in 1.1.0.
- The application runs on Windows and mounts Starlette `StaticFiles`; the advisory explicitly identifies this default configuration as affected.
- Fixed in Starlette 1.1.0.
- Reference: https://security-tracker.debian.org/tracker/CVE-2026-48818

**HIGH — python-multipart multipart parser denial-of-service exposures**

- Installed 0.0.20 predates the fixes for CVE-2026-40347 (fixed in 0.0.26) and CVE-2026-42561 (fixed in 0.0.27).
- This dependency is used for multipart upload handling. These are relevant to the application's public upload surface.
- References: https://security-tracker.debian.org/tracker/CVE-2026-40347 and https://security-tracker.debian.org/tracker/CVE-2026-42561

**CONDITIONAL — Transformers CVE-2025-14930**

- Installed Transformers 4.57.1 is listed as affected for GLM4 weight deserialization.
- The described vulnerable model-loading path is GLM4-specific; the application's configured XTTS speech model is not GLM4. This is not currently classified as an exploitable STE path, but model-loading inputs and any future Transformers model support should be reviewed.
- Reference: https://nvd.nist.gov/vuln/detail/CVE-2025-14930

### Remediation direction (not applied)

- Upgrade FastAPI to a current release that supports Starlette 1.x, then resolve and pin Starlette >=1.1.0. FastAPI release notes record Starlette 1.0+ support beginning with FastAPI 0.133.0; the current release notes list FastAPI 0.162.2. Verify the exact dependency constraints and Python compatibility before selecting the target.
- Upgrade python-multipart to >=0.0.27.
- Re-run the full unit/integration suite, multipart upload tests, static file delivery tests, Windows-specific path tests, and XTTS model startup/synthesis tests in an isolated environment before touching either running instance.
- Do not force-upgrade Starlette alone under FastAPI 0.115.12: that FastAPI version's dependency range does not support the Starlette 1.x line.
- No packages were installed, upgraded, or downgraded. No service was restarted.

**Release impact: NO-GO.** These are confirmed installed-version exposures, not evidence of exploitation. Dependency remediation and regression testing are required before public release.
