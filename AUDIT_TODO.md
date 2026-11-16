# StoryTellingEngine audit follow-up

Updated: 2026-11-15 (v1.0 audit resumed)

This list tracks the findings from the read-only dev/prod, public-site, email-provider and functional audit. Do not treat a passing unit test as proof of full browser or production integration.

## Latest isolated release-hardening verification — 2026-11-15

- [x] Verified the existing checkout remains at `release/ste-v1.0-rc1` / `9987fdf` and retained all pre-existing modified/untracked files. All release work remains in the physically separate `work/ste-v1.0-release-hardening` worktree.
- [x] Fresh candidate checks: isolated dependency imports and CUDA availability passed; `pip check` passed; `pip-audit --local` found no known vulnerabilities (CUDA Torch/torchaudio not auditable through PyPI); all 46 unit/integration tests passed; Python `compileall` and candidate `git diff --check` passed.
- [x] Fresh read-only security audit passed with 0 failures and 0 warnings. Both local STE health routes and public guest/health routes returned 200. Production listens on loopback `127.0.0.1:8788`; development listens on `0.0.0.0:8787`.
- [x] Fixed `deployment-audit.ps1` to inspect production health/listener state and public STE routes, verify the public unauthenticated admin denial includes all six expected security/cache headers, rely on the running named-tunnel task plus healthy public routes when process details are hidden, and return non-zero on audit failures/warnings.
- [x] Committed the deployment-audit and release-evidence update as `706e504` (`Verify production deployment audit routes`) on the isolated work branch. This commit contains audit tooling and documentation only; it does not change application runtime code.
- [!] Live production `GET /api/admin/users` returns 401 without `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control`, or `Pragma`. Source and candidate regression coverage exist; production still needs the controlled, owner-approved rollout/restart to load them.
- [ ] Re-run the refreshed deployment audit after a controlled rollout; expect current public admin-header check to fail until the live service loads the fix.
- [ ] Owner UAT, authenticated UI audio, off-site backup, unattended task decision, production package/code verification, and release approval remain open. Do not mark these complete from automated tests.
- [ ] GPT review has not been received. Upload `release-prompts/01-gpt-first-release-review.md` to the existing StoryTellingEngine release-coordination chat and submit manually if GPT feedback is required; Codex has not sent or invoked GPT for this review.

## Completed in this pass

- [x] Rechecked the working tree and confirmed the current branch is `feat/tyhuri-main-landing`; no commit or deployment was made.
- [x] Confirmed both local services answer `/health` on ports 8787 and 8788; development server restarted after email-isolation change and health is still OK.
- [x] Confirmed public guest voice-profile routes now pass the Cloudflare allowlist: `GET /public-api/voices` returns 401 (authentication required), `GET /public-api/voices/active` returns 405 (method not allowed for GET), and the sample route returns 401 rather than the previous 404.
- [x] Expanded the Cloudflare allowlist regression test to cover voice-profile collection, active selection, profile sample and profile subpaths.
- [x] Ran the current project unittest suite: 32 tests passed; Python compilation passed. `git diff --check` and staged diff check are clean apart from expected LF/CRLF notices.
- [x] Public production smoke: `/guest` 200; `/public-api/health` 200; `/public-api/admin/me` 401; `/api/status` 401. `/app` returns the shell (200), but its admin APIs remain protected.
- [x] Development and production `/health` both report Gemini configured and `speech_model_loaded=false`; live XTTS audio generation/quality cannot yet be verified.
- [x] Production backup coverage implemented with approval: `StoryTellingEngine-ProductionBackup` runs daily at 03:30 and archives only `data-prod/` to ignored `backups-prod/`; `backup_prod_data.py` uses SQLite online backup, checks SQLite integrity, verifies ZIP integrity and applies 21-day retention. The existing 03:15 development task was not modified. Initial production archive created and inspected (SQLite database snapshot plus `sharing.json`; no other production data files existed). Both backups remain on Y:; off-site disaster recovery is not provided.

## Fixes / verification to do

### P0 — production functionality

