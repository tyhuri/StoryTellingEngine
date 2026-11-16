# StoryTellingEngine v1.0.0 Pre-release Checklist

**Release scope:** StoryTellingEngine at `story.tyhuri.hu` only. The separate `tyhuri.hu` landing page is out of scope.
**Release branch:** `release/ste-v1.0-rc1`
**Release status:** NOT RELEASED — NO-GO until mandatory gates pass.
**Target tag:** `v1.0.0`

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
- [ ] XTTS model loads successfully in the intended runtime.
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
- [ ] Install dependencies in a clean environment from the committed manifest.
- [ ] Run unit, integration, syntax, frontend and browser checks.
- [ ] Run critical end-to-end user journeys.
- [ ] Check browser console/network requests.
- [ ] Check backend logs for unhandled exceptions and recurring warnings.
- [ ] Verify monitoring and alert delivery.
- [ ] Record commands, results, environment and limitations.

## 9. Backup and rollback
- [ ] Create verified production backup before release.
- [ ] Keep an encrypted offline or trusted off-site backup copy.
- [ ] Verify ZIP and SQLite integrity.
- [ ] Rehearse restore against a disposable isolated application instance.
- [ ] Verify rollback does not overwrite newer user data.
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
