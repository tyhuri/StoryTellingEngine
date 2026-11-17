# StoryTellingEngine v1.0.0 Pre-release Checklist

> **Current-RC supersession notice (2026-11-17):** This file preserves historical audit and rollout records. It is not the authority for the current release candidate or story-generation implementation. For the current source of truth, use the `cleanup/rc1-structure-and-naming` base plus this release-preparation branch, `app.py:create_story`, the Gemini Flash-Lite default `gemini-3.5-flash-lite`, and `README.md` / `DEPLOYMENT.md`. Do not treat older references to `gemini-3.8-flash`, proofreader/auditor stages, the multi-stage pipeline, candidate deployment, or benchmark success as current behavior. The canonical benchmark is the single-writer implementation under `benchmarks/story_quality/`; it is local/developer tooling and requires explicit authorization for model-backed runs.

**Release scope:** StoryTellingEngine at `story.tyhuri.hu` only. The separate `tyhuri.hu` landing page is out of scope.
**Release branch:** `release/ste-v1.0-rc1`
**Release status:** DEPLOYED TO PRODUCTION — OWNER UAT AND FINAL APPROVAL PENDING; NOT TAGGED OR PUBLISHED.
**Target tag:** `v1.0.0`

## Latest audit evidence — 2026-11-15

- Isolated release worktree: `work/ste-v1.0-release-hardening`, based on RC source `9987fdf`; current working changes are not merged or pushed.
- Fresh isolated checks: 46 unittest tests passed, `pip check` passed, `pip-audit --local` found no known vulnerabilities (Torch and torchaudio skipped by the PyPI audit source), Python compilation passed, and `git diff --check` passed.
- Production rollout completed 2026-11-15. Local development/production health checks and public `/guest`, `/privacy`, `/public-api/health` pass. Public unauthenticated `/api/admin/users` returns 401 with all six required security/cache headers. Refreshed deployment audit: 0 failures, 0 warnings.
- Independent GPT review was performed in the current StoryTellingEngine project conversation on 2026-11-15. It identified the Transformers/PyTorch incompatibility before rollout; the dependency stack was corrected and real XTTS synthesis subsequently passed.
- Owner manual UAT remains outstanding: authenticated audio UI, account isolation, story persistence, admin workflow, desktop/mobile and Reply-To routing. Off-site backup is deferred to v1.1 by owner decision; Interactive-logon tasks are accepted for v1.0 with their logged-out limitation documented. Final owner approval remains **NO-GO** until UAT is completed.

### Guest UI responsive regression — 2026-11-15

- Candidate-only fix: diagnostics/status cards now retain a readable minimum width and wrap status text at word boundaries in the shared guest workspace and standalone Karakterek page.
- Added route/content and CSS regression checks. Full candidate suite: **49/49 passed**; focused responsive checks: **3/3 passed**; `git diff --check` passed.
- Rendered desktop/mobile verification remains an owner UAT item. Production was not changed; no merge, push, tag or publication occurred.

### Adjacent action button dimensions — 2026-11-16

- [x] Added a shared `static/button-groups.css` rule set and linked it from all StoryTellingEngine HTML pages. Adjacent actions in story/audio generation, voice profile management, character management, story library, guest pages and admin pages receive equal flex sizing, centered multiline labels, natural wrapping, a 46px minimum touch target and equal grid row sizing. Existing responsive direction and button states remain controlled by the page styles.
- [x] Added static regression coverage for shared stylesheet inclusion and the sizing/wrapping rules. Focused tests: **2/2 passed**; Python compilation passed.
- [ ] Rendered responsive checks at 320, 360, 390, 430px, tablet and desktop remain outstanding: no browser was available in the current UI session. The project has no frontend build script; the full existing unittest suite did not complete cleanly and reported errors in admin voice and development-backup tests.
- Production was not changed; no merge, push, tag or publication occurred.

Feature freeze applies. Only bug fixes, security fixes, reliability fixes, tests and documentation are in scope. New features belong in `BACKLOG.md`.