- [ ] Complete an authenticated browser test of guest voice-profile list, upload, select, rename, delete, sample preview/download and account isolation through `https://story.tyhuri.hu`.
- [x] `sharing.py` and `static/guest-app.html` are tracked by Git; the current changes are in the working tree/index and remain uncommitted. Five static assets are staged; source changes are not yet committed.
- [x] Brevo sender mismatch resolved: `noreply@story.tyhuri.hu` is active (sender ID 2). Existing API key permissions were updated; transactional test message accepted and confirmed in Gmail Inbox with correct Hungarian UTF-8 subject/body. Full verification and password-reset token workflows remain for authenticated end-to-end testing.
- [ ] Confirm Reply-To routing to `info@story.tyhuri.hu` by replying to the delivered test message and checking its destination.

### P1 — isolation and security

- [x] Development email isolation implemented: `email_service.enabled()` defaults to disabled unless `STE_ENV=production`; `STE_EMAIL_ENABLED=true` explicitly opts development into email, and `false` disables either environment. `configured()` follows the same gate. The development server was restarted to load the change; production was left running unchanged. Three isolation tests cover default-off, explicit opt-in and production default-on.
- [x] Rocky dashboard exposure reviewed: port 8766 binds `0.0.0.0`, but its enabled inbound Windows Firewall rule is Private-profile only and restricted to `LocalSubnet`; active Ethernet profile is Private. This supports LAN-only access. No firewall or bind changes made. Recheck after any network/firewall changes.
- [x] Duplicate tunnel resolved with approval: terminated orphan PID 11856. The scheduled task automatically restarted its managed tunnel as PID 27724; exactly one `cloudflared.exe` process remains. Public `https://story.tyhuri.hu/public-api/health` returned HTTP 200 after the restart.
- [x] Admin boundary response reviewed: production middleware deliberately returns 403 for cookie-authenticated unsafe `/api/` requests with missing/mismatched Origin (CSRF protection); unauthenticated `/api/status` and `/public-api/admin/me` return 401. Public `/app` returns the application shell (200), while admin APIs remain unauthenticated. The 403 is an intentional deny response, not a leak; no expectation changed.

### P2 — release hygiene and quality

- [x] `static/guest-app.html` is staged in Git (status `AM`: added to index, with later working-tree edits still unstaged). Review the staged-vs-unstaged delta before release; do not commit yet.
- [ ] Review all existing modified files before committing; current branch has multiple uncommitted changes. Do not commit secrets, runtime data or user content.
- [x] Test runner baseline confirmed: project uses standard-library `unittest`; 30 tests pass. No pytest is installed and no GitHub Actions workflow exists. No dependency added; CI adoption can be considered separately for v1.0.
- [ ] Run end-to-end desktop and Android/mobile regression: guest registration/login/logout, email verification/reset, characters, story generation/save, voice profiles, audio playback/download and cross-account isolation.
- [ ] Re-test TTS audio quality with long and short stories, including sentence endings and audio tail, after the XTTS model is available.
- [ ] Revisit the regression checklist items marked `needs retest` after the recent landing/workspace/navigation changes.

## User actions required

- [x] Brevo sender `noreply@story.tyhuri.hu` is active; no further sender setup required.
- [ ] Confirm Reply-To delivery: send a reply to the delivered test message (or a separate approved test) and verify it reaches the intended inbox for `info@story.tyhuri.hu`.
- [ ] Gmail labels/filters are outside current STE mail-delivery validation; only verify Reply-To delivery if the user confirms the target inbox. No Gmail connector access.
- [x] One approved external transactional test email was sent to `crypto.tyhuri@gmail.com`; inbox receipt and UTF-8 Hungarian rendering confirmed. Still pending: complete actual guest registration verification and password-reset flows through the public site.
- [x] Existing firewall policy explicitly labels Rocky dashboard as Private LAN and limits remote addresses to `LocalSubnet`; no product decision needed unless intended exposure differs.
- [x] Approved and completed: orphaned Cloudflare process terminated; the scheduled task restarted its managed process (PID 27724). Exactly one named-tunnel process remains and public health returned HTTP 200.
- [ ] Review and approve the current Git changes before commit/release. Five required static assets are staged; implementation/tests remain unstaged. Working and staged `git diff --check` are clean apart from line-ending notices. No suspicious runtime/secret paths are staged. No commit, push or deployment was performed.

## Guardrails

