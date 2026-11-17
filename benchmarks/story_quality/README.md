# StoryTellingEngine local story-quality benchmark

This is developer tooling under `benchmarks/story_quality/`, separate from the guest-facing app. The runner calls the canonical `app.create_story()` implementation; Gemini Flash-Lite (`gemini-3.5-flash-lite`) is the default writer. It does not add a proofreader or auditor stage. The optional evaluator is a separate, explicit model call.

The runner and viewer execute locally, and the viewer binds to loopback only. A Gemini writer or evaluator call sends prompts/story text to Google's API and may incur charges. Do not start any model/API benchmark without explicit authorization. Existing result artifacts are not validated release evidence and must not be presented as benchmark success.

## CLI runner

Run from the StoryTellingEngine repository root with its Python environment. Check `scenarios.json` for valid scenario IDs.

```powershell
.\.venv\Scripts\python.exe benchmarks\story_quality\run.py --scenario ID --repeat 1
```

The runner records the selected provider/model, a fingerprint of the system prompt, response metadata, timings, retries, deterministic checks and the backend/editor text-assignment contract. It does not save request URLs, headers, credentials or full prompts. Raw story output and reports are written under `benchmarks/story_quality/results/`, which is ignored by Git. The tool does not write to application databases or call guest routes.

Deterministic checks identify missing output, repetition, missing selected character names, likely truncation and approximate length deviations. They do not measure Hungarian fluency, narrative quality or child safety, and they are not a quality pass. Linguistic categories remain unscored unless an independent evaluator is explicitly requested.

To request an independent evaluator, add `--evaluator-model MODEL_ID`. It must differ from the configured writer model. The default evaluator provider is Gemini; `--evaluator-provider ollama` selects local Ollama. A Gemini evaluator call sends the story and scenario to Gemini. Model scores are uncalibrated until compared with blind human reviews by Hungarian-speaking readers.

Compare two local JSON results with:

```powershell
.\.venv\Scripts\python.exe benchmarks\story_quality\compare.py BEFORE.json AFTER.json --output comparison.md
```

## Local benchmark viewer

Start the developer-only viewer from the repository root:

```powershell
.\.venv\Scripts\python.exe benchmarks\story_quality\ui_server.py
```

Open [http://127.0.0.1:8791](http://127.0.0.1:8791). The dashboard selects scenarios, starts or cancels a runner process, and reads local artifacts. Clicking a run button makes model calls; only do so after explicit authorization. The displayed editor value is simulated from the guest-page assignment and is not captured from a real browser.

Older result files remain local and are still readable by the viewer, but their historical multi-stage analysis does not describe the current single-writer implementation.

Edit `scenarios.json` only with approved synthetic prompts. Keep sensitive story content and generated results local.
