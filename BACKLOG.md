# StoryTellingEngine backlog

Features deferred until after the v1.0 release. Do not implement these during the release audit.

## Post-v1.0

### High priority
- [ ] **Remove the external-sharing toggle** — Remove the separate external-sharing enable/disable state and its admin controls. Keep the guest site and Cloudflare Tunnel available in normal operation; use the existing maintenance mode as the only way to make the guest site unavailable. Remove the obsolete disabled-sharing message and related 503 gates, then verify guest registration, login and maintenance-mode behavior.
- [ ] **Contact Support button and support form** — Add a clearly visible Contact Support action in the guest-facing application, with a form that sends support requests to `support@story.tyhuri.hu`. Include validation, spam/rate limiting, privacy-conscious handling, success/failure feedback and a clear statement about what information is submitted. Verify delivery and Reply-To behavior before enabling in production.

## Backlog rules
- v1.0 scope is frozen. New feature requests are recorded here only.
- Do not implement backlog items until v1.0 has been released and the user explicitly starts post-release work.