## 1. Scope and source control
- [ ] Confirm v1.0 scope and defer unfinished/non-essential features.
- [ ] Confirm the authoritative repository and remote are `tyhuri/StoryTellingEngine`.
- [ ] Review the exact RC commit and all included files.
- [ ] Confirm no secrets, credentials, personal data, databases, logs, generated stories/audio, virtual environments, model weights or temporary artifacts are committed.
- [ ] Confirm unrelated `tyhuri-site/` landing-page files are excluded.
- [ ] Confirm required application source, static assets, tests and documentation are tracked.
- [ ] Confirm the RC is based on `main` and has a clear rollback point.
- [ ] Push only after owner approval; do not tag until the final release gate is satisfied.

## 2. Guest and account workflows
- [ ] Guest landing page and navigation.
- [ ] Registration, login, logout and session persistence.
- [ ] Email addition, verification, resend and password reset.
- [ ] Generic account-recovery responses and rate limits.
- [ ] Character create/edit/select/delete and ownership checks.
- [ ] Voice profile upload/recording, selection, rename, replacement and deletion.
- [ ] Enforce the three-custom-voice limit.
- [ ] Story generation, save, reopen, library and delete.
- [ ] Audio generation, playback, download and story/audio association.
- [ ] Cross-account isolation for stories, characters, voice samples and audio.
- [ ] Account deletion and session revocation using disposable test accounts only.

## 3. Admin and operational controls
- [ ] Admin login/logout and session expiry/revocation.
- [ ] Admin-only user management and account controls.
- [ ] Maintenance-mode enable/disable and guest-facing maintenance page.
- [ ] Tunnel diagnostics and restart control restricted to authenticated admin.
- [ ] Development admin remains LAN-only.
- [ ] Production admin requires its separate authenticated session.
- [ ] Verify no guest route exposes admin data or controls.

## 4. UI, navigation and accessibility
- [ ] Consistent header, navigation, footer and active-page state across all STE pages.
- [ ] Guest, authenticated-user and admin layouts.
- [ ] Desktop, tablet and mobile widths/orientations.
- [ ] Forms, dialogs, dropdowns, buttons, spacing, overflow and touch targets.
- [ ] Hungarian/English language behavior and text overflow.
- [ ] Keyboard navigation, visible focus, labels and basic screen-reader semantics.
- [ ] Loading, empty, success, error, offline and fallback states.
- [ ] No dead links, placeholders, debug UI or accidental development labels.

## 5. AI and audio
- [ ] Primary story provider and local fallback.
- [ ] Provider unavailable, timeout, rate-limit and malformed-response handling.
- [ ] **Mandatory v1.0 Hungarian story-quality gate:** run writer/proofreader/auditor regression benchmarks for configured Gemini and Ollama candidates; inspect live candidate stories for natural Hungarian, age suitability and coherent narrative/spatial/temporal continuity; ensure failed validation returns no unchecked draft. Record provider/model IDs and the exact candidate build tested. Do not release until all are verified.
- [x] Ran `benchmarks/story_quality/run.py` against local development Ollama `qwen3:8b`; current-source evidence and metrics are recorded in the 2026-11-16 benchmark section below. The run is a failure (0/10 final stories), not a quality pass.
- [ ] Run a distinct-model evaluator and calibrate category scores with Hungarian reviewers. Gemini credentials were not configured in the saved run; a separate local Ollama evaluator is now available. Proposed v1.0 target is 70/100 average, subject to calibration; keep zero severe failures, missing stories, bypasses, and truncation as hard gates.
- [ ] Exercise the guest story page in a browser and compare the visible editor content with the backend response; the benchmark checks the exact assignment contract but does not render a browser page.
- [x] XTTS model loads successfully in the intended runtime (Torch 2.7.1+cu126 / Transformers 5.10.4; GTX 1070 CUDA).
- [ ] Real speech synthesis and playback pass on desktop and mobile.
- [ ] Long text, multiple voices, missing voice, timeout and interrupted generation.
- [ ] Generated audio is complete, playable, persisted and account-scoped.
- [ ] Temporary files are cleaned up.
- [ ] Record representative generation latency and resource usage.

## 6. Security and privacy
- [ ] Resolve all critical/high security findings.
- [ ] Authentication, authorization, session, reset and admin boundaries.
- [ ] Input validation, output encoding, upload validation and path handling.
- [ ] CSRF/origin checks, CORS, security headers and rate limits.
- [ ] No secrets in source, browser responses or logs.
- [ ] No cross-account access by guessed IDs or filenames.
- [ ] Error responses do not expose stack traces, filesystem paths, provider diagnostics or credentials.
- [ ] Review dependency vulnerabilities against the actual deployed environment.
- [ ] Review privacy notice, retention/deletion behavior and user-facing disclosures.
- [ ] Obtain any required legal review before public launch.

