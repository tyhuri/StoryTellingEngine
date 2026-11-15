# StoryTellingEngine v1.0.0 Pre-release Checklist

**Release policy:** Feature freeze. Only bug fixes, security fixes, reliability fixes, tests, and documentation are in scope. New functionality belongs in the post-v1.0 backlog.

**Release status:** NOT RELEASED  
**Target tag:** `v1.0.0`  
**Release branch:** `release/prep-v1.0`

## 1. Release scope and freeze
- [ ] Confirm the v1.0 feature set and explicitly defer unfinished/non-essential features.
- [ ] Record all new feature requests in `BACKLOG.md`; do not implement them in the release branch.
- [ ] Confirm no unrelated experiments, prototypes, or temporary code are included.
- [ ] Identify the exact production commit currently deployed.

## 2. Source control and repository integrity
- [ ] Locate and verify the authoritative local web-app checkout.
- [ ] Verify its Git remote is `tyhuri/StoryTellingEngine`.
- [ ] Verify branch, upstream tracking, and local/remote divergence.
- [ ] Review all modified, untracked, ignored, and staged files before committing.
- [ ] Ensure no secrets, tokens, private keys, personal data, generated stories/audio, databases, logs, virtual environments, model weights, or build artifacts are committed.
- [ ] Review `.gitignore` and confirm required source/configuration files are tracked.
- [ ] Confirm lockfiles and dependency manifests are committed.
- [ ] Review recent commits and ensure the release history is understandable.
- [ ] Merge only reviewed changes into the release branch; preserve a clean rollback point.
- [ ] Confirm GitHub contains the final release commit and tag only after acceptance.

## 3. Functional regression — guest, user, admin
- [ ] Guest: landing page, navigation, story creation, generation, playback, saving, and library access.
- [ ] Registered user: registration/login/logout, session persistence, account settings, and email-related flows.
- [ ] Admin: admin login, permissions, admin pages, maintenance mode, and operational controls.
- [ ] Verify users cannot access another user's private stories, audio, characters, or voice profiles.
- [ ] Verify guest, user, and admin routes enforce authorization on the server, not only in the UI.
- [ ] Characters: create, edit, rename, select, delete, and enforce configured limits.
- [ ] Voice profiles: create/import, select, rename, delete, enforce limits, and handle invalid/unavailable samples.
- [ ] Stories: generate, save, reopen, rename, delete, export/download, and preserve associated audio.
- [ ] Verify empty states, validation, duplicate submissions, interrupted requests, and retry behavior.
- [ ] Verify generation and audio playback remain separate and behave as designed.

## 4. UI, navigation, accessibility, responsive behavior
- [ ] Verify consistent shared layout, header, navigation, footer, and active-page state across every page.
- [ ] Check guest, authenticated-user, and admin layouts separately.
- [ ] Check desktop, tablet, and mobile widths/orientations.
- [ ] Check buttons, forms, dialogs, dropdowns, spacing, overflow, and touch targets.
- [ ] Check Hungarian and English text, language switching, missing translations, and text overflow.
- [ ] Check keyboard navigation, visible focus, labels, and basic screen-reader semantics.
- [ ] Verify loading, empty, success, error, offline, and fallback states.
- [ ] Confirm no dead links, placeholder text, debug UI, or accidental development labels remain.

## 5. AI, audio, and service reliability
- [ ] Test the primary story-generation provider and configured fallback behavior.
- [ ] Test provider unavailable, timeout, rate limit, malformed response, and retry scenarios.
- [ ] Test TTS success, long text, multiple voices, missing voice, timeout, and interrupted generation.
- [ ] Verify generated audio is complete, playable, correctly associated with the story, and persisted.
- [ ] Verify temporary files are cleaned up and user files are not exposed publicly.
- [ ] Verify service status/diagnostics report actual state and do not expose secrets.
- [ ] Record representative generation latency and resource usage.

## 6. Security and privacy
- [ ] Complete the in-progress security audit and resolve all critical/high findings.
- [ ] Review authentication, authorization, session handling, password/reset flows, and admin protection.
- [ ] Review input validation, output encoding, file uploads, path handling, and injection risks.
- [ ] Verify CSRF/CORS/security headers and rate limits where applicable.
- [ ] Confirm secrets are supplied through environment/configuration, never source code.
- [ ] Confirm logs do not contain passwords, tokens, private story text, or unnecessary personal data.
- [ ] Verify private content and generated audio cannot be fetched by guessing URLs/IDs.
- [ ] Review dependency vulnerabilities and remove unused/risky dependencies where feasible.
- [ ] Verify error responses do not expose stack traces, filesystem paths, or internal configuration.
- [ ] Review privacy policy, data retention/deletion behavior, and user-facing disclosures.

## 7. Production and deployment
- [ ] Verify production uses the intended domain, HTTPS, and Cloudflare/Tunnel routing.
- [ ] Verify production environment variables and secrets independently of development.
- [ ] Verify production database, uploads, audio, and generated content use persistent storage.
- [ ] Verify migrations are repeatable/safe and a backup exists before schema changes.
- [ ] Verify process supervision, restart behavior, health checks, and logs.
- [ ] Verify production does not depend on developer-only paths, local-only services, or an interactive terminal.
- [ ] Verify maintenance mode and fallback page behavior.
- [ ] Verify mail sending, sender identity, forwarding, and account-related email flows.
- [ ] Confirm production and development are clearly separated.

## 8. Automated tests, build, and observability
- [ ] Install dependencies from the committed lockfiles in a clean environment.
- [ ] Run linting, type checks, unit tests, integration tests, and production build.
- [ ] Run end-to-end smoke tests for critical user journeys.
- [ ] Check browser console and network requests for errors.
- [ ] Check backend logs for unhandled exceptions and recurring warnings.
- [ ] Verify error reporting/monitoring and alert paths.
- [ ] Record test commands, results, environment, and known limitations.

## 9. Backup and rollback
- [ ] Back up production database and user-generated files.
- [ ] Verify backup integrity and perform a restoration test in a safe environment.
- [ ] Preserve the currently deployed application version and configuration needed to roll back.
- [ ] Document rollback steps and verify they do not overwrite newer user data.
- [ ] Confirm a named person can execute the rollback.

## 10. Documentation and release metadata
- [ ] Update README with accurate v1.0 capabilities and project status.
- [ ] Add verified installation, configuration, migration, run, and deployment instructions.
- [ ] Document required environment variables using safe example values only.
- [ ] Document backup, restore, monitoring, and rollback procedures.
- [ ] Document known limitations and supported browsers/devices.
- [ ] Prepare release notes and changelog from the actual shipped changes.
- [ ] Confirm license and third-party notices are accurate.

## 11. Final release gate
- [ ] No unresolved critical/high security findings.
- [ ] No known blocker in core story, audio, account, library, or admin workflows.
- [ ] All required regression tests pass.
- [ ] Production smoke test passes.
- [ ] Backup restoration and rollback are verified.
- [ ] Release owner explicitly approves the candidate.
- [ ] Create annotated Git tag `v1.0.0` on the approved commit.
- [ ] Push the tag and publish release notes.
- [ ] Monitor production after deployment and retain rollback readiness.

## Release decision
- [ ] **GO** — every mandatory gate above is satisfied.
- [ ] **NO-GO** — any mandatory gate is incomplete or failed.

Do not mark a checkbox complete based on assumption. Record evidence or a test result for security, deployment, backup, and release-gate items.
