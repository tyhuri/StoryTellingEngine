# StoryTellingEngine v1.0 — Pre-release Audit Status

**Audit date:** 2026-11-15  
**Release branch:** `release/ste-v1.0-rc1`  
**Latest RC commit:** see `git log -1` on the release branch
**Status:** **NOT RELEASE-READY — NO-GO**  
**Scope:** StoryTellingEngine at `story.tyhuri.hu`. The separate `tyhuri.hu` landing page is excluded.

## Latest continuation — 2026-11-15

- The mandatory repository copy of `Y:\_temp\StoryTellingEngine\STE_RELEASE_HANDOVER_CURRENT_2026-11-15.md` is missing. The canonical owner tracker `Y:\_temp\StoryTellingEngine\thyuri_todo.md` was present and read. The missing handover is reported rather than silently skipped; the owner instructions in the active Codex conversation remain in force.
- Current live/source checkout remains physically separate at `Y:\_temp\StoryTellingEngine\XTTS-Phone-Prototype`, branch `release/ste-v1.0-rc1`, HEAD `9987fdfa785fcbc1b74ef72ccd9bf851a1de1c53`. Its modified `AUDIT_TODO.md`, `tests/REGRESSION_CHECKLIST.md`, `tests/USER_ACCEPTANCE_TESTS_V1.0.md` and untracked `_tmp_readability_update.ps1`, `tyhuri-site/` were left untouched.
- Release engineering continues only in `Y:\_temp\StoryTellingEngine\STE-RC1-audit-work`, branch `work/ste-v1.0-release-hardening`, based on `9987fdf`; at test time its HEAD was `593eebdbe009ad54b7f96e9fa3571d58dd9f1c1f`. No merge, push, tag, deployment, production configuration change or service restart occurred.
- The verification and deployment-audit correction were committed in isolated commit `706e504` (`Verify production deployment audit routes`). At the time of that commit, it was the isolated worktree HEAD. It changes the read-only deployment audit and release evidence only; no application runtime code changed in that commit. The upload prompts and empty test temp root remain untracked and excluded from the release commit.
- A fresh candidate environment check reported Python 3.11.9, FastAPI 0.133.0, Starlette 1.3.1, python-multipart 0.0.33, Transformers 5.10.4, Hugging Face Hub 1.33.0, Torch 2.5.1+cu121 and CUDA available. `pip check` passed. `python -m pip_audit --local` reported no known vulnerabilities; Torch and torchaudio were skipped because their CUDA wheel versions are not indexed on PyPI. This does not establish the live production package inventory.
- Fresh isolated verification: all 46 unittest tests passed; `compileall` passed; `git diff --check 9987fdf..HEAD` passed. The first sandboxed test attempt produced false failures because the sandbox temp folder denied atomic replacement and blocked asyncio socketpair; the final run used a temp directory under the isolated worktree and normal socket support. The live checkout and its virtual environment were not used for these tests.
- Fresh read-only `security-audit.ps1`: 0 failures, 0 warnings. Fresh `deployment-audit.ps1` before its update checked only development health and could report success while production was down. It now checks both local STE listeners, enforces production loopback-only binding, public guest/health routes and the public unauthenticated admin API's 401 response and six security/cache headers. Its current live probes verified production `/health` 200, public `/guest` 200, public `/public-api/health` 200, and `/api/admin/users` 401 **without** `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control` or `Pragma`. The P1 header gap remains present in the running production instance.
- The refreshed deployment audit now treats an invisible named-tunnel process as healthy only when its scheduled task is Running and the public STE routes respond. It also flags non-loopback production listeners and returns exit code 1 for verified failures. The public routes and task passed; command-line process visibility remains unavailable to this audit context. Quick Tunnel is not required while the named tunnel serves the public routes. The audit parsed and completed with 1 failure / 0 warnings for the six missing production headers.
- Created uploadable prompts under the isolated worktree's untracked `release-prompts/` directory. These are owner-upload materials and are not included in the application candidate. GPT review has not happened; do not claim otherwise.
- Current owner blockers remain: GPT review pending owner upload/submission; off-site backup destination/retention and logged-out task expectations need a decision; manual UAT (especially authenticated audio and account isolation) remains undone; production deployment/backup/restart plan and final release approval remain pending. Source readiness and production readiness are separate.
- **Current release decision remains NO-GO.** The live production 401 security-header gap, unverified deployed code/packages, manual owner UAT, and incomplete off-site recovery are unresolved.

