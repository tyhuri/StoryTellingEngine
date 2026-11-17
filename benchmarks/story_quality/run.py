"""Run the canonical StoryTellingEngine writer and capture output locally."""

import argparse
import hashlib
import json
import re
import sys
import time
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
APP_ROOT = HERE.parents[1]
sys.path.insert(0, str(APP_ROOT))
import app  # noqa: E402


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


def safe_error(exc):
    message = re.sub(r"https?://\S+|key=[^\s&]+|AIza[0-9A-Za-z_-]{20,}", "[redacted]", str(exc))
    message = re.sub(r"(?i)(api[_ -]?key|token|secret)\s*[:=]\s*[^\s,;]+", r"\1=[redacted]", message)
    return {"type": type(exc).__name__, "message": message[:240]}


def extract_response(raw, provider):
    data = json.loads(raw.decode("utf-8"))
    if provider == "gemini":
        candidates = data.get("candidates", [])
        candidate = candidates[0] if candidates else {}
        text = "".join(part.get("text", "") for part in candidate.get("content", {}).get("parts", []))
        return text.strip(), candidate.get("finishReason"), data.get("usageMetadata")
    return data.get("message", {}).get("content", "").strip(), data.get("done_reason"), {
        "prompt_tokens": data.get("prompt_eval_count"),
        "completion_tokens": data.get("eval_count"),
    }


def capture_story(scenario):
    import urllib.request

    original = urllib.request.urlopen
    calls = []

    def observed(request, *args, **kwargs):
        url = request.full_url if hasattr(request, "full_url") else str(request)
        host = urlparse(url).hostname or "unknown"
        payload = {}
        try:
            payload = json.loads(request.data.decode("utf-8")) if getattr(request, "data", None) else {}
        except (AttributeError, UnicodeDecodeError, json.JSONDecodeError):
            pass

        provider = "gemini" if host == "generativelanguage.googleapis.com" else "ollama"
        model = app.GEMINI_MODEL if provider == "gemini" else str(payload.get("model", app.STORY_MODEL))
        if provider == "gemini":
            system = "\n".join(
                part.get("text", "") for part in payload.get("systemInstruction", {}).get("parts", [])
            )
        else:
            system = "\n".join(
                message.get("content", "") for message in payload.get("messages", [])
                if message.get("role") == "system"
            )
        item = {
            "stage": "writer",
            "provider": provider,
            "model": model,
            "prompt_version": digest(system),
            "duration_seconds": None,
            "raw_output": None,
            "finish_reason": None,
            "token_usage": None,
            "error": None,
        }
        calls.append(item)
        print(f"STAGE {scenario['id']} writer started", flush=True)
        started = time.monotonic()
        try:
            with original(request, *args, **kwargs) as response:
                raw = response.read()
            text, finish, usage = extract_response(raw, provider)
            item.update(raw_output=text, finish_reason=finish, token_usage=usage)

            class Replay:
                def __enter__(self):
                    return self

                def __exit__(self, *_):
                    return False

                def read(self):
                    return raw

            return Replay()
        except Exception as exc:
            item["error"] = safe_error(exc)
            raise
        finally:
            item["duration_seconds"] = round(time.monotonic() - started, 3)
            print(f"STAGE {scenario['id']} writer finished ({item['duration_seconds']:.1f}s)", flush=True)

    urllib.request.urlopen = observed
    started = time.monotonic()
    backend = None
    error = None
    try:
        request = app.StoryRequest(
            theme=scenario["theme"],
            language="hu",
            age=scenario["age"],
            length=scenario["length"],
            aspects=scenario.get("aspects", []),
            intensity=2,
            characters=scenario.get("characters", []),
        )
        backend = app.create_story(request)
    except Exception as exc:
        error = safe_error(exc)
    finally:
        urllib.request.urlopen = original

    backend_text = backend.get("story") if backend else None
    writer_text = next((call["raw_output"] for call in reversed(calls) if call["raw_output"]), None)
    frontend_text = backend_text
    selected_provider = getattr(app, "STORY_PROVIDER", "gemini")
    selected_model = app.GEMINI_MODEL if selected_provider == "gemini" else app.STORY_MODEL
    return {
        "scenario_id": scenario["id"],
        "scenario_kind": scenario["kind"],
        "scenario_input": {
            key: scenario.get(key) for key in ("theme", "age", "length", "aspects", "characters")
        },
        "configuration": {
            "writer_provider": calls[-1]["provider"] if calls else selected_provider,
            "writer_model": calls[-1]["model"] if calls else selected_model,
            "writer_prompt_version": calls[-1]["prompt_version"] if calls else None,
        },
        "stages": {
            "writer": writer_text,
            "backend_final": backend_text,
            "frontend_displayed": frontend_text,
        },
        "stage_calls": calls,
        "duration_seconds": round(time.monotonic() - started, 3),
        "retry_count": max(0, len(calls) - 1),
        "fallback_events": ([backend["fallback_reason"]] if backend and backend.get("fallback_reason") else []),
        "error": error,
    }