- No Gmail connector was used. One approved Brevo test email was sent and confirmed delivered. No guest registration, story generation or audio generation was initiated.
- The approved development-server restart and duplicate tunnel cleanup were performed. No DNS, Brevo account, or production application configuration was changed.
- The unit-test change and this todo file are local working-tree edits only; they have not been committed or deployed.


## 2026-11-15 continuation — production backup, smoke tests and firewall review

- [x] Added automated tests for the production backup script. The tests verify production-only archive contents, SQLite restore/query integrity, stale-archive pruning and fail-closed behavior when the required production database is missing.
- [x] Hardened backup_prod_data.py: a missing production SQLite database now aborts instead of creating a misleading partial archive; archive names include microseconds to avoid same-second collisions; failed archive creation removes the partial ZIP.
- [x] Full suite now passes: 32 tests, 0 failures. Python compilation and git diff --check pass (only expected LF/CRLF notices).
- [x] Re-ran the production backup using the hardened script. A fresh archive was created under backups-prod/ containing the database snapshot and sharing.json.
- [x] Smoke-tested local development and production health, production guest/privacy/public health, and public-domain guest/privacy/public health: all returned HTTP 200. Public unauthenticated /api/status returned 401.
- [x] Updated the privacy notice effective date to 2026-11-15 and clarified the separate 03:15 development / 03:30 production backup jobs, 21-day retention and same-drive limitation. README backup section was reconciled; its duplicate appended section was removed.
- [ ] Security finding requiring owner decision: an enabled inbound Windows Firewall rule named python.exe was observed allowing TCP and UDP on any local port from any remote address on the Private profile. The active Ethernet profile is Private. The rule is specifically bound to C:\\users\\tyhuri\\appdata\\local\\programs\\python\\python313\\python.exe. The currently observed matching listener is port 8765, serving the AI Desktop Assistant project directory; it does not match the Python 3.11 executable used by STE on ports 8787/8788 or Rocky's Python 3.11 services. It still permits any remote address on the Private profile to reach any port opened by that Python 3.13 executable. Do not change it without confirming intended LAN exposure; narrow it to the required listener port and LocalSubnet if broad access is not intended.
- [ ] Both daily backup tasks report Logon Mode: Interactive only. They are not guaranteed to run when the user is logged off. Changing to an unattended task principal may require a credential or task-logon decision; no change was made.
- [ ] Port 8787 (STE development) listens on 0.0.0.0 and has an enabled Private-profile inbound rule. This is consistent with LAN development access, but its exposure depends on the Windows network remaining Private and the router's LAN/guest isolation. No firewall or bind changes made.
- [ ] Remaining manual workflows: authenticated guest account/email verification/password reset, voice-profile UI, story generation/save, audio generation/playback, cross-account isolation, desktop/mobile browser regression, Reply-To routing and XTTS quality (model still not loaded).
- No email was sent. No credentials, DNS, firewall rules, service bindings, deployment or Git release actions were changed.

- [x] Privacy-notice accuracy follow-up: clarified that deleting an account does not immediately purge already-created backup archives; those copies remain until the scheduled cleanup, with a planned 21-day retention window. Because both tasks are Interactive-only, missed runs can extend actual retention. This is now explicit in the public notice.

- [x] Health-monitor false-restart bug fixed. monitor.log showed 99 Cloudflare restart requests across the retained event history. Root cause: the non-interactive/S4U monitor context could not enumerate the cloudflared process (matching_processes=0) even while Task Scheduler reported the tunnel task Running; the old OR condition restarted a healthy tunnel. The monitor now treats Task Scheduler state as authoritative, uses process enumeration only for orphan cleanup/diagnostics, and waits up to 12 seconds after a genuine restart. PowerShell parser validation passed. Triggered the monitor through Task Scheduler at 02:33:20: it logged the tunnel task healthy despite process details being hidden, and the tunnel task LastRunTime remained 02:32:26 (no restart). Manual Bypass run also passed. The monitor state was cleared; ntfy is not configured, so no push was sent.
- [x] Health-monitor fix syntax-checked and manually exercised using the scheduled task's ExecutionPolicy Bypass: it reported StoryTellingEngine, Cloudflare tunnel, Rocky dashboard and Rocky phone companion healthy. A separate scheduled-context test confirmed the tunnel task's LastRunTime did not change and no restart occurred. The false alarm state was cleared after verifying public health 200; no ntfy topic is configured.
- [x] Health-monitor log concurrency test passed: held the global mutex in one process and launched a second hidden monitor instance; the second exited 0 and monitor.log start count remained 314 before/after. The last 100 log lines contain zero Add-Content/file-sharing errors. The monitor task is configured Hidden and the script no longer uses Add-Content.
- [ ] Health monitor task itself is configured for Interactive logon as tyhuri. It will not run while the user is logged off; the named Cloudflare tunnel task is S4U and can continue. Changing the monitor task to S4U/unattended execution is a separate task-principal decision; no change made.
- [x] Actual production archive restore spot-check passed: newest live ZIP extracted to a temporary directory; SQLite integrity_check returned ok; sharing.json parsed as valid JSON; temporary restore directory removed. No live production files were modified or displayed.