## Guest UI responsive regression follow-up — 2026-11-15

- Owner screenshot reproduced the shared failure mode: four forced equal-width status cards combined with anywhere-wrapping let cards collapse into tall, character-by-character columns, pushing page content out of view.
- Candidate-only changes in `static/guest-app.html` and `static/guest-characters.html` set a 150px minimum status-card track, allow the grid to reflow based on available width, and use word-boundary wrapping. The mobile and ultra-narrow breakpoints remain in place.
- Added `tests/test_guest_responsive_layout.py` to protect the layout rules and the route/content mappings for Hangprofilok, Meseírás, Mesekönyvtár and Karakterek.
- Targeted responsive tests: **3/3 passed**. Full candidate suite: **49/49 passed**. `git diff --check`: passed, with only existing markdown line-ending notices.
- The screenshot was inspected, but rendered desktop/narrow browser verification could not be completed because the available browser control rejected the local preview. Owner UAT remains required for all four pages.
- No deployment, restart, merge, push or tag was performed. Production remains unchanged; release remains **NO-GO** pending existing gates and owner UAT.

## Current isolated audit continuation — 2026-11-15

- The source checkout remains at `release/ste-v1.0-rc1`, HEAD `9987fdf` (`Record isolated restore swap rehearsal`). The original checkout was not modified during this continuation. Its pre-existing modified files (`AUDIT_TODO.md`, `tests/REGRESSION_CHECKLIST.md`, `tests/USER_ACCEPTANCE_TESTS_V1.0.md`) and untracked `_tmp_readability_update.ps1` and `tyhuri-site/` were preserved.
- The canonical owner-only `thyuri_todo.md` in the workspace root is the sole owner task list. It retains the owner's decisions and manual UAT/approval items; Codex engineering tasks are tracked in this report and `AUDIT_TODO.md`.
- Audit changes are isolated in the physically separate worktree `Y:\_temp\StoryTellingEngine\STE-RC1-audit-work`, on `work/ste-v1.0-release-hardening`, based on `9987fdf`. The original checkout's branch and dirty files remain unchanged.
- The candidate hardening commit is `737def8` (`Harden RC1 dependencies and release evidence`); later isolated commits record the candidate and direct GPT review workflow. All are on the working branch only; nothing has been merged to RC1 or pushed.
- `d036a79` remains the RC branch base on local `main`; the current RC HEAD is seven commits ahead. The branch diff has 57 paths and no tracked `tyhuri-site/` files.
- At the RC HEAD, source pinned FastAPI 0.133.0, Starlette 1.1.0 and python-multipart 0.0.27. Advisory review found Starlette 1.1.0 is affected by [GHSA-82w8-qh3p-5jfq](https://github.com/advisories/GHSA-82w8-qh3p-5jfq) (fixed in 1.3.1) and python-multipart 0.0.27 is affected by [GHSA-5rvq-cxj2-64vf](https://github.com/advisories/GHSA-5rvq-cxj2-64vf) (fixed in 0.0.30) and [GHSA-v9pg-7xvm-68hf](https://github.com/advisories/GHSA-v9pg-7xvm-68hf) (fixed in 0.0.31). The isolated candidate uses Starlette 1.3.1 and python-multipart 0.0.33; FastAPI remains 0.133.0. FastAPI 0.133.0 declares `starlette>=0.40.0` in its [official metadata](https://github.com/fastapi/fastapi/blob/0.133.0/pyproject.toml); GPT's concern that this range might be misstated was checked and the report's constraint is accurate. The official [python-multipart 0.0.33 release notes](https://github.com/Kludex/python-multipart/releases/tag/0.0.33) state Python 3.11+ support and fixes for upload/decoding edge cases. A fresh isolated environment completed the repository's `setup.ps1` dependency sequence (CUDA 12.1 Torch pair, then test/runtime requirements), `pip check` passed, and imports including Coqui TTS succeeded with CUDA available. The complete 46-test suite passed against these packages.
- The existing local `.venv` still has FastAPI 0.115.12, Starlette 0.46.2 and python-multipart 0.0.20. These installed packages were inspected only; no install or restart was performed. Production installed versions remain unknown.
- The security response middleware applies headers to early 401 responses in source. An isolated ASGI `TestClient` regression test exercises the full middleware stack and verifies the unauthenticated admin API 401 includes the security headers and API no-cache headers; it passed.
- Read-only public probes confirmed `/guest` and `/public-api/health` return HTTP 200 with their expected security headers; `/api/admin/users` returns HTTP 401 but is missing all six expected security/cache headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control`, `Pragma`). The local fix is not reflected in the live response. No deployment/restart was performed.
- Current scheduled-task metadata was inspected read-only: Cloudflare tunnel Running as S4U; health monitor Ready/Interactive (last result 0); daily development and production backups Ready/Interactive (last results 0; next runs 03:15 and 03:30 on 2026-11-16). No task setting changed. Interactive logon still does not guarantee logged-out operation.
- Coqui TTS [v0.28.0 release notes](https://github.com/idiap/coqui-ai-TTS/releases/tag/v0.28.0) explicitly support Transformers 5.1+. The isolated candidate now pins non-yanked Transformers 5.10.4 and Hugging Face Hub 1.33.0; pip's resolver accepts the full manifest with the existing CUDA Torch 2.5.1 pair. The setup-script pip/setuptools/wheel upgrade was also completed in the isolated environment (pip 26.3, setuptools 84.2.1, wheel 0.48.0). `pip check`, FastAPI/Coqui/Torch imports and CUDA availability pass. A full local `pip-audit --local` scan reports no known vulnerabilities. The candidate worktree has no XTTS model cache, so Transformers 5.10.4 audio synthesis has not been independently exercised; retain the owner UI audio acceptance gate.
- Test evidence from this continuation: the complete **46-test** unittest suite passed (0 failures) in the isolated worktree with FastAPI 0.133.0, Starlette 1.3.1, python-multipart 0.0.33, Transformers 5.10.4, Hugging Face Hub 1.33.0 and HTTPX2 2.16.0. The CUDA 12.1 Torch/torchaudio pair was installed exactly as `setup.ps1` specifies; the source checkout's `.venv` was not modified.
- Candidate multipart integration checks posted a synthetic single-file WAV and six WAV sections through the full in-process ASGI stack. Both parsed and converted successfully to mono 24 kHz audio; profile persistence and temporary-file cleanup passed. These are backend upload checks, not browser UAT or a live HTTP/network test.
- Initial local probes of ports 8787/8788 were unreachable from this execution context; later network-enabled public probes succeeded as summarized above. Local listener reachability remains unverified; the public response statuses and header gap are verified.
- Existing local audit evidence in `AUDIT_TODO.md`, `tests/REGRESSION_CHECKLIST.md` and `tests/USER_ACCEPTANCE_TESTS_V1.0.md` documents successful isolated CUDA/XTTS Hungarian synthesis, including a valid WAV result. This continuation did not independently reproduce that synthesis. The project model directory is absent; the default Coqui cache path was observed, but its contents could not be enumerated in this execution context. No model download was attempted. UAT-033 remains open for the authenticated UI flow, playback, saved audio and download.
- A disposable development restore rehearsal passed in this worktree using synthetic account/story data: backup archive created; ZIP and SQLite integrity plus account/story/sharing/voice marker contents verified; staged directory swapped into a disposable app data path; prior target preserved as rollback; the app module loaded against restored data and health functions returned OK. No live database or service was used. A real Uvicorn/HTTP smoke was not possible in this execution context; independent off-site backup remains outstanding.
- The root `thyuri_todo.md` is the canonical owner tracker. It records the remaining decisions, UAT and production authorization gates; the temporary duplicate owner list in this worktree was removed.
- New worktree-only change: `tests/test_response_security_headers.py` adds regression coverage for the production unauthenticated admin API 401 response.

## Verified results

The results below are from earlier audit runs and remain historical unless the current isolated continuation above explicitly updates them.

| Area | Result | Evidence |
|---|---|---|
| Automated Python tests | PASS (clean candidate environment) | 46 tests passed, 0 failures, including in-process single/six-part multipart upload tests |
| Python syntax | PASS | `py_compile` passed for changed application/security/test modules |
| Dependency resolution | PASS (historical; pins superseded) | Earlier dry-run resolved FastAPI 0.133.0, Starlette 1.1.0, python-multipart 0.0.27; the latter two pins now require security remediation |
| Upgraded dependency compatibility | PASS (isolated candidate environment) | Full manifest resolver accepted FastAPI 0.133.0, Starlette 1.3.1, multipart 0.0.33, Coqui 0.28.0, Transformers 5.10.4, Hub 1.33.0 and CUDA Torch 2.5.1; `pip check`, imports, CUDA availability and all 46 tests passed. |
| Dependency vulnerability scan | PASS (isolated installed environment) | `pip-audit --local` reports no known vulnerabilities after updating Transformers/Hub and the setup-script pip/setuptools/wheel toolchain. XTTS synthesis with Transformers 5.10.4 remains unverified because the isolated worktree has no model cache. |
| Original environment package integrity | PASS | `pip check` previously reported no broken requirements |
| Frontend static integrity | PASS | 15 HTML pages, 16 inline scripts; no duplicate IDs, missing static assets or JS syntax errors in the prior scan |
| Git whitespace validation | PASS | `git diff --check` clean after the latest changes |
| Public guest/privacy/liveness routes | PASS (last observed) | Public GETs returned 200 |
| Production admin boundary | PASS (last observed) | Unauthenticated `/app` redirected to `/admin-login`; admin APIs returned 401 |
| Backup integrity | PASS | Development and production ZIP/SQLite integrity checks passed |
| Release scope | PASS | RC branch is based on `main`; no tracked `tyhuri-site/` files |
| Development tunnel boundary | PASS (source/tests) | Development Cloudflare fallback now denies `/app`, `/api/*` and direct static HTML; guest routes remain available |
| Production tunnel compatibility | PASS (source/tests) | Production admin routes still pass to the production authentication middleware |

## Local fixes included in RC

1. **Security response headers:** all early middleware responses now receive the security/cache headers consistently.
2. **Guest error sanitization:** story, speech and guest voice-upload errors use generic guest-facing messages while diagnostics remain server-side.
3. **Recovery diagnostics:** guest-visible recovery messages no longer expose local executable paths or operating-system exception text.
4. **Gemini fallback diagnostics:** fallback reason returned to the guest is generic; API URL/query credentials are neither returned nor printed by this fallback handler.
5. **Development Quick Tunnel exposure:** external development tunnel requests cannot access the admin dashboard, legacy `/api/*` endpoints or direct static HTML pages. Public guest routes remain accessible. Production admin routing continues through the production auth middleware.
6. **Development backup integrity:** backup creation fails closed when required data is missing and verifies SQLite/ZIP integrity.
7. **Dependency remediation:** the RC HEAD pinned FastAPI 0.133.0, Starlette 1.1.0, python-multipart 0.0.27 and Transformers 4.57.1. The isolated candidate pins Starlette 1.3.1, python-multipart 0.0.33, Transformers 5.10.4 and Hugging Face Hub 1.33.0; FastAPI remains 0.133.0. Coqui TTS 0.28.0 release notes support Transformers 5.1+. The complete manifest resolves with the existing CUDA Torch 2.5.1 pair; the setup-script toolchain upgrade, `pip check`, imports, CUDA check, clean local vulnerability scan and all 46 tests pass. XTTS audio acceptance remains open because no model cache exists in the isolated worktree; browser audio acceptance remains open.

Recent local commits:
- `d036a79` — initial STE v1.0 RC1 snapshot
- `0491c82` — sanitize public recovery diagnostics
- `4021b44` — prevent Gemini API diagnostics leaking to guests
- `fb96102` — harden public development tunnel exposure
- `6373424` — add release checklist, refreshed audit status and corrected restore runbook
- `0c630a1` — refresh RC audit report after documentation pass
- `9987fdf` — record isolated restore swap rehearsal

The restore runbook's staging move command is now on its own executable line; the earlier literal `\\n` comment defect is corrected.

## Release blockers / owner validation

### Prepared production change plan (not authorized or executed)

- **Candidate base and exact tree:** RC source commit `9987fdf` (`Record isolated restore swap rehearsal`), with isolated branch `work/ste-v1.0-release-hardening` at `237dd50` (`Remediate Transformers security advisories`). The candidate contains `03e68f1` for multipart/security-header integration coverage and `237dd50` for Transformers/Hub and audit remediation. It is not merged into `release/ste-v1.0-rc1`.
- **Runtime change:** candidate manifest pins FastAPI 0.133.0, Starlette 1.3.1, python-multipart 0.0.33, Coqui TTS 0.28.0, Transformers 5.10.4 and Hugging Face Hub 1.33.0. Install CUDA 12.1 Torch/torchaudio as the existing `setup.ps1` prescribes before installing the manifest; the setup script upgrades pip/setuptools/wheel. The candidate's full manifest resolution, imports and 46 tests pass in an isolated worktree. No database migration or user-data format change is identified. XTTS inference was not tested with Transformers 5.10.4 because that worktree has no model cache.
- **Before rollout:** review and intentionally integrate the isolated worktree diff; record the resulting exact commit; make and verify a fresh production-only backup; confirm an off-site copy or explicitly accept the same-drive limitation; record the current production package freeze and preserve the current code/configuration for rollback.
- **Install and restart:** on the production host, install the reviewed requirements in the production virtual environment and restart only the StoryTellingEngine process serving `127.0.0.1:8788` via the existing `start-prod.ps1` procedure. This will interrupt production during installation/restart; duration is unknown until package resolution and install are rehearsed on the host. Do not restart the Cloudflare tunnel.
- **Smoke and rollback:** verify local `/health`, then public HTTPS `/guest` and `/public-api/health` return 200, unauthenticated `/api/admin/users` returns 401 with all six security/cache headers, and an approved guest story/audio workflow works. If health or essential workflows regress, stop the changed app process, restore the prior code and saved package set, restart via the prior procedure, and recheck health. Keep the data backup and code/package rollback copies until owner acceptance.
- **Authorization boundary:** this is a prepared plan only. Production backup, package installation, process restart and public smoke testing require explicit owner authorization under the current checklist. Manual UAT and final sign-off remain separate owner tasks.

### 1. XTTS audio acceptance is open
The prior audit reported `speech_model_loaded=false` in both instances. Separate local audit evidence documents successful isolated CUDA synthesis, but this continuation did not reproduce it. Because loading is lazy, UAT-033 instructs the operator to attempt synthesis even when the initial health value is false. The authenticated guest UI flow, playback, saved audio and download remain untested.

### Production admin API 401 headers remain an open P1
The public unauthenticated `GET /api/admin/users` returned 401 without `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control` or `Pragma`. The RC source includes the shared response-header fix and the isolated regression passes, but the live response still lacks the headers. A deployment/restart is required to apply the fix; owner authorization is required before that operation.

### 2. Running environments have not received dependency updates
The source checkout's existing virtual environment is confirmed at FastAPI 0.115.12, Starlette 0.46.2 and python-multipart 0.0.20; it does not match the candidate manifest and its multipart parser is behind the patched release. Production's process configuration and deployed code revision could not be independently confirmed. The full candidate stack was installed and tested in a new virtual environment under the separate worktree; the source checkout's environment was only queried and was not modified. No service was restarted. Controlled production installation/restart remains an owner-authorization gate.

### 3. Manual user acceptance remains outstanding
Use `tests/USER_ACCEPTANCE_TESTS_V1.0.md`. The owner is performing these tests. Do not repeat or replace those manual checks with source inspection.

### 4. Off-site disaster recovery remains incomplete
Current development and production archives reside on the same Y: drive as the application. An encrypted offline/off-site copy is still required. In this continuation, a disposable development restore rehearsal with synthetic account/story data passed ZIP/SQLite integrity, staged-content checks, directory swap, rollback preservation, app-module startup against restored data and health-function checks. No production data/service was involved. A real Uvicorn/HTTP smoke was not run because socket operations are blocked in this execution context.

### 5. Scheduled tasks are interactive
The health monitor and backup tasks use interactive logon. Unattended operation while logged off is not guaranteed. Do not change task principals until mapped-drive availability and execution context are deliberately validated.

### 6. Runtime deployment is unverified
No service was restarted and no production configuration was changed. Read-only public probes during this continuation verified `/guest` and `/public-api/health` return 200 and unauthenticated `/api/admin/users` returns 401 without the expected security/cache headers. Those responses do not identify the deployed commit or installed package versions. Production package versions and code state therefore remain unverified.

### 7. Owner sign-off
Manual UAT, real audio playback, controlled dependency installation/restart, an off-site backup, live HTTP restore smoke and final release approval remain outstanding.

## Release recommendation

**NO-GO for v1.0 at this time.** Automated checks are passing, and several confirmed security/reliability defects have been corrected in the RC source. The live environments have not been updated, XTTS audio is not yet verified, manual UAT remains open, and disaster recovery is not fully rehearsed.

## Actions deliberately not taken

- No deployment, service restart, production configuration change or live package installation.
- No account, database or user-content modification.
- No push, merge, tag or release publication.
- No destructive tests against real accounts.
- Unrelated untracked local files and the separate Tyhuri landing-page directory were preserved and excluded from the RC.


## 2026-11-15 continuation — owner decisions and independent verification

- Current isolated candidate branch: `work/ste-v1.0-release-hardening`; HEAD `7db4fc026a9e11591b2d9ff4848c588730b709b2` (`Record release audit verification evidence`). Base remains `9987fdf`. Original checkout was not touched.
- Worktree status at verification: only untracked `.tmp-test-run/` and `release-prompts/`; both preserved. No tracked working-tree modifications. No commit, merge, push, tag, deployment, restart or production configuration/data change was performed.
- Re-ran the full candidate unittest suite on the isolated Python 3.11.9 environment: **46 tests passed**.
- Candidate runtime reported FastAPI 0.133.0, Starlette 1.3.1, python-multipart 0.0.33, Transformers 5.10.4, Hugging Face Hub 1.33.0, Torch 2.5.1+cu121 and CUDA available.
- `pip check`: passed. `pip-audit --local`: no known vulnerabilities; Torch and torchaudio CUDA wheels were not auditable because their `+cu121` builds are not indexed on PyPI. Limited `compileall` over application modules and tests passed. `git diff --check 9987fdf..HEAD` passed.
- Owner decision: encrypted off-site backup is **not required for v1.0**. Accept current same-drive local backups; document that this is not off-site disaster recovery. Defer encrypted off-site replication to a later release.
- Owner decision: existing Interactive-logon backup and health-monitor scheduled tasks are **acceptable for v1.0**. Do not change task principals. Document that these tasks are not guaranteed to run while Windows is logged out.
- Fresh read-only public probe at 2026-11-15 17:47 UTC: `GET https://story.tyhuri.hu/api/admin/users` returned **401 Unauthorized**. Response omitted all six expected security/cache headers: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control`, `Pragma`. Candidate source regression test passes, but the running production process has not loaded the fix. This remains a **P1 production rollout gate**.
- XTTS inference with the candidate Transformers 5.10.4 stack remains unverified in this isolated worktree. Previous CUDA Hungarian synthesis evidence used a different environment; authenticated UI audio workflow still requires owner UAT.
- **Release status remains NO-GO.** Owner UAT, authenticated audio workflow, Reply-To routing, exact production code/package verification and controlled remediation of the live security-header gap remain open. The owner has not authorized deployment, dependency installation, or service restart.


## 2026-11-15 — STE v1.0 production rollout completed

- [x] Owner explicitly approved necessary release deployment/rollout/restarts. No Git push, merge, tag, publication, DNS/tunnel/firewall change or unrelated production change was performed.
- [x] Fresh pre-rollout production backup: `XTTS-Phone-Prototype\backups-prod\storytellingengine-production-20261115-185225-671583.zip`. ZIP integrity and extracted SQLite `PRAGMA integrity_check` both passed. Archive contains `guest_accounts.sqlite3` and `sharing.json`.
- [x] Preserved old production environment as `.venv-pre-v1.0-20261115`. Exact prior package inventory and original `requirements.txt` / `setup.ps1` are saved under `backups-prod\release-pre-v1.0-20261115\`.
- [x] Deployed verified release dependencies into the active `.venv`: FastAPI 0.133.0, Starlette 1.3.1, python-multipart 0.0.33, Transformers 5.10.4, Hugging Face Hub 1.33.0, Torch 2.7.1+cu126 and torchaudio 2.7.1+cu126. Original `requirements.txt` and `setup.ps1` now match the release pins.
- [x] GTX 1070 CUDA detection passed with Torch 2.7.1+cu126. Actual XTTS-v2 Hungarian synthesis passed in the copied release environment: model loaded in 61.1 s; valid mono 24 kHz WAV generated (4.822 s) and temporary output removed. Transformers emitted BOS/EOS token-ID range warnings during load, but inference completed successfully; authenticated UI audio still requires owner UAT.
- [x] Candidate environment: all 46 tests passed after the Torch upgrade; `pip check`, `compileall`, `git diff --check` passed; `pip-audit --local` reported no known vulnerabilities. Torch/torchaudio CUDA wheels are not indexed by PyPI and were skipped by pip-audit.
- [x] Copied active release environment verified: package imports, CUDA and `pip check` passed; all 43 tests in the original checkout passed; copied environment pip-audit reported no known vulnerabilities (same Torch/torchaudio audit limitation).
- [x] Restarted STE development and production. Both local `/health` routes return 200. Production remains loopback-only on `127.0.0.1:8788`; development remains on `0.0.0.0:8787`. The named Cloudflare tunnel task remains Running. Health-monitor task was re-enabled.
- [x] Local production unauthenticated admin API returns 401 with all six required security/cache headers.
- [x] Public smoke: `/` 302; `/guest`, `/privacy`, `/public-api/health` 200; unauthenticated `/api/admin/users` 401 with all six required headers.
- [x] Refreshed `deployment-audit.ps1` run: **0 failures, 0 warnings**.
- [ ] Owner manual UAT remains: guest and account workflows, story save/library, authenticated audio generation/playback/download, character/voice profile management, cross-account isolation, admin workflow, desktop/mobile and Reply-To routing.
- [ ] Final owner v1.0 approval remains outstanding. No Git tag or public release was created.
- Rollback: stop only the STE Uvicorn processes, rename current `.venv` aside, restore `.venv-pre-v1.0-20261115` to `.venv`, restore the saved requirements/setup files and restart using the existing scripts. Keep the production data backup and old environment until owner acceptance.


## 2026-11-15 — Guest UI regression follow-up

Candidate-only changes in `static/guest-app.html` and `static/guest-characters.html` harden the diagnostics/status grid against narrow embedded browser widths (explicit full-width grid, horizontal text flow, 2-column mobile layout and 1-column very narrow layout). Guest page selection now normalizes route aliases and explicitly applies active/inactive visibility plus `aria-hidden`.

Verification completed:
- Candidate unittest suite: **46/46 passed**.
- Static regression assertions for all four guest page keys, responsive breakpoints, horizontal text flow and explicit page visibility: **passed**.
- `git diff --check`: **passed** (only existing line-ending conversion warnings for markdown docs).
- Visual browser verification has **not** been completed. Owner must retest Hangprofilok, Karakterek, Meseírás and Mesekönyvtár at desktop and narrow widths before this is considered resolved.
- No deployment, restart, merge, push or tag performed. Production remains unchanged.


## 2026-11-15 — Guest workspace blank-page regression fixed in candidate

Root cause confirmed in a real browser: the closing `</section>` for `#guestHome` was missing before `#guestVoice`. The browser therefore parsed Hangprofilok, Meseírás and Mesekönyvtár as descendants of the home page. The route selector hid the home page and all three child pages with it, leaving only the status panel visible.

Fixes in candidate:
- Closed the home section before the other workspace pages so `#guestVoice`, `#guestPlanner` and `#stories` are siblings of `#guestHome` under `#workspace`.
- Retained normalized guest route selection and explicit `aria-hidden` state.
- Added responsive diagnostics/status-grid rules to shared guest UI and standalone Karakterek page to prevent vertical character wrapping at narrow widths.
- Added `tests/test_guest_ui_layout.py` to guard the sibling DOM structure and responsive status-grid rules.

Browser verification using headless Edge against isolated candidate preview at `http://127.0.0.1:8789`:
- Authenticated Hangprofilok, Karakterek, Meseírás and Mesekönyvtár rendered their actual content at 1440 px desktop and 390 px mobile.
- At 390 px, all status tiles used horizontal text flow, two columns, and no document horizontal overflow (390 px document width).
- Desktop screenshots confirmed all page content and the 4-column status panel render correctly.
- Browser console contained one 401 and one 404 during the initial automated login/navigation run; these were not persistent page errors, and final route content was present. (The 401 occurred on the separately authenticated characters page during the early navigation timing.)

Automated verification after the HTML structure fix:
- Candidate unittest suite: **52/52 passed**.
- `compileall`: passed.
- `git diff --check`: passed; only existing Markdown line-ending conversion warnings.

The preview uses a separate `.preview-data` directory and port 8789, bound to loopback only. Production/dev ports and the public Cloudflare tunnel were not changed. No production deployment/restart, merge, push or tag was performed. Owner should now retest the four pages in the preview before authorizing a production rollout.

## 2026-11-15 — guest and admin UI UAT fixes (candidate only)

Candidate preview is running at `http://127.0.0.1:8790`, loopback-only, using isolated `.preview-data`. This patch did not change the original checkout, `tyhuri-site/` or any production service.

Browser verification:
- At desktop and 390px phone widths, `/guest/app`, `/guest/voices`, `/guest/characters`, `/guest/story` and `/guest/library` each show the expected page content. Home hides the status panel; the four workflow pages show status and Vissza/Következő buttons. Phone-width status cards use two columns without horizontal page overflow.
- At desktop and phone widths, `/app#page-sharing` and `/app#page-maintenance` keep each checkbox and label in one row; checkbox width is 18px. `/characters` and `/admin/users` show the shared admin navigation and section order.
- The admin voice selector displays both built-in defaults. Regression tests confirm saved custom profiles remain available and built-ins cannot be renamed/deleted. The isolated preview has no owner custom voice sample, so it cannot display that real profile.
- `/characters` stays a dedicated route because `/app` has no embedded `page-characters` view.

Verification results:
- Candidate unittest suite: **61/61 passed**.
- Guest/admin UI tests: **9/9 passed**; responsive guest tests: **3/3 passed**; default admin voice tests: **3/3 passed**.
- Python compilation and `git diff --check`: passed.
- Prior production deployment notes above describe earlier release work. This UI patch has **not** been deployed or restarted in production. Owner UAT remains open.

## 2026-11-15 — guest workflow refinements (candidate only)

- Homepage tiles now follow the workflow order: Hangprofilok, Karakterek, Meseírás, Mesekönyvtár.
- Hangprofilok uses one audio file picker. With a built-in voice selected, an upload creates a custom profile; with a custom profile selected, the same picker replaces its sample after a download-first confirmation. The page recommends one 30–90 second sample using any text, or six separately recorded supplied text sections. The existing server validator still accepts 4–600 seconds; 30–90 seconds is guidance, not a hard limit.
- The Karakterek guide now matches generation behavior. The authenticated guest story route resolves selected character IDs to the user’s own records and passes role, description, personality and appearance into the story prompt. The prompt and language-specific system prompt identify profile details as optional and instruct the model to use only relevant details without forcing every trait. A provider-mocked regression test verifies this.
- “Felolvasás” is now “Felolvasás generálása”. If the current story already has audio, the user must confirm before generating a replacement and is told to download the existing audio first. A saved story is updated in place, including its single attached audio filename, rather than creating a duplicate when the user saves the replacement.
- Generated cache files remain keyed by text and voice; the story/library entry points to one current audio. Candidate tests verify that updating a saved story replaces that reference and cannot update another account’s story.
- Owner retest remains open at the existing isolated preview on `http://127.0.0.1:8790`. No production deploy or restart was performed for this UI update.

Final candidate verification for this batch: **67/67 unittest tests passed**, `compileall` passed, and `git diff --check` passed. Browser verified the homepage order at desktop/390px, one voice file picker and guide, character guidance, and the guest story/library pages at 390px. Production remains unchanged.


## 2026-11-15 — profile guide and automatic story characters (candidate only)

- Wrapped the Hangprofilok explanation in an accessible, initially expanded disclosure. Visitors can collapse the long guidance while keeping the default page clear.
- When no saved characters are selected, the story prompt explicitly asks for 2–4 original characters that suit the theme and target age. The model is told to include them naturally without announcing they were invented. The story page explains this behavior beside the character picker.
- Added provider-mocked coverage for the no-character prompt and UI assertions for the expanded/collapsible profile guide and story-page explanation.
- Candidate-only change. Production was not deployed or restarted.


## 2026-11-15 — character picker and capacity (candidate only)

- Combined the guest Meseírás “Saját karakterek” and “Karakterek ebben a mesében” sections into one pane. It shows selected count out of saved count and lists the selected names.
- Increased guest and admin saved character capacity to 20. Story selection is capped at 8 in both guest/admin UI and server validation.
- When no custom character is selected, story generation asks the model to invent 2–4 original characters matched to the theme and age group; the page explains this.
- Added regression checks for limits, selected character visibility, and prompt behavior. Candidate-only; live service unchanged.


Final verification for the profile, character generation, picker and capacity updates: **72/72 unittest tests passed**; `compileall` passed; `git diff --check` passed. The isolated preview returned HTTP 200 for guest voices, characters, story and public health. Browser inspection confirmed the Hangminta útmutató disclosure starts expanded and the unified story pane shows selected/saved counts and the no-selection guidance. Production remains unchanged.


2026-11-16 narrow-view refinement: the character list and value/motif checklist now each use content-height, scrollable frames capped at 190px desktop and 140px narrow so their boxes do not grow vertically with their contents.


2026-11-16 follow-up: removed the redundant selected-name summary from the guest story character pane; the selected/saved counters and names beside checkboxes remain.


2026-11-16 voice page refinement: visually separated the active profile selector and saved-sample playback from the profile creation/edit controls below. Existing profile selection, playback, download, recording, upload, rename and delete controls remain wired to the same IDs and handlers. Full candidate suite: 72/72 passed; compilation and diff checks passed.