## 7. Deployment and reliability
- [ ] Verify `story.tyhuri.hu` HTTPS routing to the isolated production instance.
- [ ] Verify production environment variables and secrets independently of development.
- [ ] Verify production database, uploads, audio and generated content use persistent storage.
- [ ] Verify development and production data directories remain separate.
- [ ] Verify process supervision, health checks, logs and restart behavior.
- [ ] Verify public development fallback cannot expose admin UI or legacy admin APIs.
- [ ] Verify maintenance mode and fallback page behavior.
- [ ] Verify transactional email sender identity and delivery.
- [ ] Confirm production does not depend on an interactive terminal or developer-only paths.

## 8. Automated tests and observability
- [x] Install dependencies in a clean isolated environment from the candidate manifest; copied release environment also passed imports and `pip check`.
- [ ] Run unit, integration, syntax, frontend and browser checks.
- [ ] Run critical end-to-end user journeys.
- [ ] Check browser console/network requests.
- [ ] Check backend logs for unhandled exceptions and recurring warnings.
- [ ] Verify monitoring and alert delivery.
- [ ] Record commands, results, environment and limitations.

## 9. Backup and rollback
- [x] Create verified production backup before release: `storytellingengine-production-20261115-185225-671583.zip`.
- [-] Encrypted off-site backup deferred to v1.1 by owner; same-drive backup limitation is explicitly accepted for the free v1.0 release.
- [x] Verify ZIP and SQLite integrity (both passed on the pre-rollout archive).
- [x] Rehearse restore against a disposable isolated application instance (ZIP/SQLite and directory-swap rehearsal passed; no full HTTP restore rehearsal).
- [x] Verify rollback does not overwrite newer user data (disposable directory-swap rehearsal preserved the prior target).
- [ ] Confirm a named operator can execute recovery.

## 10. Documentation and release metadata
- [ ] README installation/configuration/deployment instructions are accurate.
- [ ] Environment-variable examples contain safe placeholders only.
- [ ] Backup, restore, monitoring and rollback procedures are documented.
- [ ] Known limitations and supported browsers/devices are documented.
- [ ] Prepare release notes from the actual shipped changes.
- [ ] Confirm third-party licenses and notices.

## 11. Final release gate
- [ ] No unresolved critical/high security findings.
- [ ] Core story, audio, account, library and admin workflows pass.
- [ ] All required automated tests pass.
- [ ] Owner manual UAT is signed off.
- [ ] Production smoke test passes.
- [ ] Backup restoration and rollback are verified.
- [ ] Release owner explicitly approves the candidate.
- [ ] Create annotated tag `v1.0.0` on the approved commit.
- [ ] Push tag and publish release notes only after approval.
- [ ] Monitor production after release and retain rollback readiness.

## Release decision

- [ ] **GO** — every mandatory gate is satisfied.
- [ ] **NO-GO** — any mandatory gate is incomplete or failed.

Do not mark a checkbox complete based on assumption. Record evidence for security, deployment, backup and release-gate items.


## 2026-11-15 — deployment verification update

**Current state:** deployed to the production service, but not tagged or published as v1.0.0. Owner UAT and final approval remain mandatory.

- [x] Release dependency stack installed and verified: FastAPI 0.133.0, Starlette 1.3.1, python-multipart 0.0.33, Transformers 5.10.4, Hugging Face Hub 1.33.0, Torch/torchaudio 2.7.1+cu126.
- [x] Candidate automated suite: 46/46 passed after final Torch update. Candidate `pip check`, compile and diff checks passed; pip-audit reports no known vulnerabilities, with CUDA Torch/torchaudio skipped by PyPI indexing.
- [x] XTTS-v2 loaded and produced a valid Hungarian 24 kHz mono WAV using the release dependency stack and GTX 1070. Transformers emitted BOS/EOS token-ID range warnings; synthesis nevertheless completed. Authenticated UI audio remains for owner UAT.
- [x] Fresh production backup created and ZIP/SQLite integrity verified. Previous production venv and package inventory retained for rollback.
- [x] Production and development restarted with the new environment. Production is loopback-only; development remains LAN-bound. Named Cloudflare tunnel unchanged and running.
- [x] Public guest, privacy and health routes passed. Public unauthenticated admin API returned 401 with all six required security/cache headers.
- [x] Refreshed deployment audit: 0 failures, 0 warnings.
- [ ] Owner UAT, Reply-To verification and final approval remain open. No Git merge, push, tag or publication was performed.

