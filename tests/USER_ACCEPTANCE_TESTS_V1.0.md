# StoryTellingEngine v1.0 — User Acceptance Test Plan

**Purpose:** manual end-to-end acceptance testing before v1.0 release. Automated tests and HTTP smoke checks do not replace these tests.

**Target:** production site, `https://story.tyhuri.hu`. Use disposable test accounts and synthetic content only. Do not use personal stories, real voice recordings, or another user's data.

## Test rules

- Run the tests on desktop (current supported browser) and Android/mobile where indicated.
- Record date, browser/device, environment, test ID, result (`pass` / `fail` / `blocked`), and concise evidence.
- Never paste passwords, reset links, session cookies, API keys, or private account data into the report.
- Do not test destructive actions against the real owner/admin account.
- For isolation tests, create two disposable accounts (A and B) with distinct synthetic records.
- A failure is a release blocker until fixed or explicitly accepted by the owner.
- Audio tests are currently **blocked** until the XTTS speech model reports loaded.

## Results log

| Test ID | Date | Device/browser | Result | Notes / evidence |
|---|---|---|---|---|
| — | | | | |

## A. Public landing and navigation

### UAT-001 — Public landing, fresh browser
- [ ] Open `https://story.tyhuri.hu` in a fresh/private browser session.
- [ ] Confirm it redirects to or displays the public guest landing page.
- [ ] Confirm Hungarian is the default language in a fresh browser.
- [ ] Switch to English; verify all landing-page copy and controls switch consistently.
- [ ] Reload; verify the selected language persists.
- [ ] Confirm the English disclaimer accurately says the generator is primarily designed for Hungarian and other application pages are Hungarian-only.
- **Expected:** no broken assets, mixed-language fragments, dead buttons, console errors that break functionality, or layout overflow.

### UAT-002 — Public navigation and links
- [ ] Follow every public navigation link, CTA, privacy link and footer link.
- [ ] Use browser Back and Forward.
- [ ] Open the public root and `/guest` directly.
- **Expected:** each link reaches the correct page; no redirect loops; public navigation never exposes admin functionality.

### UAT-003 — Responsive layout
- [ ] Inspect landing page at desktop width, tablet width and narrow mobile width (approximately 320–390 CSS px).
- [ ] Check header, language switch, CTA, cards, footer and privacy link.
- [ ] Rotate the phone if available.
- **Expected:** no clipped text, overlapping controls, inaccessible horizontal overflow or controls too small to tap.

## B. Guest account lifecycle and email

### UAT-010 — Registration validation
- [ ] Register disposable account A with a valid username, strong password and recovery email.
- [ ] Try empty fields, malformed email, duplicate username/email and boundary-length values using disposable data.
- **Expected:** valid registration succeeds; invalid or duplicate values are rejected with clear Hungarian feedback; no duplicate account is created.

### UAT-011 — Registration and email verification
- [ ] Complete registration for account A.
- [ ] Open the verification email and follow its link.
- [ ] Try the same verification link a second time.
- [ ] Try an expired/invalid link only if one can be generated safely.
- **Expected:** email is sent to the supplied address; correct link verifies the address; link is single-use/expiry-limited; status is reflected in the account UI.

### UAT-012 — Login, session persistence and logout
- [ ] Log in with account A.
- [ ] Reload and navigate between workspace pages.
- [ ] Close and reopen the browser within the session lifetime.
- [ ] Log out, then revisit a protected guest route and try a protected API action.
- **Expected:** session persists as designed; logout invalidates it; protected data/actions are unavailable after logout.

### UAT-013 — Failed login and account feedback
- [ ] Try an incorrect password.
- [ ] Try a nonexistent username.
- [ ] Repeat failed attempts only enough to confirm rate limiting/feedback without deliberately locking out a real account.
- **Expected:** no account enumeration through materially different responses; no login; useful error feedback; rate limiting behaves safely.