def evaluate(text, scenario):
    score_keys = (
        "grammar_spelling", "idiom", "semantic", "narrative", "character",
        "character_introduction", "narrative_continuity", "age", "repetition",
    )
    if not text:
        return {
            "scores": {key: None for key in score_keys},
            "findings": [{"severity": "severe", "category": "missing_text", "message": "No story text was returned."}],
        }

    sentences = [sentence.strip() for sentence in re.split(r"(?<=[.!?…])\s+", text) if len(sentence.split()) > 3]
    body_text = text.split("\n", 1)[1] if "\n" in text else text
    words = re.findall(r"\b[\wÁÉÍÓÖŐÚÜŰáéíóöőúüű]+\b", body_text.casefold())
    repeated = [
        sentence for sentence, count in Counter(
            re.sub(r"\W+", " ", item.casefold()) for item in sentences
        ).items() if count > 1
    ]
    findings = []
    if repeated:
        findings.append({
            "severity": "major",
            "category": "repetition",
            "message": "Repeated sentence(s): " + " | ".join(repeated)[:500],
        })
    missing_names = [
        character["name"] for character in scenario.get("characters", [])
        if character["name"].casefold() not in text.casefold()
    ]
    if missing_names:
        findings.append({
            "severity": "major",
            "category": "character_consistency",
            "message": "Required character name(s) missing: " + ", ".join(missing_names),
        })
    truncated = bool(text and text[-1] not in ".!?…»”\"'" and len(text) > 500)
    if truncated:
        findings.append({
            "severity": "severe",
            "category": "truncation",
            "message": "Output has no sentence ending marker.",
        })

    target_ranges = {"short": (250, 350), "medium": (500, 700), "long": (850, 1050)}
    bounds = target_ranges.get(scenario.get("length"))
    if bounds and not bounds[0] <= len(words) <= bounds[1]:
        low, high = bounds
        severity = "major" if len(words) < low * 0.8 or len(words) > high * 1.2 else "minor"
        findings.append({
            "severity": severity,
            "category": "story_length",
            "message": f"{scenario.get('length')} target is about {low}–{high} words; output body has {len(words)}.",
        })
    scores = {
        "grammar_spelling": None,
        "idiom": None,
        "semantic": None,
        "narrative": None,
        "character": 100 if not missing_names else 40,
        "character_introduction": None,
        "narrative_continuity": None,
        "age": None,
        "repetition": max(0, 100 - 30 * len(repeated)),
    }
    return {
        "scores": scores,
        "findings": findings,
        "deterministic": {
            "word_count": len(words),
            "sentence_count": len(sentences),
            "requested_length": scenario.get("length"),
            "repeated_sentences": repeated,
            "missing_names": missing_names,
            "truncated": truncated,
        },
    }