## 2026-11-15 — candidate UI verification

- [x] Guest and admin UI regression fixes applied in the isolated candidate.
- [x] Candidate browser checked at desktop and 390px phone widths; 61/61 automated tests passed.
- [ ] Owner tests the candidate at `http://127.0.0.1:8790` and reports any remaining issues.
- [ ] Do not roll out this patch until owner UAT and a separate rollout decision.

## 2026-11-15 — workflow copy and audio update checks

- [x] Homepage tiles follow the guest workflow order.
- [x] Guest voice sample creation/replacement shares one file picker and explains both sample methods.
- [x] Character guide and generator instructions agree that all filled profile fields are optional references.
- [x] Audio regeneration confirmation and in-place saved-story update are covered by regression tests.
- [ ] Owner tests these changes in the isolated candidate before any rollout.
- Final regression run for this UI batch: **67/67 passed**; compile and diff checks passed.

## 2026-11-16 — mandatory Gemini story-quality upgrade

- [x] Candidate now defaults to stable `gemini-3.8-flash`; `.env.example` and README updated with model, timeout, retry, fallback and free-tier behavior.
- [x] Hungarian generation uses a separate writer prompt and second Gemini proofreading request. Proofreading failure or a rewrite outside the length guard keeps the complete writer draft.
- [x] Regression tests for “Kis Kati és az erdei kaland” cover the independent second call, preservation of story elements, timeout retry bounds and safe draft retention.
- [x] Focused verification: **10 tests passed** across story proofreading, character guidance and public error sanitization; Python compilation and `git diff --check` passed.
- [x] Official Google documentation checked 2026-11-16: `gemini-3.8-flash` is listed as stable and standard text input/output are Free Tier priced at no charge. Exact project RPM/TPM/RPD limits are project-specific and must be verified in AI Studio.
- [ ] Full candidate suite not yet verified: `unittest discover` stalls during `test_guest_voice_profiles.test_upload_rejects_a_fourth_profile` in this environment. Investigate or obtain a complete passing suite before release.
- [ ] Owner verifies actual AI Studio project free-tier access and active quotas; no candidate `.env` or process API key was available for an account-level check.
- [ ] Do not deploy this upgrade until full tests pass and project configuration/quota verification is recorded. No deployment was performed for this change.
- Regression fixture contains a focused story under the requested title because the repository and task context supplied the title but no source story text. Replace/extend it with the canonical supplied text if a particular full story was intended.

## 2026-11-16 — mandatory Hungarian idiom and narrative coherence gate

- [x] Writer prompt requires an understandable setup, motivated adventure, connected events, meaningful character roles and a resolution.
- [x] Gemini and Ollama proofreaders receive the complete story, intended age and character registry; instructions cover idiomatic word choice/order, incomplete or ambiguous sentences, causality, locations, transitions, dialogue, ending logic and age-appropriate simplicity.
- [x] Ollama fallback stories now receive independent proofreading. Incomplete or invalid proofreads get one bounded correction attempt; unchecked Hungarian drafts are not returned.
- [x] A separate quality audit must return an accepted `PASS` response (optionally followed by punctuation/rationale) for idiom, narrative logic, continuity, age fit and resolution. `REVISE` feedback triggers one bounded rewrite; incomplete or contaminated results cannot be returned.
- [x] Local output token budgets and strict completion checks prevent truncated Ollama drafts from passing.
- [x] Focused story and character tests: **13/13 passed**, plus compilation and diff checks.
- [ ] Historical single-model runs of qwen3:8b and qwen3.5:9b each returned 0/10 final stories. The later mixed-model local run is documented below and returned 10/10; language acceptance, requested-length compliance, human calibration, and verification of the actual configured Gemini/release path remain open before release.

## 2026-11-16 — story quality benchmark

