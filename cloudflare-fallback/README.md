# StoryTellingEngine edge fallback

This folder is a self-contained, dependency-free fallback page intended for independent Cloudflare Pages hosting.

## Critical deployment detail

The page must be hosted outside the Windows machine running the StoryTellingEngine tunnel. Serving it from the app or existing tunnel cannot help when that machine is offline.

The current tunnel owns `story.tyhuri.hu` and forwards to localhost:8788. A Pages deployment on a separate hostname (for example, `story-fallback.tyhuri.hu`) is independently reachable, but it will not automatically replace the main hostname when the tunnel is down.

Automatic fallback on `story.tyhuri.hu` requires Cloudflare edge routing in front of the tunnel, normally a Worker that fetches the tunnel through a separate origin hostname and returns this page when the origin fails. Do not attach Pages directly to the existing hostname: that conflicts with the current tunnel DNS/route. This requires Cloudflare account access and a tested alternate tunnel origin hostname.

## Preview

Open `index.html` locally. Hungarian is the default; EN/HU switch, artwork, fonts and scripts are all self-contained. No external assets or APIs are required.
