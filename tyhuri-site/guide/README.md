# AI Field Guide v1.0 Release Candidate 1

An offline-first, static HTML handbook. No server, package manager, external runtime library, or internet connection is required to browse the handbook.

## Open
1. Extract this archive.
2. Open `index.html` in a modern browser.
3. Use the chapter navigation or search to move through the 30 numbered chapters and reference material.

## Contents
- 31 HTML pages (overview plus chapters/reference pages)
- `assets/styles.css`
- `assets/app.js`

## Release candidate status
This is a release candidate, not a final signed release. Automated JavaScript and structural checks pass. Basic browser accessibility, responsive rendering, and representative interaction checks have been performed. Exhaustive screen-reader and WCAG conformance testing are deferred beyond 1.0.

The OWASP GenAI Security Project's canonical 2026 Agentic Applications Top 10 page is confirmed as the official source. Automated link checking receives HTTP 403 from that host, which is treated as a fetch restriction rather than a broken reference.

See the project repository's `tools/QA_SCOPE.md` and `tools/MANUAL_RENDER_REVIEW.md` for verification scope and limitations. Internal QA files are intentionally not included in this user-facing package.