def llm_evaluate(text, scenario, model, provider="gemini"):
    """Run an independent evaluator only when explicitly selected on the CLI."""
    import urllib.request

    configured_models = {app.STORY_MODEL, app.GEMINI_MODEL}
    if provider == "gemini":
        if not app.GEMINI_API_KEY:
            return {"error": "No configured Gemini API key; linguistic categories remain unscored."}
    if model in configured_models:
        return {"error": "Evaluator model must differ from the configured writer model."}

    prompt = (
        "You are an independent Hungarian children's literature evaluator. Score 0-100: grammar_spelling, idiom, "
        "semantic_coherence, narrative_coherence, character_consistency, character_introduction, "
        "narrative_continuity, age_appropriateness. Character introduction checks whether every character is "
        "naturally identified and situated before first acting/speaking, has a meaningful role, and is not an "
        "arbitrary extra. Narrative continuity checks identity, relationships, attributes, locations, transitions, "
        "chronology and causal links across the complete story. Return exact problematic sentences, severity "
        "(severe/major/minor), and concise English explanations. Do not rewrite. Return strictly one JSON object "
        "with integer scores from 0 to 100 and a findings array. Include every score key; use an empty findings "
        "array when no defects are found.\nScenario: "
        + json.dumps(scenario, ensure_ascii=False) + "\nStory:\n" + text
    )
    started = time.monotonic()
    try:
        if provider == "gemini":
            payload = {
                "systemInstruction": {"parts": [{"text": "Independent evaluator; do not rewrite. Return rubric-based JSON only."}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0, "responseMimeType": "application/json", "maxOutputTokens": 1800},
            }
            request = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={app.GEMINI_API_KEY}",
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=app.GEMINI_TIMEOUT_SECONDS) as response:
                data = json.loads(response.read().decode("utf-8"))
            body = "".join(
                part.get("text", "") for part in data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
            )
            usage = data.get("usageMetadata")
        else:
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": "Independent Hungarian children's literature evaluator. Do not rewrite. Return rubric-based JSON only."},
                    {"role": "user", "content": prompt},
                ],
                "stream": False,
                "think": False,
                "format": "json",
                "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 1800},
            }
            request = urllib.request.Request(
                app.OLLAMA_URL + "/api/chat",
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=480) as response:
                data = json.loads(response.read().decode("utf-8"))
            if data.get("done_reason") != "stop":
                raise ValueError("Evaluator response was incomplete")
            body = data.get("message", {}).get("content", "")
            usage = {
                "prompt_tokens": data.get("prompt_eval_count"),
                "completion_tokens": data.get("eval_count"),
            }
        result = json.loads(body)
        return {
            "provider": provider,
            "model": model,
            "prompt_version": digest("independent-hu-evaluator-v1"),
            "duration_seconds": round(time.monotonic() - started, 3),
            "token_usage": usage,
            "scores": result.get("scores", {}),
            "findings": result.get("findings", []),
        }
    except Exception as exc:
        return {
            "provider": provider,
            "model": model,
            "duration_seconds": round(time.monotonic() - started, 3),
            "error": safe_error(exc),
        }