## 2026-11-15 continuation — Python 3.13 listener and audit-script correction

- [x] Mapped the Python 3.13 listener: PID 30240, executable `C:\\Users\\tyhuri\\AppData\\Local\\Programs\\Python\\Python313\\python.exe`, command `-m http.server 8765 --bind 0.0.0.0 --directory "Y:\\_temp\\3DP\\3DP_makes\\Bambu\\_PROJECTS\\AI Desktop Assistant"`. Parent PID 32960. This is a static directory server for the separate AI Desktop Assistant project, not StoryTellingEngine.
- [x] Confirmed the matching inbound Windows Firewall rules are enabled on the Private profile for this Python 3.13 executable. The listener uses TCP only; the paired UDP allow rule is not needed by Python's built-in HTTP server. The prior broad scope remains: all local ports / all remote addresses as previously observed. No firewall changes were made.
- [ ] Owner decision: narrow this Python 3.13 rule to TCP local port 8765 and RemoteAddress LocalSubnet; disable/remove the matching UDP rule. This preserves trusted-LAN access while removing unnecessary all-port/all-remote scope. If this directory server is not needed, stopping it and disabling both rules is the tighter option. No changes until explicitly approved.
- [x] Re-ran the project read-only security audit and found two audit-script expectation errors, not application failures: it expected only HTTP 404 although the admin endpoint correctly denied the probe with HTTP 403; and it incorrectly expected Rocky dashboard port 8766 to bind loopback although its separately reviewed firewall rule provides LocalSubnet-only access.
- [x] Corrected `security-audit.ps1`: accepts 401/403/404 as deny responses for the spoofed Cloudflare/admin probe, and treats the separate Rocky listener as a warning rather than incorrectly asserting loopback binding. No service, network, firewall, or DNS configuration was changed.
- [x] Re-ran `security-audit.ps1`: 0 failures, 0 warnings. Source-control secret hygiene, security headers, external admin denial, all firewall profiles enabled, STE listener and Rocky listeners passed.
- [x] Re-ran the full unittest suite: 32 tests passed, 0 failures.


## 2026-11-15 continuation — manual acceptance plan and release audit refresh