### UAT-014 — Password reset
- [ ] Request password reset for account A's verified email.
- [ ] Open the reset email and use the link to set a new password.
- [ ] Attempt to reuse the same link.
- [ ] Confirm old password fails and new password succeeds.
- [ ] If practical, verify another active session is revoked after reset.
- **Expected:** reset link is single-use and expires after the documented 30-minute window; old password no longer works; active sessions are revoked.

### UAT-015 — Unverified email recovery restriction
- [ ] Use a disposable account with an unverified recovery email.
- [ ] Request password recovery.
- **Expected:** recovery cannot proceed using an unverified address; response does not reveal sensitive account details.

## C. Guest workspace and content

### UAT-020 — Guest home and account settings
- [ ] Open the logged-in guest home page.
- [ ] Expand/collapse account and email settings.
- [ ] Compare the account-settings section with the short how-to section.
- [ ] Save a valid email change if supported and inspect feedback.
- **Expected:** account settings remain in their separate visual section with divider; how-to content remains grouped; controls work and remain readable on mobile.

### UAT-021 — Character CRUD
- [ ] Create a character with a name and several optional details.
- [ ] Edit it; reload the page; verify changes persist.
- [ ] Create a second character; verify selection in story creation.
- [ ] Delete the disposable character.
- [ ] Try the configured character limit and invalid/overlong values.
- **Expected:** create/read/update/delete work; limits and validation are enforced; selected character data is available to generation; no unrelated record changes.

### UAT-022 — Story generation
- [ ] Generate a short story with no selected character.
- [ ] Generate another with one selected character and a different theme/age option.
- [ ] Check generated text for language, coherence, length and selected-character consistency.
- [ ] Attempt a longer story.
- **Expected:** progress and errors are visible; generation uses selected options; content is saved only when explicitly requested; the page remains responsive. Record provider/model shown by the UI.

### UAT-023 — Save, library and delete
- [ ] Save a generated story.
- [ ] Navigate away and return to the story library.
- [ ] Open the saved story and verify title/text.
- [ ] Delete the disposable saved story.
- **Expected:** saved content persists for the account; delete affects only the selected record; library remains usable after reload.

## D. Voice profiles and audio

### UAT-030 — Built-in voice profiles
- [ ] Open voice-profile management.
- [ ] Confirm built-in male/female references are listed or selectable as designed.
- [ ] Select each available built-in profile and verify active-selection feedback.
- **Expected:** built-in references load and selection state is clear; they are not mistaken for user-uploaded private samples.

### UAT-031 — Upload, rename, select and delete voice profile
- [ ] Upload a short synthetic/test voice sample to account A.
- [ ] Confirm it appears in the profile list.
- [ ] Rename it and reload.
- [ ] Select it and confirm active state.
- [ ] Upload until the documented maximum of three profiles is reached; attempt a fourth.
- [ ] Delete the disposable uploaded profile.
- **Expected:** operations persist; fourth profile is rejected cleanly; deletion removes only the selected profile and its private sample.

### UAT-032 — Voice sample preview/download
- [ ] Preview the uploaded sample.
- [ ] Download the sample and confirm the file opens.
- [ ] Log out and try to access the sample URL directly.
- **Expected:** authorized owner can preview/download; unauthenticated access is denied; no other account can retrieve it.

### UAT-033 — Speech synthesis and playback
- [ ] Check health/status for `speech_model_loaded`.
- [ ] Attempt audio generation from a short story and a longer story even if the initial status is false; XTTS loads lazily on demand, so allow the normal model initialization period.
- [ ] Play, pause, seek, download and replay the generated audio.
- [ ] Listen for clipped sentence endings, missing tail audio, silence, distortion and pronunciation issues.
- **Expected:** audio is complete, correctly associated with the story and downloadable. If generation fails after the normal initialization attempt, record **blocked** with the visible error and sanitized health status; do not treat the feature as passed.

## E. Account isolation and security boundaries

