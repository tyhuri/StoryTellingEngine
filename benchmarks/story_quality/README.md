# STE Hungarian story quality benchmark

Run from `STE-RC1-audit-work` with its existing Python environment:

```powershell
.\.venv\Scripts\python.exe benchmarks\story_quality\run.py --batch-size 1 --repeat 1
```

This sequential runner calls the production `app.create_story()` function. It records raw provider outputs, provider/model, system prompt fingerprints, stage timings, usage metadata when returned, retries, fallback events and errors. It never saves request URLs, headers, credentials or full prompts. Story content and reports are local artifacts in `benchmarks/story_quality/results/`. The runner checkpoints an updated JSON and Markdown report after each completed scenario. If the process is externally stopped, completed cases remain in the last checkpoint (which may still say `in_progress`). The runner does not write to the application database or call guest routes. Use only development configuration and synthetic prompts.

Use `--scenario ID` (repeatable) and `--repeat N` to select cases and runs. `--batch-size` groups sequential requests; it does not enable concurrency, to respect free-tier quotas. `--evaluator-model MODEL_ID` enables independent scoring of grammar/spelling, idiom, semantic and narrative coherence, character consistency, character introduction, narrative continuity, and age appropriateness with exact problematic sentence findings. Gemini is the default evaluator provider; `--evaluator-provider ollama --evaluator-model qwen3:14b` uses a local Ollama model without sending story text to an external evaluator. The evaluator model must differ from both the configured writer and auditor models. Ollama evaluation uses local compute; Gemini evaluation requires a configured API key and sends story text to Gemini. Model scores are a review aid, not ground truth, until calibrated against Hungarian-speaking reviewers.

Local Ollama models can be configured separately with `STORY_MODEL` (writer), `STORY_PROOFREADER_MODEL` (proofreader), and `STORY_AUDITOR_MODEL` (quality auditor); the latter two default to `STORY_MODEL`. The production gate still rejects missing, structurally invalid, or materially incoherent stories. Its v1.0 review prompt tolerates minor stylistic or isolated language imperfections while continuing to reject problems that undermine child comprehension, safety, required characters, or the core plot.

Run separate model/prompt configurations in separate invocations (with process-scoped environment overrides where needed), then compare JSON artifacts using `python benchmarks/story_quality/compare.py BEFORE.json AFTER.json --output comparison.md`. Prompt versions are hashes of the exact system prompt, so prompt changes are visible without storing prompt content.

The five `regression-*` cases reconstruct known failure patterns from local examples: incoherent chicken plot, weak causality/spatial continuity, repetitive fox ending, character identity/name inflection, and character handling. No separate bundle containing five full previously supplied stories was found in the available workspace. Varied cases cover ages, themes, character types, dialogue, and short/medium/long request lengths. Edit `scenarios.json` to add approved examples; keep sensitive story content local.

The actual guest-page success handler assigns `response.story` directly to the story editor. The runner records that value as the displayed text and checks it against the backend output; this verifies the data assignment contract, not browser typography or clipping. Complete the separate visual UI acceptance check for rendered layout.

Deterministic checks flag missing responses/text, unchanged writer output, repeated sentences, missing selected character names, likely truncation, requested-length deviations and backend/UI divergence. The report compares writer, proofreader and final category averages and their score delta when independent evaluations exist. Proposed v1.0 target: at least 70/100 average across calibrated categories, with no severe failures, missing stories, proofreading bypasses, or truncation. Do not treat the numerical threshold as calibrated until Hungarian-speaking reviewers score representative stories blind to stage and the evaluator rubric is checked against those scores.

## Local benchmark web UI

Start the developer-only viewer from the repository root:

```powershell
.\.venv\Scripts\python.exe benchmarks\story_quality\ui_server.py
```

Open [http://127.0.0.1:8791](http://127.0.0.1:8791). Select scenarios and one to three repetitions, then start the selected cases or all cases. The dashboard shows the current scenario and model stage, per-case progress, a short event log, and automatically loads the saved result when execution finishes. It supports canceling a running process. The result card follows the supplied visual template and shows writer/proofreader quality, scenario and severe-failure counts, pipeline comparison, and an example finding. Numerical quality stays marked **Unscored** until independent evaluator data is present; frontend output is labeled unscored because the runner does not drive a real browser.

The viewer uses only Python’s standard library, reads and writes benchmark artifacts under `benchmarks/story_quality/results/`, and binds to loopback; it is separate from the guest-facing app. Runs invoke `app.create_story()` through `run.py` with the current development environment and save raw story content locally. Keep result artifacts local.

### Character continuity dimension

The independent rubric now scores character introduction and narrative continuity separately. Review whether each character is identified and situated before acting or speaking, has a meaningful role, and retains consistent identity, relationships, attributes, and locations across scene transitions. These scores remain uncalibrated until reviewed by Hungarian-speaking readers.


The evaluator treats character introduction as whether each character is identified and situated before first action/dialogue and has a meaningful role. Narrative continuity covers identity, attributes, relationships, location transitions, chronology, and causal links. 
