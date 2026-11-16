# StoryTellingEngine v1.0 — Pre-release Audit Status

**Audit date:** 2026-11-15  
**Release branch:** `release/ste-v1.0-rc1`  
**Latest RC commit:** see `git log -1` on the release branch
**Status:** **NOT RELEASE-READY — NO-GO**  
**Scope:** StoryTellingEngine at `story.tyhuri.hu`. The separate `tyhuri.hu` landing page is excluded.

## Verified results

| Area | Result | Evidence |
|---|---|---|
| Automated Python tests | PASS | 43 tests passed, 0 failures/errors |
| Python syntax | PASS | `py_compile` passed for changed application/security/test modules |
| Dependency resolution | PASS (isolated) | Dry-run requirements resolution completed without conflicts |
| Upgraded dependency compatibility | PASS (isolated) | FastAPI 0.133.0, Starlette 1.1.0, python-multipart 0.0.27 smoke tests and full suite passed |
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
7. **Dependency pins:** `requirements.txt` now specifies FastAPI 0.133.0, Starlette 1.1.0 and python-multipart 0.0.27.

Recent local commits:
- `d036a79` — initial STE v1.0 RC1 snapshot
- `0491c82` — sanitize public recovery diagnostics
- `4021b44` — prevent Gemini API diagnostics leaking to guests
- `fb96102` — harden public development tunnel exposure
- `6373424` — add release checklist, refreshed audit status and corrected restore runbook

The restore runbook's staging move command is now on its own executable line; the earlier literal `\\n` comment defect is corrected.

## Release blockers / owner validation

### 1. XTTS audio acceptance is blocked
Both running local instances previously reported `speech_model_loaded=false`. The dependency compatibility experiment did not load XTTS or perform real synthesis. Audio UAT remains blocked until the model loads and real desktop/mobile playback succeeds.

### 2. Running environments have not received dependency updates
The dependency pins are committed in source and passed isolated compatibility testing. The existing project virtual environment and running development/production processes were not upgraded or restarted. The known vulnerable installed versions therefore remain in the live environments until a controlled dependency installation and restart are approved and completed.

### 3. Manual user acceptance remains outstanding
Use `tests/USER_ACCEPTANCE_TESTS_V1.0.md`. The owner is performing these tests. Do not repeat or replace those manual checks with source inspection.

### 4. Backup disaster recovery is incomplete
Current development and production archives reside on the same Y: drive as the application. An encrypted offline/off-site copy is still required. ZIP/SQLite checks passed. A disposable PowerShell directory-swap rehearsal verified that the staged directory becomes the target and the previous target is preserved as rollback; a full restore rehearsal against a disposable isolated application instance has not been performed.

### 5. Scheduled tasks are interactive
The health monitor and backup tasks use interactive logon. Unattended operation while logged off is not guaranteed. Do not change task principals until mapped-drive availability and execution context are deliberately validated.

### 6. Runtime deployment is unchanged
The code fixes and dependency changes are local to this RC branch. No service was restarted and no production configuration was changed. Production continues to run its previously installed packages and application code.

### 7. Owner sign-off
Manual UAT, real audio playback, controlled dependency installation/restart, full restore rehearsal and final release approval remain outstanding.

## Release recommendation

**NO-GO for v1.0 at this time.** Automated checks are passing, and several confirmed security/reliability defects have been corrected in the RC source. The live environments have not been updated, XTTS audio is not yet verified, manual UAT remains open, and disaster recovery is not fully rehearsed.

## Actions deliberately not taken

- No deployment, service restart, production configuration change or live package installation.
- No account, database or user-content modification.
- No push, merge, tag or release publication.
- No destructive tests against real accounts.
- Unrelated untracked local files and the separate Tyhuri landing-page directory were preserved and excluded from the RC.