### UAT-040 — Cross-account isolation
- [ ] Create disposable accounts A and B.
- [ ] In A, create a unique character, saved story and uploaded voice profile.
- [ ] Log out; log in as B.
- [ ] Attempt to list, open, rename, delete or download A's records using normal UI navigation.
- [ ] If comfortable, copy the resource URL from A and request it while authenticated as B (do not share the URL or token).
- **Expected:** B cannot see, modify, enumerate or download A's content. Requests are denied without leaking record existence or content.

### UAT-041 — Session and direct-route protection
- [ ] While logged out, open guest protected routes and try protected API calls.
- [ ] After logout, repeat using browser history and a previously opened resource URL.
- **Expected:** protected content is not returned; API requests require a valid session; cached page display does not permit further data access.

### UAT-042 — Admin separation
- [ ] From the public hostname, open `/app`, `/characters` and `/admin/users` while logged out.
- [ ] Confirm guest account credentials do not grant admin access.
- **Expected:** admin pages redirect to admin login or deny access; guest sessions never authorize admin APIs or controls.

## F. Admin smoke test (owner only)

### UAT-050 — Admin login and dashboard
- [ ] Open the admin entry point on the intended trusted device/network.
- [ ] Log in using the owner's admin credentials.
- [ ] Inspect diagnostics, provider labels, tunnel status, backup status and navigation.
- [ ] Log out and verify admin access is revoked.
- **Expected:** admin-only data/actions are available only to the administrator; statuses are clearly distinguished; logout revokes access.

### UAT-051 — Admin navigation and user management
- [ ] Open each admin pane, including characters and user management.
- [ ] Check desktop and mobile navigation consistency.
- [ ] Inspect user records without changing or deleting real accounts.
- **Expected:** consistent shell, active navigation state, no broken links, no accidental destructive action.

## G. Desktop and mobile regression

### UAT-060 — Desktop browser pass
- [ ] Repeat public landing, registration/login, guest home, characters, story, voices and library on desktop.
- [ ] Test keyboard Tab order, Enter submission, visible focus and Escape where applicable.
- [ ] Check browser console/network for failed requests that affect core workflows.
- **Expected:** no layout breakage, dead controls, keyboard traps or unexpected reloads.

### UAT-061 — Android/mobile pass
- [ ] Repeat public landing, login, guest home, characters, story, voices and library on Android.
- [ ] Test touch targets, on-screen keyboard, scrolling, upload picker and audio controls.
- [ ] Check portrait and landscape where practical.
- **Expected:** no overlap/clipping, controls remain tappable, keyboard does not hide required actions, no page-level horizontal overflow.

## H. Release acceptance

### UAT-070 — Privacy and support information
- [ ] Open the privacy notice and review controller identity, privacy contact email, account, generated-content and backup-retention statements.
- [ ] Confirm the residential postal address is not displayed, and the privacy contact email/link is correct.
- **Expected:** wording matches actual service behavior and the owner's current publication decision; no placeholder or contradictory statements. Address-disclosure legal applicability remains a separate unresolved item.

### UAT-071 — Final user journey
- [ ] Starting logged out, register a disposable account, verify email, log in, create a character, generate and save a story, open it from the library, then log out.
- [ ] Repeat the core journey on mobile.
- **Expected:** complete journey succeeds without manual database edits or operator intervention.

## Known pre-existing blocker

- XTTS has reported `speech_model_loaded=false` in development/production health because loading is lazy/on-demand. A local audit record documents an isolated CUDA smoke test: XTTS-v2 initialized on a GTX 1070 and generated a valid 11.43-second Hungarian WAV from the built-in female voice. UAT-033 remains untested until the owner verifies the authenticated guest UI flow, playback, saved audio, and download in the running application. Do not mark the full audio workflow accepted based only on the isolated synthesis test.

## Sign-off

- [ ] All mandatory tests pass or have an explicitly documented owner-approved exception.
- [ ] No unresolved P0/P1 defects.
- [ ] Desktop and Android regression completed.
- [ ] XTTS limitation resolved or explicitly accepted with a documented release scope decision.
- [ ] Owner confirms v1.0 release approval separately. This document does not authorize commit, tag, push, deployment or release.