- [x] Added a sequential benchmark runner around the production `app.create_story()` path, stage-level response capture, prompt fingerprints, timing/token/retry/fallback diagnostics, local JSON/Markdown reports, deterministic checks and optional independent-model linguistic evaluation.
- [x] Added a separate loopback-only benchmark dashboard at `http://127.0.0.1:8791` for launching selected/all scenarios, choosing repeat counts, monitoring scenario/stage progress, canceling a run, and browsing stage outputs, findings and usage metrics; it is not part of the guest UI. Score fields remain unscored without independent evaluator data.
- [x] Added five local regression scenarios reconstructed from failure examples in the available workspace plus five varied scenarios, and a JSON run comparator. No distinct bundle of five previously supplied full story texts was present in this workspace.
- [x] Initial sandbox attempt `20261116T014644Z-91c875` could not reach Ollama; a separately approved local-development run was subsequently completed.
- [x] Earlier candidate report `20261116T031000Z-current-pipeline-10case` is superseded; its Markdown-guard diagnosis described an older app snapshot and is not the current root cause.
- [x] Current-source run `20261116T032154Z-0a3c2b`: Ollama `qwen3:8b`; 10 scenarios (8 short, 1 medium, 1 long); 10 writer, 20 proofreader and 18 same-model auditor calls; 19 retries; 106,952 prompt and 25,059 completion tokens; 1,131.4 seconds. Credentials were not stored. Report: `benchmarks/story_quality/results/20261116T032154Z-0a3c2b.md` with local JSON sidecar.
- [ ] **Release blocker in saved qwen3:8b run:** 0/10 backend final stories returned. `regression-kati-forest` omitted selected characters “Kis Kati” and “Süni”; retain the required-name guard and improve exact-name prompting. The other nine passed proofreader structure checks but exhausted two audit rounds without exact `PASS`; all 18 audit responses returned REVISE, including one truncated auditor response. The auditor shared the writer/proofreader model. No final story existed for frontend comparison.
- [x] **Qwen3.5:9b model-only comparison:** 0/10 backend final stories returned; ten severe missing-final findings, 1,231 seconds total (123 seconds/scenario average). Writer, proofreader and auditor all used qwen3.5:9b. Audit feedback still found substantial Hungarian, logic and age-suitability defects. This does not support switching models alone. Report: `benchmarks/story_quality/results/20261116T114012Z-16b9dd.md` and JSON sidecar.
- [ ] Scores remain **unscored**: independent Gemini evaluation and Hungarian human calibration did not run. The 30 exact manual spot findings are qualitative diagnostics, not calibrated scores. Frontend/backend comparison and the five original full regression texts remain outstanding.
- [x] Regression tests cover the Bence story title, previously reported chicken/Kati story fixtures and the supplied malformed-language examples using general output properties rather than fixed target sentences.
- [ ] Owner checks generated outputs on the isolated candidate site and records accept/reject results for idiom, narrative logic, age fit and ending quality. **Release blocker remains open until this check passes.**
- [ ] Confirm the live candidate's configured model IDs and provider credentials. Source defaults are Gemini `gemini-3.8-flash` and Ollama `qwen3:8b`; runtime configuration must be recorded from the test instance.
- [ ] No deployment until the live candidate acceptance check and full required suite pass.

## 2026-11-16 — saved character card wrapping fix

- [x] Admin and guest saved character cards now place names on a dedicated full-width row; role and guest "Mesébe" selection share a secondary row. Descriptions remain separate, and Edit/Delete stay together at the card bottom.
- [x] Long names use min-width constraints and `overflow-wrap:anywhere` with normal word breaking; no truncation or horizontal expansion is introduced. Guest card action buttons retain a side-by-side layout with flexible widths.
- [x] Focused existing verification: **19/19 passed** (`test_guest_responsive_layout`, `test_guest_ui_layout`, `test_guest_character_limits`); Python compilation and `git diff --check` passed.
- [ ] Full `unittest discover -s tests` did not complete: output showed errors and stalled with no further progress; interrupted after waiting. Investigate separately before release.
- [ ] Rendered visual checks at 320, 360, 390, 430 px and desktop remain unverified in this environment (no browser surface or Playwright/Selenium installation). Complete browser/manual UAT, including short, spaced-long, uninterrupted-long names and missing role/description, before release sign-off.

## 2026-11-16 — guest story picker content height