- [x] Created `tests/USER_ACCEPTANCE_TESTS_V1.0.md` with reproducible desktop/mobile test cases for public landing/navigation, registration, verification, login/logout, password reset, characters, story generation/library, voice profiles, audio, cross-account isolation, admin boundaries, privacy and the full user journey. It includes result recording and safe-use guidance. The owner will execute these tests later; no real guest workflow was initiated by this audit.
- [x] Created `BACKLOG.md` and recorded the post-v1.0 Contact Support button + form, delivering to `support@story.tyhuri.hu`. No feature implementation was started.
- [x] Re-ran the full standard-library unittest suite: 32 tests passed, 0 failures. Python compilation passed. Both staged and unstaged `git diff --check` passed; only expected LF/CRLF conversion notices were emitted.
- [x] Re-ran `security-audit.ps1`: 0 failures, 0 warnings. Re-ran `deployment-audit.ps1`: local STE health, Rocky dashboard, Rocky phone companion and named tunnel passed; Quick Tunnel absence is expected because the named tunnel is active.
- [x] Rechecked local production endpoints: `/health`, `/guest`, `/privacy`, `/public-api/health` returned 200; `/api/status` and `/public-api/admin/me` returned 401 without an admin session.
- [x] Rechecked public production endpoints: root redirects (302), `/guest`, `/privacy` and `/public-api/health` return 200; unauthenticated `/api/status` and `/public-api/admin/me` return 401.
- [x] Confirmed the branch is `feat/tyhuri-main-landing`, tracking `origin/feat/tyhuri-main-landing`, with zero ahead/behind commits. Working tree remains dirty; implementation changes are unstaged and five static assets remain staged. No commit, push, tag or deployment.
- [x] Confirmed `.env`, `data/`, `data-prod/`, `backups/`, `backups-prod/`, `logs/` and `.venv/` are ignored and absent from Git's tracked files. The production backup folder remains ignored.
- [x] Removed an accidental standalone `.gitignore` ignore pattern from `.gitignore`; this avoids unintentionally ignoring nested ignore files. No runtime data or configuration changed.
- [x] Owner decision: omit the residential postal address from the public privacy notice for the initial free launch. `static/privacy.html` now lists the data controller's name and `info@story.tyhuri.hu` as the privacy contact. This is an owner-directed privacy choice, not a determination that Hungarian address-disclosure requirements do not apply. Legal applicability remains unresolved; reassess before monetization or sooner if an authority/legal adviser requires disclosure.
- [x] DNS/delegation verified via the configured system resolver: apex, www and story hostnames resolve to Cloudflare; NS records are `kiki.ns.cloudflare.com` and `dimitris.ns.cloudflare.com`. Direct DNS queries to 1.1.1.1 time out from this host, so the deployment audit now uses the configured resolver. No DNS records or resolver settings were changed.
- [ ] Scheduled tasks still use Interactive logon: development backup 03:15, production backup 03:30 and health monitor. Their latest recorded run results are 0, but unattended execution while logged off is not guaranteed. Owner decision remains open; no principal changes made.
- [ ] XTTS speech model remains not loaded; live audio generation/playback acceptance is blocked.
- [ ] User acceptance tests remain for owner execution; see `tests/USER_ACCEPTANCE_TESTS_V1.0.md`.
- [ ] Untracked helper `_tmp_readability_update.ps1` and UX screenshots remain preserved and uncommitted pending content/ownership review. Do not stage them blindly.
- No user account, story, voice upload, email send, service restart, firewall/DNS change, commit, tag, push or deployment occurred in this continuation.


- [x] DNS audit false-warning corrected: direct queries to 1.1.1.1 time out from this host, but the configured system resolver (103.86.96.100) resolves the apex, www and story hostnames to Cloudflare addresses and returns Cloudflare NS records (`kiki.ns.cloudflare.com`, `dimitris.ns.cloudflare.com`). Updated `deployment-audit.ps1` to use the configured system resolver and to report resolver errors accurately rather than claiming the domain is undelegated. No DNS records or resolver settings were changed.


## 2026-11-15 continuation — code review and encoding cleanup

- [x] Reviewed the main backend/security/backup/email diffs and the staged-vs-unstaged state. Branch remains `feat/tyhuri-main-landing`, tracking origin with no ahead/behind commits. No commit, push, tag or deployment.
- [x] Corrected literal `?` substitutions in six Hungarian guest-facing fallback/error messages in `app.py` (story generation, speech generation, voice upload/replacement and voice-section merge) and corrected corresponding sanitization-test fixtures. These were source-text defects, not a terminal display issue.
- [x] Added a regression row for sanitized Hungarian API error text; it passes the focused unit tests and UTF-8 source assertions.
- [x] Full unittest suite: 38 tests passed, 0 failures. Targeted Python compileall and staged/unstaged `git diff --check` passed; only expected LF/CRLF notices remain.
- [x] Inspected the untracked backlog and Cloudflare fallback deployment notes. The fallback is correctly documented as not independently switching `story.tyhuri.hu` by itself; real failover requires separate Cloudflare edge routing and an alternate origin. No Cloudflare deployment or DNS changes made.
- [ ] Continue review of remaining untracked scripts/assets and staged-vs-unstaged UI diffs. Preserve all untracked files; do not stage blindly.
- Existing release blockers remain: authenticated owner UAT, XTTS model/audio validation, Reply-To routing verification, Interactive-only scheduled tasks, and unresolved legal address-disclosure applicability. No new user action is needed for the routine code-review items.