def report(results, path, run_id, status):
    completed = [result for result in results if result["stages"]["backend_final"]]
    severe_count = sum(
        finding.get("severity") == "severe"
        for result in results
        for finding in result.get("evaluation", {}).get("deterministic", {}).get("findings", [])
    )
    lines = [
        "# StoryTellingEngine local writer benchmark",
        "",
        f"Run: `{run_id}` · {datetime.now(timezone.utc).isoformat()} · status: {status}",
        "",
        f"Scenarios: {len(results)} · completed: {len(completed)} · failures: {len(results) - len(completed)} · severe deterministic findings: {severe_count}",
        "",
        "> This report is not a quality pass/fail certification. Linguistic scores require independent human calibration; review findings and representative stories before drawing conclusions.",
        "",
        "## Writer configuration",
        "",
        "| Scenario | Provider/model | System-prompt fingerprint |",
        "|---|---|---|",
    ]
    for result in results:
        config = result["configuration"]
        lines.append(
            f"| {result['scenario_id']} | {config.get('writer_provider')}/{config.get('writer_model')} | "
            f"`{config.get('writer_prompt_version') or 'unavailable'}` |"
        )

    evaluations = [
        result.get("evaluation", {}).get("llm_stages", {}).get("writer", {})
        for result in results
    ]
    evaluators = sorted({
        f"{evaluation.get('provider')}/{evaluation.get('model')}"
        for evaluation in evaluations if evaluation.get("provider")
    })
    lines.extend(["", "## Independent evaluation", ""])
    if evaluators:
        lines.append(
            "Evaluator: " + ", ".join(evaluators)
            + ". Scores are uncalibrated model-assisted observations, not proof of quality."
        )
        categories = sorted({
            category
            for evaluation in evaluations
            for category in evaluation.get("scores", {})
        })
        if categories:
            lines.extend(["", "| Category | Mean score |", "|---|---:|"])
            for category in categories:
                values = [
                    evaluation.get("scores", {}).get(category)
                    for evaluation in evaluations
                    if isinstance(evaluation.get("scores", {}).get(category), (int, float))
                ]
                mean = sum(values) / len(values) if values else None
                lines.append(f"| {category} | {mean:.1f} |" if mean is not None else f"| {category} | unscored |")
    else:
        lines.append("No independent evaluator was run; linguistic and semantic categories remain unscored.")

    lines.extend([
        "",
        "## Scenario results",
        "",
        "| Scenario | Body words | Deterministic findings | Backend/editor | Duration | Model calls |",
        "|---|---:|---:|---|---:|---:|",
    ])
    for result in results:
        evaluation = result.get("evaluation", {}).get("deterministic", {})
        details = evaluation.get("deterministic", {})
        backend = result["stages"]["backend_final"]
        displayed = result["stages"]["frontend_displayed"]
        transport = "match" if backend is not None and backend == displayed else "N/A" if backend is None else "DIFF"
        lines.append(
            f"| {result['scenario_id']} | {details.get('word_count', 0)} | "
            f"{len(evaluation.get('findings', []))} | {transport} | "
            f"{result['duration_seconds']:.1f}s | {len(result['stage_calls'])} |"
        )
        if result.get("error"):
            lines.append(f"| └ error | — | — | — | — | {result['error']['type']} |")
        for finding in evaluation.get("findings", []):
            lines.append(f"| └ {finding['severity']} / {finding['category']} | — | — | — | — | {finding['message']} |")
        independent = result.get("evaluation", {}).get("llm_stages", {}).get("writer", {})
        for finding in independent.get("findings", []):
            lines.append(
                f"| └ evaluator / {finding.get('severity', 'review')} | — | — | — | — | "
                f"{finding.get('sentence', '')} — {finding.get('explanation', '')} |"
            )

    for result in results:
        lines.extend([
            "",
            f"## {result['scenario_id']}",
            "",
            "**Writer output**",
            "",
            "```text",
            result["stages"]["writer"] or "(missing)",
            "```",
            "",
            "**Backend final / frontend displayed**",
            "",
            "```text",
            result["stages"]["backend_final"] or "(missing)",
            "```",
        ])
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Run local StoryTellingEngine story-quality checks.")
    parser.add_argument("--batch-size", type=int, default=1, help="Sequential scenarios per batch")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--scenario", action="append", help="Scenario ID; repeat this option to select several")
    parser.add_argument("--evaluator-model", help="Optional independent model; makes additional model calls")
    parser.add_argument(
        "--evaluator-provider", choices=("gemini", "ollama"), default="gemini",
        help="Independent evaluator provider (Gemini API or local Ollama)",
    )
    parser.add_argument("--output-dir", type=Path, default=HERE / "results")
    args = parser.parse_args()
    all_scenarios = json.loads((HERE / "scenarios.json").read_text(encoding="utf-8"))
    scenarios = [item for item in all_scenarios if not args.scenario or item["id"] in args.scenario]
    if not scenarios:
        parser.error("No matching scenarios")
    if args.batch_size < 1 or args.repeat < 1:
        parser.error("batch size and repeat must be positive")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    started_at = datetime.now(timezone.utc)
    run_id = started_at.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]
    results = []
    data_path = args.output_dir / f"{run_id}.json"
    report_path = args.output_dir / f"{run_id}.md"

    def save_artifacts(status):
        payload = {
            "run_id": run_id,
            "created_at": started_at.isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "status": status,
            "results": results,
            "privacy": {"credentials_saved": False, "storage": "local development artifacts"},
        }
        temporary_json = Path(str(data_path) + ".tmp")
        temporary_report = Path(str(report_path) + ".tmp")
        report(results, temporary_report, run_id, status)
        temporary_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary_report.replace(report_path)
        temporary_json.replace(data_path)

    try:
        for cycle in range(args.repeat):
            for start in range(0, len(scenarios), args.batch_size):
                for scenario in scenarios[start:start + args.batch_size]:
                    print(f"[{cycle + 1}/{args.repeat}] {scenario['id']}", flush=True)
                    result = capture_story(scenario)
                    result["evaluation"] = {
                        "deterministic": evaluate(result["stages"]["backend_final"], scenario),
                        "llm_stages": {},
                    }
                    if args.evaluator_model and result["stages"]["backend_final"]:
                        result["evaluation"]["llm_stages"]["writer"] = llm_evaluate(
                            result["stages"]["backend_final"],
                            scenario,
                            args.evaluator_model,
                            args.evaluator_provider,
                        )
                    results.append(result)
                    save_artifacts("in_progress")
                    print(f"SCENARIO {scenario['id']} checkpoint saved ({result['duration_seconds']:.1f}s)", flush=True)
    except KeyboardInterrupt:
        save_artifacts("interrupted")
        print(f"Interrupted run checkpoint saved.\nJSON: {data_path}\nReport: {report_path}", flush=True)
        return

    save_artifacts("completed")
    print(f"JSON: {data_path}\nReport: {report_path}", flush=True)


if __name__ == "__main__":
    main()
