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