## 2026-11-15 continuation — recovery localization

- [x] Localized the remaining XTTS/GPU recovery action messages to Hungarian.
- [x] Added a focused mocked recovery test covering XTTS release, GPU cache cleanup, Gemini/Ollama status and voice-profile count; updated the regression checklist.
- [x] Full unittest suite now passes: 39 tests, 0 failures. Targeted Python compilation and staged/unstaged `git diff --check` pass (only expected LF/CRLF notices).
- [x] Reviewed the untracked temporary readability helper and immediate-production-backup wrapper. The readability helper is retained as an untracked historical artifact; the backup wrapper only invokes the reviewed production-only backup script. Neither was staged or executed during this continuation.
- [ ] Continue release review. Two newly added static files (`static/guest-app.html` and `static/maintenance.html`) have both staged and unstaged versions (`AM`); the index contains earlier snapshots. Do not commit until the final working versions are explicitly reviewed and staged intentionally.


## 2026-11-15 continuation — final automated smoke pass

- [x] Full standard-library unittest suite: 39 passed, 0 failures. Targeted compileall passed. Staged and unstaged `git diff --check` passed; only line-ending conversion notices.
- [x] Read-only `security-audit.ps1`: 0 failures, 0 warnings. Firewall profiles enabled; external admin probe denied (403); secret/data ignore checks passed.
- [x] Read-only `deployment-audit.ps1`: local STE health, Rocky dashboard/phone companion, named tunnel process and scheduled task passed; DNS nameservers resolved through system resolver. Quick Tunnel absence is expected because the named tunnel is active. No services, ports, DNS records, firewall rules or tunnel processes changed.
- [x] Local dev, local production and public `/privacy` returned 200; all three responses omit the postal-address label and previous residential street text. Public `/guest` and `/public-api/health` returned 200; unauthenticated `/api/status` and `/public-api/admin/me` returned 401.
- [x] Branch remains `feat/tyhuri-main-landing`, exactly synchronized with origin (0 ahead / 0 behind). Working tree remains dirty; five static assets staged, with later unstaged changes to `guest-app.html` and `maintenance.html`. No commit, push, tag, merge, deployment or release.
- [ ] Manual authenticated desktop/Android UAT remains owner work. XTTS remains unloaded, so audio acceptance is blocked. Reply-To routing remains unverified. Scheduled backup/monitor tasks remain Interactive-only. Address-disclosure applicability remains unresolved.


- [x] README consistency follow-up: removed a contradictory statement claiming the Tyhuri apex/www Pages hosts route through the STE development listener. README now consistently states that only `story.tyhuri.hu` uses the named tunnel to production port 8788; apex/www are independent Cloudflare Pages hosts. Added a documentation regression row.


## 2026-11-15 continuation — XTTS isolated audio validation

- [x] Confirmed the XTTS-v2 cache is complete, including `model.pth` (~1.87 GB), config, vocabulary and speaker embeddings.
- [x] Isolated CUDA initialization passed on NVIDIA GeForce GTX 1070 (8 GB): 75.9 s init, ~1.78 GiB allocated, clean release.
- [x] Isolated Hungarian synthesis passed using `static/voices/builtin_female.wav`: model init 93.9 s, synthesis 27.3 s; generated a valid mono, 16-bit, 24 kHz WAV of 11.43 s / 548,556 bytes. Output was held in a temporary directory and removed automatically. GPU memory returned to baseline after process exit.
- [x] No running STE process, database, persistent audio output or user data was modified. Development and production health continue to report `speech_model_loaded=false` as expected because each service loads XTTS lazily.
- [ ] Owner UI acceptance remains: generate/play/download speech from the authenticated guest workspace and verify saved story/audio behavior. The isolated test does not replace UAT-033.
- [ ] Scheduled tasks remain Interactive logon. Last results for daily backup and production backup were 0; health monitor last result was 0. No principal changes made.

## 2026-11-15 isolated Codex continuation — dependency advisories

