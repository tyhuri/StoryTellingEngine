# StoryTellingEngine

An AI-powered storytelling platform for creating personalized stories and bringing them to life with character-driven narration and reusable voice profiles.

## Project overview

StoryTellingEngine is being developed as a modular storytelling ecosystem. It combines AI-assisted story generation, character and story continuity, and multi-voice text-to-speech in a responsive web application. It is also designed to integrate with **Rocky**, an external AI companion.

## Planned capabilities

- AI story generation with Google Gemini and configurable local-model fallback.
- Up to five custom characters per story.
- Persistent character profiles and story context for narrative continuity.
- Multi-voice narration and reusable voice profiles.
- Voice recording and voice cloning workflows using XTTS.
- Separate story-generation and audio-playback controls.
- Guest accounts with private story libraries, plus a separate administrator interface.
- Story and audio saving and export.
- Responsive, mobile-friendly interface with modular feature pages.
- Provider status, diagnostics, fallback visibility, and service controls.
- Integration hooks for Rocky and future hardware or AI services.

## Architecture and development

The project is intended to remain modular, provider-agnostic where practical, and easy to extend. Features should be separated into clear components and services, with guest and administrator permissions enforced independently.

The implementation is evolving. Specific installation steps, dependencies, configuration variables, and deployment instructions will be documented here as the application structure stabilizes.

## Project status

Active development. Features listed above describe the project direction and may not all be available in every revision.

## License

Copyright (c) 2026 tyhuri. All rights reserved.

This repository is provided for private development. No permission is granted to use, copy, modify, publish, distribute, sublicense, or sell any part of the software without prior written permission from the copyright holder. See [LICENSE](LICENSE).
