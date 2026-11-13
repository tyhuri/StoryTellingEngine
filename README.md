# StoryTellingEngine

A local-first storytelling web application with Gemini-based story generation, XTTS-v2 speech synthesis, reusable voice profiles, character libraries, guest accounts, and a mobile-friendly browser interface.

## Features
- Admin and registered guest workspaces
- Separate character libraries for the administrator and each guest account
- Story generation with selectable characters and configurable generation options
- XTTS-v2 speech generation and playback
- Saved stories and reusable voice profiles
- LAN access from phones and other devices on the trusted home network
- Optional external guest access through the configured sharing/tunnel layer

## Requirements
- Windows 10/11
- Python 3.11
- NVIDIA GPU recommended for local XTTS-v2 inference
- Gemini API credentials for cloud story generation
- Optional Cloudflare Tunnel configuration for external guest access

## Setup
1. Clone this repository.
2. Run .\setup.ps1 in PowerShell.
3. Configure local secrets and settings in .env as required by the application.
4. Run .\start.ps1.
5. Open http://localhost:8787 on the host PC, or use the host's LAN IP from another device on the same network.

Do not expose the application directly to the public internet. Use the supported sharing/tunnel configuration and keep authentication enabled.

## Runtime data and secrets
The following are intentionally excluded from Git:
- .env and credentials
- data/ including guest accounts, saved stories, voice profiles, recordings and generated audio
- Python virtual environments and caches
- Downloaded AI model weights
- Logs, temporary files and local backups

Back up data/ separately. It contains user content and account data and should not be committed to a source repository.

## Model licensing
Review the applicable licenses and terms for XTTS-v2, PyTorch, Gemini and any other model or API used before deployment or distribution.

[executed on device: DESKTOP-8R8F2QC (2f3a2701-f849-4861-bbe4-270bdf22fdda)]