- [x] Reviewed current GitHub advisories. Starlette 1.1.0 is within the affected range for GHSA-82w8-qh3p-5jfq (fixed in 1.3.1); python-multipart 0.0.27 is affected by GHSA-5rvq-cxj2-64vf (fixed in 0.0.30) and GHSA-v9pg-7xvm-68hf (fixed in 0.0.31).
- [x] Updated only the isolated worktree's requirements to Starlette 1.3.1 and python-multipart 0.0.33; FastAPI remains 0.133.0. The 0.0.33 release supports Python 3.11 and includes additional upload/decoding fixes. No packages were installed in the original `.venv` or production.
- [x] Added `requirements-test.txt` for the ASGI test client, without adding test-only dependencies to production requirements.
- [x] Fresh isolated environment installed `requirements-test.txt` and the CUDA 12.1 PyTorch/torchaudio pair specified separately in `setup.ps1`. `pip check` passed; FastAPI, Starlette, multipart, Coqui TTS, Torch and Torchaudio imports passed; CUDA was available. The original `.venv` and production remain untouched.
- [x] Added `tests/test_response_security_headers.py`; the early unauthenticated production admin API 401 has the expected security and no-cache headers in the isolated middleware test.
- [x] The full 46-test unittest suite passed (0 failures) in the clean isolated environment. This included end-to-end in-process ASGI multipart tests for single-file and six-section uploads using the candidate parser, FFmpeg conversion, synthetic data paths and cleanup checks.
- [x] Reworked the admin 401 regression to use the complete ASGI middleware stack through `TestClient`; all expected security and cache headers passed.
- [x] Remediated isolated dependency scan findings: candidate now pins Transformers 5.10.4 and Hugging Face Hub 1.33.0 (Coqui TTS 0.28.0 release notes support Transformers 5.1+), and setup-script pip/setuptools/wheel upgrades completed in the isolated environment. Full `pip-audit --local` reports no known vulnerabilities; full requirements resolver, `pip check`, Coqui/Torch imports and all 46 tests pass. XTTS synthesis under the new Transformers version remains unverified because the isolated worktree has no model cache; owner audio acceptance remains open.


## 2026-11-15 — owner decisions recorded

- [x] Owner accepts same-drive local backups for the free v1.0 release; encrypted off-site backup is deferred. Keep the disaster-recovery limitation explicit; do not configure a new destination in this release.
- [x] Owner accepts Interactive-logon scheduled tasks for v1.0. Do not change task principals. Document that backups and monitoring are not guaranteed to run while Windows is logged out.
- [!] Production public unauthenticated admin endpoint still returns 401 without the six expected security/cache headers. Candidate source test passes; live service has not loaded the fix. Remains a P1 release gate.
- [ ] Owner UAT remains outstanding, including authenticated audio generation/playback/save/download, cross-account isolation, desktop/mobile workflow and Reply-To routing.


## 2026-11-15 — rollout and production verification

- [x] Resolved the candidate XTTS compatibility issue: Transformers 5.10.4 requires the newer Torch dtype used by its model-loading path. Updated the candidate and setup script to Torch/torchaudio 2.7.1+cu126; GTX 1070 CUDA and real Hungarian XTTS synthesis now pass.
- [x] Created and verified the pre-rollout production data backup and saved the previous package inventory plus requirements/setup files.
- [x] Staged the verified release environment, swapped it into the active production checkout with the previous environment preserved for rollback, and restarted both STE instances.
- [x] Local and public smoke checks pass, including production loopback binding, named tunnel, guest/privacy/health routes and the unauthenticated admin 401 with all six security/cache headers.
- [x] Refreshed deployment audit: 0 failures, 0 warnings.
- [ ] Owner UAT remains outstanding; the release is deployed but not finally approved or Git-tagged/published.


## 2026-11-15 — Guest workspace responsive regression (candidate only)

- [x] Reproduced the narrow diagnostics collapse from the owner screenshot: four equal-width status columns plus `overflow-wrap:anywhere` allowed each card to become a very narrow vertical strip and push the selected page content below the visible area.
- [x] Updated both guest workspace templates to size status cards to a 150px minimum track and wrap their text at word boundaries; the standalone Karakterek template retains its mobile 2-column and very-narrow 1-column breakpoints.
- [x] Added regression coverage for responsive status sizing, readable text wrapping, and route-to-content mappings for Hangprofilok, Meseírás and Mesekönyvtár.
- [x] Candidate test suite: 49/49 passed. Targeted responsive tests: 3/3 passed. `git diff --check`: passed (pre-existing line-ending notices only).
- [ ] Browser-rendered desktop and narrow-width verification remains outstanding because the available browser control rejected a local preview URL. The uploaded screenshot was inspected; it shows the status-card collapse described above. Owner UAT should verify all four pages before release.
- No deployment, restart, merge, push or tag was performed; production remains unchanged.


