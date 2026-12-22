# Tyhuri Pages site

Static Cloudflare Pages output directory: `tyhuri-site/`.

Recommended Cloudflare Pages setup:
- Git integration: GitHub repository `tyhuri/StoryTellingEngine`
- Production branch: `feat/tyhuri-main-landing` for initial verification, then change to `main` after the feature is merged
- Build command: leave empty
- Build output directory: `tyhuri-site`
- Root directory: `/`
- Custom domains: `tyhuri.hu` and `www.tyhuri.hu`

## Hosted projects

- StoryTellingEngine remains on `story.tyhuri.hu` through the existing named Cloudflare Tunnel. It is not part of this Pages deployment.
- AI Field Guide is served at `https://tyhuri.hu/guide/` as a static subdirectory of this Pages project. No additional DNS record, subdomain, Worker route or tunnel is required.
- The guide's canonical source remains the separate GitHub repository `tyhuri/ChatGPT_guide`. Copy the contents of an accepted release archive into `tyhuri-site/guide/` (strip the archive's top-level wrapper directory) when preparing a website release.
- The v1.0 deployment artifact is `AI_Field_Guide_v1.0.zip`; its SHA-256 is `EE594D7F3436D6D55D83EA5DED5E974B72EEE14A41E1B464874E13C5DAB78163`.

The main site and the guide are static. Publishing the guide does not change StoryTellingEngine's production app, Cloudflare Tunnel, or DNS routing.
