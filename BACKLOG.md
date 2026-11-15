# StoryTellingEngine — Post-v1.0 Feature Backlog

**Policy:** Do not implement these items in the v1.0 release branch. Revisit after v1.0.0 has been released and stabilized.

## v1.1 candidates

### SUPPORT-001 — Contact Support
- **Priority:** High
- **Status:** Backlog
- **Target:** v1.1
- **Request:** Add a visible Contact Support button and a support form.
- **Destination:** `support@story.tyhuri.hu`
- **Proposed fields:**
  - Name (optional)
  - Reply email (required)
  - Subject (required)
  - Message (required)
  - Optional screenshot/attachment, subject to safe file-type and size restrictions
- **Acceptance criteria:**
  - Button is discoverable and consistent across desktop and mobile.
  - Form validates required fields and email format.
  - Submission is sent server-side; mail credentials are never exposed to the browser.
  - Spam/rate protection and server-side validation are implemented.
  - User receives a clear success or failure message.
  - Support email includes enough context to investigate without unnecessarily collecting sensitive data.
  - Failures are logged safely and can be retried.
  - Verify delivery to `support@story.tyhuri.hu` before release of this feature.

## Backlog maintenance
- Add new requests here with an ID, priority, target version, and acceptance criteria.
- Do not pull backlog work into v1.0 unless it is required to fix a release blocker or security issue.
- Re-triage priorities after v1.0.0 production stabilization.