## 2026-11-15 — Guest UI UAT regression fix (candidate only)

- Owner reported that Hangprofilok, Meseírás and Mesekönyvtár displayed only the status/diagnostics panel, and that the Karakterek status panel collapsed into narrow vertical text at a narrow browser width.
- Candidate changes: hardened the shared guest status panel width/grid/wrapping rules for embedded narrow viewports; added equivalent responsive status-grid safeguards to the standalone guest-characters page; normalized guest-page route aliases and made active-page visibility explicit with `aria-hidden` state.
- Changed candidate files: `static/guest-app.html`, `static/guest-characters.html`.
- Not deployed. Production remains unchanged pending verification and owner UAT.
- Verification: running the candidate unittest suite; visual browser verification at desktop and narrow widths remains outstanding. Do not mark this UAT item passed until a browser retest confirms all four pages render their actual content.


## 2026-11-15 — Guest UI blank-page regression
- [x] Root cause identified: missing closing `</section>` for `#guestHome` nested all workspace pages inside home.
- [x] Candidate HTML structure fixed; responsive diagnostics layout hardened on shared and standalone characters pages.
- [x] Added DOM-structure/responsive regression tests.
- [x] Browser verified all four pages at 1440 px and 390 px; 52/52 tests, compileall and diff check passed.
- [ ] Owner to verify preview in their browser; only then consider a separately authorized production rollout.
- [ ] Do not deploy this candidate patch yet.

## 2026-11-15 — guest and admin UI UAT fixes (candidate only)

- [x] Fixed guest route selection and status visibility so Hangprofilok, Meseírás and Mesekönyvtár show their own workflow content; Kezdőlap hides the status panel.
- [x] Added Vissza/Következő navigation across Hangprofilok → Karakterek → Meseírás → Mesekönyvtár.
- [x] Restored admin voice selection with the two built-in profiles plus any valid saved custom profiles; built-in profiles cannot be renamed or deleted.
- [x] Standardized admin navigation on `/app`, `/characters` and `/admin/users`; fixed checkbox text alignment on Megosztás and Karbantartás.
- [x] Candidate browser checked at desktop and 390px phone width; all guest pages show their content and the document has no horizontal overflow.
- [x] Candidate automated suite: 61/61 passed; compile and diff checks passed.
- [ ] Owner UAT on `http://127.0.0.1:8790` before any separate rollout. The preview uses isolated `.preview-data` and does not include the owner’s custom voice sample.
- `/characters` remains the dedicated route because `/app` has no `page-characters` view; its navigation is now consistent with the admin pages.

## 2026-11-15 — guest workflow copy and story-audio behavior (candidate only)

- [x] Reordered the homepage description tiles to Hangprofilok → Karakterek → Meseírás → Mesekönyvtár.
- [x] Unified guest sample upload/replace into one file picker. A built-in voice selection creates a new custom profile; selecting a custom profile replaces its sample in the same field, with a download-first confirmation. The guide recommends one 30–90 second sample of any text or separately recording the six supplied sections.
- [x] Rewrote the character guide to explain that all filled fields reach the generator as optional references. The prompt uses relevant details naturally and does not force every trait into each story.
- [x] Changed the button to “Felolvasás generálása”. Regenerating audio asks before replacing the current story audio; saving a loaded library story updates that row and its audio instead of creating a duplicate story.
- [x] Candidate tests cover the character prompt, story update ownership and single-row update. Owner UAT remains open.
- Note: the 30–90 second duration is a recommendation shown in the UI; the existing upload validator remains 4–600 seconds.
- Final verification for the workflow refinements: **67/67 candidate tests passed**, Python compile passed, and `git diff --check` passed. Browser verified homepage tile order and guest screens at desktop and 390px widths.