- [x] Removed fixed maximum heights and inner scrolling from the saved-character and values/motifs selection boxes. Their option rows now size to their text content; the full values list is visible without a nested scroll area.
- [x] Focused story-character layout regression test passed.
- [ ] Rendered phone-width visual check remains part of owner UAT; no browser surface was available in this session.

- [ ] Character planning and shared-registry acceptance: verify saved and model-invented characters are introduced before acting/speaking, each has a meaningful role, and identity, relationships, attributes, and locations remain continuous. Confirm the benchmark records character_introduction and narrative_continuity evaluation dimensions.

## 2026-11-16 — character introduction and narrative continuity

- [x] Integrated an explicit character-planning/registry contract into the existing writer, proofreader and auditor path; saved character registry entries include canonical identity, optional nickname, type, attributes, relationship, starting location and story role.
- [x] Writer and proofreader prompts require characters to be introduced before acting/speaking, retain identity and relationships, establish locations, avoid arbitrary supporting characters, and maintain meaningful roles.
- [x] Independent audit checks introduction and identity/relationship/location continuity. Benchmark evaluator adds separate `character_introduction` and `narrative_continuity` scores.
- [x] Focused story, character and benchmark tests: 15/15 passed; Python compilation and `git diff --check` passed.
- [ ] Model-invented character planning and final Hungarian linguistic quality remain subject to live candidate review; no production deployment is part of this change.

## 2026-11-16 — mixed-model local benchmark follow-up

- [x] Candidate pipeline run `20261116T124416Z-f355b9` completed all 10 scenarios in 1,157.0 seconds (8 short, 1 medium, 1 long), one sample each. Report and raw JSON are preserved at `benchmarks/story_quality/results/20261116T124416Z-f355b9.md` and `.json`.
- [x] Tested roles: writer `ollama/qwen3.5:9b` (prompt `d455b38c6406fc5f`), proofreader `ollama/racka-4b:latest` (scenario-specific hashes recorded in the report), auditor `ollama/qwen3:8b` (prompt `bba75d95301795c7`), independent evaluator `ollama/gemma3:4b-it-qat` (prompt `923e0f6b97dc6423`). These are local Ollama results, not a verification of the Gemini production path or its configured runtime credentials.
- [x] Pipeline reliability improved versus the earlier 0/10 qwen3:8b and 0/10 qwen3.5:9b runs: 10/10 backend stories were returned; all 10 backend finals matched frontend-assigned text; no missing canonical names, deterministic truncation findings, or deterministic severe findings. The 10 final word counts and all writer/proofreader/auditor calls are in the preserved report.
- [x] Proofreading changed 9/10 stories; the longer Bence case had a rejected out-of-bounds rewrite attempt recorded, then the pipeline returned the checked original draft. No final-stage truncation was recorded. Aggregate input/output tokens: 60,621 / 16,198.
- [ ] **Quality remains a release blocker.** Five of ten outputs were below their requested length band: Kati characters 209 (short), toddler bedtime 183 (short), dialogue invention 226 (short), older mystery 420 (medium), and longer plot 593 (long). The independent evaluator also reported multiple major Hungarian wording/grammar findings on several stories. Evaluator scores are uncalibrated and internally inconsistent (some stories receive 100s while others have very low idiom ratings); do not use the apparent overall average as a v1.0 pass or accept the proposed 70-point floor without human calibration.
- [ ] Category means (writer → proofreader/final as reported): age suitability 98.8 → 98.0; character consistency 97.7 → 96.4; character introduction 94.6 → 92.6; grammar/spelling 96.9 → 97.7; idiom 55.5 → 66.4; narrative coherence 98.2 → 97.0; continuity 98.5 → 96.7; semantic coherence 97.3 → 95.9. These are model-assisted diagnostics only, not validated quality measurements.
- [x] Corrected the benchmark report logic to use the same PASS parser as the application. The saved run report remains untouched and contains false “exact PASS/final withheld” messages; its table and raw artifacts show accepted audits, backend finals, and frontend matches. Regenerate a report only from a future run if a refreshed artifact is needed.
- [ ] Next release action: review representative final stories with Hungarian readers, confirm the actual release configuration and Gemini path, and fix the repeated length/naturalness defects before deciding whether a lower numeric score is acceptable. Hard gates for missing outputs, severe comprehension/safety failures, bypass, and truncation remain zero-tolerance.

