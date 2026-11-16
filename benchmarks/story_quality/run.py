"""Run the real STE story pipeline and capture stage outputs locally.

No prompts, request headers, URLs with query strings, environment values or keys are saved.
"""
import argparse
import hashlib
import json
import os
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
    # Never serialize an exception's request URL or raw body.
    message = re.sub(r"https?://\S+|key=[^\s&]+|AIza[0-9A-Za-z_-]{20,}", "[redacted]", str(exc))
    message = re.sub(r"(?i)(api[_ -]?key|token|secret)\s*[:=]\s*[^\s,;]+", r"\1=[redacted]", message)
    return {"type": type(exc).__name__, "message": message[:240]}


def extract_response(raw, provider):
    data = json.loads(raw.decode("utf-8"))
    if provider == "gemini":
        candidates = data.get("candidates", [])
        candidate = candidates[0] if candidates else {}
        text = "".join(p.get("text", "") for p in candidate.get("content", {}).get("parts", []))
        return text.strip(), candidate.get("finishReason"), data.get("usageMetadata")
    return data.get("message", {}).get("content", "").strip(), data.get("done_reason"), {
        "prompt_tokens": data.get("prompt_eval_count"), "completion_tokens": data.get("eval_count")}


def capture_pipeline(scenario):
    import urllib.request
    original = urllib.request.urlopen
    calls = []

    def observed(request, *args, **kwargs):
        url = request.full_url if hasattr(request, "full_url") else str(request)
        host = urlparse(url).hostname or "unknown"
        payload = {}
        try:
            payload = json.loads(request.data.decode("utf-8")) if getattr(request, "data", None) else {}
        except Exception:
            pass
        provider = "gemini" if "generativelanguage.googleapis.com" in host else "ollama"
        model = app.GEMINI_MODEL if provider == "gemini" else str(payload.get("model", app.STORY_MODEL))
        prompt = ""
        system = ""
        if provider == "gemini":
            system = "\n".join(x.get("text", "") for x in payload.get("systemInstruction", {}).get("parts", []))
            prompt = "\n".join(x.get("text", "") for c in payload.get("contents", []) for x in c.get("parts", []))
        else:
            msgs = payload.get("messages", [])
            system = "\n".join(m.get("content", "") for m in msgs if m.get("role") == "system")
            prompt = "\n".join(m.get("content", "") for m in msgs if m.get("role") == "user")
        system_folded, prompt_folded = system.casefold(), prompt.casefold()
        if "független magyar gyermekkönyv-szerkesztőként, kritikusan" in system_folded:
            stage = "auditor"
        elif "gyermekkönyv-szerkesztőként dolgozz" in system_folded or "a teljes eredeti mese:" in prompt_folded:
            stage = "proofreader"
        else:
            stage = "writer"
        started = time.monotonic()
        item = {"stage": stage, "provider": provider, "model": model, "prompt_version": digest(system),
                "duration_seconds": None, "raw_output": None, "finish_reason": None,
                "token_usage": None, "error": None}
        calls.append(item)
        print(f"STAGE {scenario['id']} {stage} started", flush=True)
        try:
            response = original(request, *args, **kwargs)
            raw = response.read()
            text, finish, usage = extract_response(raw, provider)
            item.update(raw_output=text, finish_reason=finish, token_usage=usage)
            # Preserve the response interface expected by app.create_story.
            class Replay:
                def __enter__(self): return self
                def __exit__(self, *_): return False
                def read(self): return raw
            return Replay()
        except Exception as exc:
            item["error"] = safe_error(exc)
            raise
        finally:
            item["duration_seconds"] = round(time.monotonic() - started, 3)
            print(f"STAGE {scenario['id']} {stage} finished ({item['duration_seconds']:.1f}s)", flush=True)

    urllib.request.urlopen = observed
    started = time.monotonic()
    backend = None
    error = None
    try:
        req = app.StoryRequest(theme=scenario["theme"], language="hu", age=scenario["age"], length=scenario["length"],
                               aspects=scenario.get("aspects", []), intensity=2, characters=scenario.get("characters", []))
        backend = app.create_story(req)
    except Exception as exc:
        error = safe_error(exc)
    finally:
        urllib.request.urlopen = original
    elapsed = time.monotonic() - started
    outputs = {"writer": None, "proofreader": None, "auditor": None}
    for call in calls:
        if call["raw_output"]:
            outputs[call["stage"]] = call["raw_output"]
    backend_text = backend.get("story") if backend else None
    # This mirrors the actual guest-app.html success handler: $("story").value=d.story.
    frontend = backend_text if backend_text is not None else None
    return {"scenario_id": scenario["id"], "scenario_kind": scenario["kind"],
            "scenario_input": {key: scenario.get(key) for key in ("theme", "age", "length", "aspects", "characters")}, "configuration": {
                "writer_provider": next((c["provider"] for c in calls if c["stage"] == "writer"), None),
                "writer_model": next((c["model"] for c in calls if c["stage"] == "writer"), None),
                "writer_prompt_version": next((c["prompt_version"] for c in calls if c["stage"] == "writer"), None),
                "proofreader_provider": next((c["provider"] for c in calls if c["stage"] == "proofreader"), None),
                "proofreader_model": next((c["model"] for c in calls if c["stage"] == "proofreader"), None),
                "proofreader_prompt_version": next((c["prompt_version"] for c in calls if c["stage"] == "proofreader"), None),
                "auditor_provider": next((c["provider"] for c in calls if c["stage"] == "auditor"), None),
                "auditor_model": next((c["model"] for c in calls if c["stage"] == "auditor"), None),
                "auditor_prompt_version": next((c["prompt_version"] for c in calls if c["stage"] == "auditor"), None)},
            "stages": {"writer": outputs["writer"], "proofreader": outputs["proofreader"], "auditor": outputs["auditor"],
                       "backend_final": backend_text, "frontend_displayed": frontend},
            "stage_calls": calls, "duration_seconds": round(elapsed, 3),
            "retry_count": max(0, len(calls) - len({(c["stage"], c["provider"]) for c in calls})),
            "fallback_events": ([backend.get("fallback_reason")] if backend and backend.get("fallback_reason") else []),
            "error": error}


def evaluate(text, scenario):
    if not text:
        return {"scores": {k: None for k in ("grammar_spelling", "idiom", "semantic", "narrative", "character", "character_introduction", "narrative_continuity", "age", "repetition")},
                "findings": [{"severity": "severe", "category": "missing_text", "message": "No story text was returned."}]}
    sentences = [s.strip() for s in re.split(r"(?<=[.!?…])\s+", text) if len(s.split()) > 3]
    body_text = text.split("\n", 1)[1] if "\n" in text else text
    words = re.findall(r"\b[\wÁÉÍÓÖŐÚÜŰáéíóöőúüű]+\b", body_text.casefold())
    repeated = [s for s, n in Counter(re.sub(r"\W+", " ", x.casefold()) for x in sentences).items() if n > 1]
    findings = []
    if repeated:
        findings.append({"severity": "major", "category": "repetition", "message": "Repeated sentence(s): " + " | ".join(repeated)[:500]})
    missing_names = [c["name"] for c in scenario.get("characters", []) if c["name"].casefold() not in text.casefold()]
    if missing_names:
        findings.append({"severity": "major", "category": "character_consistency", "message": "Required character name(s) missing: " + ", ".join(missing_names)})
    truncated = bool(text and text[-1] not in ".!?…»”\"'" and len(text) > 500)
    if truncated:
        findings.append({"severity": "severe", "category": "truncation", "message": "Output has no sentence ending marker."})
    target_ranges = {"short": (250, 350), "medium": (500, 700), "long": (850, 1050)}
    bounds = target_ranges.get(scenario.get("length"))
    if bounds and not bounds[0] <= len(words) <= bounds[1]:
        low, high = bounds
        severity = "major" if len(words) < low * 0.8 or len(words) > high * 1.2 else "minor"
        findings.append({"severity": severity, "category": "story_length",
                         "message": f"{scenario.get('length')} target is about {low}–{high} words; output body has {len(words)}."})
    scores = {"grammar_spelling": None, "idiom": None, "semantic": None, "narrative": None, "character": 100 if not missing_names else 40,
              "character_introduction": None, "narrative_continuity": None,
              "age": None, "repetition": max(0, 100 - 30 * len(repeated))}
    return {"scores": scores, "findings": findings,
            "deterministic": {"word_count": len(words), "sentence_count": len(sentences), "requested_length": scenario.get("length"), "repeated_sentences": repeated,
                              "missing_names": missing_names, "truncated": truncated}}


def normalize_story_text(candidate):
    lines = (candidate or "").replace("\r\n", "\n").replace("\r", "\n").strip().split("\n")
    lines = [line.strip().removeprefix("**").removesuffix("**").removeprefix("__").removesuffix("__") for line in lines]
    if lines and lines[0].startswith("#"):
        lines[0] = lines[0].lstrip("# ").strip()
    metadata = {"karakter-nyilvántartás:", "karakter-nyilvantartas:", "karakterlista:", "szereplőlista:", "szereplő-nyilvántartás:"}
    for index, line in enumerate(lines):
        heading = line.strip().strip("*_ ").casefold()
        if heading in metadata or heading.startswith("karakter-nyilvántartás:"):
            lines = lines[:index]
            break
    while lines and (not lines[-1].strip() or lines[-1].strip() in ("---", "***", "___", "```")):
        lines.pop()
    lines = [line.replace("**", "").replace("__", "") for line in lines]
    return "\n".join(lines).strip()


def stage_delta(before, after):
    before, after = normalize_story_text(before), normalize_story_text(after)
    if not before or not after: return None
    return {"changed": before != after, "before_chars": len(before), "after_chars": len(after),
            "relative_length": round(len(after) / max(1, len(before)), 3)}


def quality_audit_passed(response):
    value = (response or "").strip()
    first_line = value.splitlines()[0].strip().casefold() if value else ""
    return first_line in {"pass", "pass.", "pass!"}


def proofreader_guard_diagnostics(candidate, original, scenario):
    """Mirror current STE output normalization and deterministic proofread guard."""
    value = normalize_story_text(candidate)
    reasons = []
    if not value:
        return ["empty_response"]
    ratio = len(value) / max(1, len(original or ""))
    if ratio < 0.55 or ratio > 2.5: reasons.append("length_ratio_out_of_bounds")
    if "\n" not in value or not value.split("\n", 1)[1].strip(): reasons.append("missing_title_body_separator")
    lowered = value.casefold()
    if any(marker in lowered for marker in ("karakter-nyilvántartás", "karakter-nyilvantartas", "szereplőlista", "karakterlista")): reasons.append("character_registry_leak")
    if "```" in value or value.lstrip().startswith("#") or "\n---" in value: reasons.append("format_guard_rejected")
    body = value.split("\n", 1)[-1].strip()
    if len(body.split()) < 15: reasons.append("body_too_short")
    if body and body[-1:] not in ".!?\"'”»…": reasons.append("missing_sentence_ending")
    if body.lower().startswith(("íme a javított", "javított mese:", "itt a javított")): reasons.append("editorial_wrapper_text")
    missing = []
    for character in scenario.get("characters", []):
        name = str(character.get("name", "")).strip()
        if not name: continue
        folded = value.casefold()
        stem = (name[:-1] + {"a": "á", "e": "é"}[name[-1:]]) if name.casefold().endswith(("a", "e")) else ""
        if name.casefold() not in folded and not (stem and stem.casefold() in folded): missing.append(name)
    if missing: reasons.append("required_character_name_missing:" + ",".join(missing))
    return reasons


def llm_evaluate(text, scenario, model, provider="gemini"):
    """Independent evaluator. Runs only when explicitly configured by the CLI."""
    import urllib.request
    configured_models = {app.STORY_MODEL, getattr(app, "STORY_PROOFREADER_MODEL", app.STORY_MODEL),
                         getattr(app, "STORY_AUDITOR_MODEL", app.STORY_MODEL)}
    if provider == "gemini":
        if not app.GEMINI_API_KEY:
            return {"error": "No configured Gemini API key; linguistic categories remain unscored."}
        configured_models.add(app.GEMINI_MODEL)
    if model in configured_models:
            return {"error": "Evaluator model must differ from configured writer, proofreader, and auditor models."}
    prompt = ("You are an independent Hungarian children's literature evaluator. Score 0-100: grammar_spelling, idiom, "
              "semantic_coherence, narrative_coherence, character_consistency, character_introduction, narrative_continuity, age_appropriateness. "
              "Character introduction checks whether every character is naturally identified and situated before first acting/speaking, has a meaningful role, and is not an arbitrary extra. "
              "Narrative continuity checks identity, relationships, attributes, locations, transitions, chronology and causal links across the complete story. Return exact problematic "
              "sentences, severity (severe/major/minor), and concise English explanations. Check Hungarian spelling, inflection, "
              "agreement, punctuation, collocations, natural dialogue, causality, spatial/time continuity, character identity, "
              "age and scenario fidelity. Do not rewrite. Return strictly one JSON object with exactly these keys and integer scores from 0 to 100: "
              "{\"scores\":{\"grammar_spelling\":0,\"idiom\":0,\"semantic_coherence\":0,\"narrative_coherence\":0,\"character_consistency\":0,\"character_introduction\":0,\"narrative_continuity\":0,\"age_appropriateness\":0},"
              "\"findings\":[{\"sentence\":\"exact sentence\",\"severity\":\"major\",\"explanation\":\"brief reason\"}]}. Include every score key; use an empty findings array when no defects are found.\nScenario: "
              + json.dumps(scenario, ensure_ascii=False) + "\nStory:\n" + text)
    started = time.monotonic()
    try:
        if provider == "gemini":
            payload = {"systemInstruction": {"parts": [{"text": "Independent evaluator; do not rewrite. Return rubric-based JSON only."}]},
                       "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                       "generationConfig": {"temperature": 0, "responseMimeType": "application/json", "maxOutputTokens": 1800}}
            request = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={app.GEMINI_API_KEY}",
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(request, timeout=app.GEMINI_TIMEOUT_SECONDS) as response:
                data = json.loads(response.read().decode("utf-8"))
            body = "".join(x.get("text", "") for x in data.get("candidates", [{}])[0].get("content", {}).get("parts", []))
            usage = data.get("usageMetadata")
        else:
            payload = {"model": model, "messages": [
                {"role": "system", "content": "Independent Hungarian children's literature evaluator. Do not rewrite. Return rubric-based JSON only."},
                {"role": "user", "content": prompt}], "stream": False, "think": False, "format": "json",
                "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 1800}}
            request = urllib.request.Request(app.OLLAMA_URL + "/api/chat", data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(request, timeout=480) as response:
                data = json.loads(response.read().decode("utf-8"))
            if data.get("done_reason") != "stop":
                raise ValueError("Evaluator response was incomplete")
            body = data.get("message", {}).get("content", "")
            usage = {"prompt_tokens": data.get("prompt_eval_count"), "completion_tokens": data.get("eval_count")}
        result = json.loads(body)
        return {"provider": provider, "model": model, "prompt_version": digest("independent-hu-evaluator-v1"),
                "duration_seconds": round(time.monotonic() - started, 3), "token_usage": usage,
                "scores": result.get("scores", {}), "findings": result.get("findings", [])}
    except Exception as exc:
        return {"provider": provider, "model": model, "duration_seconds": round(time.monotonic() - started, 3), "error": safe_error(exc)}


def report(results, path, run_id):
    completed = [r for r in results if r["stages"]["backend_final"]]
    source_runs = sorted({source for r in results for source in r.get("source_run_ids", [])})
    length_counts = Counter((r.get("scenario_input") or {}).get("length", "unknown") for r in results)
    llm_runs = [r.get("evaluation", {}).get("llm_stages", {}) for r in results]
    categories = sorted({key for row in llm_runs for evaluation in row.values() for key in evaluation.get("scores", {})})
    severe_count = sum(1 for r in results for f in (r.get("evaluation", {}).get("deterministic", {}).get("findings", []) + [f for evaluation in r.get("evaluation", {}).get("llm_stages", {}).values() for f in evaluation.get("findings", [])]) if f.get("severity") == "severe")
    lines = ["# STE Hungarian Story Quality Benchmark", "", f"Run: `{run_id}` · {datetime.now(timezone.utc).isoformat()}",
             "", f"Scenarios: {len(results)} · completed: {len(completed)} · failures: {len(results)-len(completed)} · severe findings: {severe_count}",
             "", f"Total pipeline time: {sum(r['duration_seconds'] for r in results):.1f}s · average: {sum(r['duration_seconds'] for r in results)/max(1,len(results)):.1f}s per scenario",
             "", f"Scenario lengths: {dict(length_counts)} · source executions: {', '.join(source_runs) or 'single run'}",
             "", "## Configuration", "", "| Scenario | Writer | Writer prompt | Proofreader | Proofreader prompt | Auditor | Auditor prompt |", "|---|---|---|---|---|---|---|"]
    for r in results:
        c = r["configuration"]
        lines.append(f"| {r['scenario_id']} | {c.get('writer_provider')}/{c.get('writer_model')} | `{c.get('writer_prompt_version')}` | {c.get('proofreader_provider')}/{c.get('proofreader_model')} | `{c.get('proofreader_prompt_version')}` | {c.get('auditor_provider')}/{c.get('auditor_model')} | `{c.get('auditor_prompt_version')}` |")
    evaluators = sorted({f"{evaluation.get('provider')}/{evaluation.get('model')}" for row in llm_runs for evaluation in row.values() if evaluation.get("provider")})
    evaluator_note = ("Independent evaluator: " + ", ".join(evaluators) + ". Scores are model-assisted and remain uncalibrated until reviewed against Hungarian-speaking human scores." if evaluators else "No independent evaluator was run; linguistic/semantic scores remain unscored. Manual spot findings are qualitative and uncalibrated.")
    lines += ["", "> " + evaluator_note,
             "", "> Deterministic checks cover structure, missing names, repetition, truncation and stage transport. Linguistic and semantic scores are intentionally unscored until an independent evaluator is configured and calibrated against human-reviewed Hungarian stories.",
             "", "## Overall linguistic scores", "", "| Category | Writer | Proofreader | Change | Backend final |", "|---|---:|---:|---:|---:|"]
    for category in categories:
        averages = {}
        for stage_name in ("writer", "proofreader", "backend_final"):
            values = [row.get(stage_name, {}).get("scores", {}).get(category) for row in llm_runs]
            values = [value for value in values if isinstance(value, (int, float))]
            averages[stage_name] = sum(values) / len(values) if values else None
        fmt = lambda value: f"{value:.1f}" if value is not None else "unscored"
        change = averages["proofreader"] - averages["writer"] if averages["proofreader"] is not None and averages["writer"] is not None else None
        lines.append(f"| {category} | {fmt(averages['writer'])} | {fmt(averages['proofreader'])} | {change:+.1f} | {fmt(averages['backend_final'])} |" if change is not None else f"| {category} | {fmt(averages['writer'])} | {fmt(averages['proofreader'])} | unscored | {fmt(averages['backend_final'])} |")
    if not categories:
        lines.append("| Linguistic and semantic categories | unscored | unscored | unscored | unscored |")
    lines += ["", "## Scenario results", "", "| Scenario | Kind | Final words | Writer→proofreader | Proofreader→backend | Proofreader | Auditor | Backend/UI | Findings | Duration | Tokens in/out |", "|---|---|---:|---|---|---|---|---|---:|---:|---:|"]
    for r in results:
        st = r["stages"]
        scenario_meta = r.get("scenario_input") or next((s for s in SCENARIOS if s["id"] == r["scenario_id"]), {})
        ev = r.get("evaluation", {}).get("deterministic") or evaluate(st["backend_final"], scenario_meta)
        delta = stage_delta(st["writer"], st["backend_final"])
        writer_proof_delta = stage_delta(st["writer"], st["proofreader"])
        proof_delta = stage_delta(st["proofreader"], st["backend_final"])
        proofreader_called = any(call["stage"] == "proofreader" for call in r["stage_calls"])
        proofreader_structurally_valid = any(call["stage"] == "auditor" for call in r["stage_calls"])
        proofreader_accepted = bool(st["proofreader"] and st["backend_final"] and normalize_story_text(st["proofreader"]) == normalize_story_text(st["backend_final"]))
        guard_attempts = [{"call_index": index + 1, "reasons": proofreader_guard_diagnostics(call.get("raw_output"), st["writer"], scenario_meta)}
                          for index, call in enumerate(c for c in r["stage_calls"] if c["stage"] == "proofreader")]
        guard_reasons = sorted({reason for attempt in guard_attempts for reason in attempt["reasons"]})
        proofreading_bypass = bool(not proofreader_called and st["writer"] and st["backend_final"] and normalize_story_text(st["writer"]) == normalize_story_text(st["backend_final"]))
        proofreading_no_change = bool(proofreader_accepted and st["writer"] and normalize_story_text(st["writer"]) == normalize_story_text(st["backend_final"]))
        frontend_equal = (st["backend_final"] == st["frontend_displayed"]) if st["backend_final"] is not None else None
        r["comparison"] = {"writer_to_proofreader": writer_proof_delta, "writer_to_final": delta, "proofreader_to_backend": proof_delta,
                           "proofreader_called": proofreader_called, "proofreader_structurally_valid": proofreader_structurally_valid,
                           "proofreader_accepted": proofreader_accepted,
                           "proofreader_guard_rejection_reasons": guard_reasons,
                           "proofreader_guard_attempts": guard_attempts,
                           "proofreading_bypass": proofreading_bypass, "proofreading_no_change": proofreading_no_change,
                           "backend_frontend_equal": frontend_equal,
                           "backend_frontend_diff": None if frontend_equal is not False else "Unexpected frontend transform"}
        final_words = ev.get("deterministic", {}).get("word_count", 0)
        ui_result = "N/A" if r["comparison"]["backend_frontend_equal"] is None else ("match" if r["comparison"]["backend_frontend_equal"] else "DIFF")
        audit_status = "PASS" if quality_audit_passed(st["auditor"]) else ("REVISE" if st["auditor"] else "MISSING")
        proof_status = ("accepted" if r["comparison"]["proofreader_accepted"] else
                        "structure passed" if r["comparison"]["proofreader_structurally_valid"] else
                        "called/rejected" if r["comparison"]["proofreader_called"] else "MISSING")
        writer_proof_status = "N/A" if not writer_proof_delta else ("changed" if writer_proof_delta["changed"] else "unchanged")
        proof_backend_status = "N/A" if not proof_delta else ("changed" if proof_delta["changed"] else "unchanged")
        usage = [call.get("token_usage") or {} for call in r["stage_calls"]]
        input_tokens = sum((u.get("prompt_tokens") or u.get("promptTokenCount") or 0) for u in usage)
        output_tokens = sum((u.get("completion_tokens") or u.get("candidatesTokenCount") or 0) for u in usage)
        lines.append(f"| {r['scenario_id']} | {r['scenario_kind']} | {final_words} | {writer_proof_status} | {proof_backend_status} | {proof_status} | {audit_status} | {ui_result} | {len(ev['findings'])} | {r['duration_seconds']:.1f}s | {input_tokens}/{output_tokens} |")
    lines += ["", "## Pipeline findings", ""]
    for r in results:
        st = r["stages"]
        delta = r.get("comparison", {}).get("writer_to_final") or stage_delta(st["writer"], st["backend_final"])
        flags = []
        comparison = r.get("comparison", {})
        if not comparison.get("proofreader_called"): flags.append("proofreading was bypassed or not reached")
        elif comparison.get("proofreader_structurally_valid") and not comparison.get("proofreader_accepted"):
            flags.append("proofreader passed structural validation, but the quality audit withheld the final")
        elif not comparison.get("proofreader_accepted"): flags.append("proofreader output was rejected before final response")
        if comparison.get("proofreader_guard_rejection_reasons"): flags.append("proofreader guard: " + ", ".join(comparison["proofreader_guard_rejection_reasons"]))
        if st["auditor"] and not quality_audit_passed(st["auditor"]): flags.append("quality auditor did not pass; final withheld")
        elif st["backend_final"] and not st["auditor"]: flags.append("quality auditor was not called")
        if comparison.get("proofreading_bypass"): flags.append("original writer output returned without proofreading")
        if comparison.get("proofreading_no_change"): flags.append("proofreader accepted output unchanged; no quality improvement")
        if st["backend_final"] != st["frontend_displayed"]: flags.append("frontend/backend mismatch")
        if r["error"]: flags.append("generation error: " + r["error"]["type"])
        if flags: lines.append(f"- **{r['scenario_id']}**: " + "; ".join(flags))
        for f in r.get("evaluation", {}).get("deterministic", {}).get("findings", []):
            lines.append(f"- **{r['scenario_id']} / {f['severity']} / {f['category']}**: {f['message']}")
        for stage_name, checks in r.get("evaluation", {}).get("deterministic_stages", {}).items():
            for f in checks.get("findings", []):
                lines.append(f"- **{r['scenario_id']} / {stage_name} / {f['severity']} / {f['category']}**: {f['message']}")
        writer_missing = r.get("evaluation", {}).get("deterministic_stages", {}).get("writer", {}).get("deterministic", {}).get("missing_names", [])
        proof_missing = r.get("evaluation", {}).get("deterministic_stages", {}).get("proofreader", {}).get("deterministic", {}).get("missing_names", [])
        if writer_missing or proof_missing:
            lines.append(f"- **{r['scenario_id']} / character names**: writer missing [{', '.join(writer_missing)}]; proofreader missing [{', '.join(proof_missing)}].")
        for f in r.get("manual_findings", []):
            lines.append(f"- **{r['scenario_id']} / {f.get('stage', 'proofreader')} / manual spot review / {f['category']}**: “{f['sentence']}” — {f['explanation']}")
        for stage_name, evaluation in r.get("evaluation", {}).get("llm_stages", {}).items():
            for f in evaluation.get("findings", []):
                lines.append(f"- **{r['scenario_id']} / {stage_name} / {f.get('severity', 'review')} / independent evaluation**: {f.get('sentence', '')} — {f.get('explanation', f.get('message', ''))}")
    lines += ["", "## Before and after", ""]
    for r in results:
        lines += [f"### {r['scenario_id']}", "", "**Writer**", "", "```text", r["stages"]["writer"] or "(missing)", "```", "", "**Proofreader**", "", "```text", r["stages"]["proofreader"] or "(missing)", "```", "", "**Quality audit**", "", "```text", r["stages"]["auditor"] or "(not run)", "```", "", "**Backend final / frontend displayed**", "", "```text", r["stages"]["backend_final"] or "(missing)", "```", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


SCENARIOS = []


def main():
    global SCENARIOS
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--scenario", action="append", help="Scenario ID; repeat flag to select several")
    parser.add_argument("--evaluator-model", help="Independent Gemini model ID; must differ from writer")
    parser.add_argument("--evaluator-provider", choices=("gemini", "ollama"), default="gemini", help="Independent evaluator provider (local Ollama or Gemini)")
    parser.add_argument("--output-dir", type=Path, default=HERE / "results")
    args = parser.parse_args()
    all_scenarios = json.loads((HERE / "scenarios.json").read_text(encoding="utf-8"))
    SCENARIOS = [s for s in all_scenarios if not args.scenario or s["id"] in args.scenario]
    if not SCENARIOS: parser.error("No matching scenarios")
    if args.batch_size < 1 or args.repeat < 1: parser.error("batch size and repeat must be positive")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    started_at = datetime.now(timezone.utc)
    run_id = started_at.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]
    results = []
    data_path = args.output_dir / f"{run_id}.json"
    report_path = args.output_dir / f"{run_id}.md"

    def save_artifacts(status):
        payload = {"run_id": run_id, "created_at": started_at.isoformat(), "updated_at": datetime.now(timezone.utc).isoformat(),
                   "status": status, "results": results,
                   "privacy": {"credentials_saved": False, "storage": "local development artifacts"}}
        temporary_json = Path(str(data_path) + ".tmp")
        temporary_report = Path(str(report_path) + ".tmp")
        report(results, temporary_report, run_id)
        temporary_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary_report.replace(report_path)
        temporary_json.replace(data_path)
    # Batch size limits parallelism in future extensions; sequential calls respect free-tier quotas.
    try:
        for cycle in range(args.repeat):
            for start in range(0, len(SCENARIOS), args.batch_size):
                for scenario in SCENARIOS[start:start + args.batch_size]:
                    print(f"[{cycle+1}/{args.repeat}] {scenario['id']}", flush=True)
                    result = capture_pipeline(scenario)
                    result["evaluation"] = {"deterministic": evaluate(result["stages"]["backend_final"], scenario),
                        "deterministic_stages": {key: evaluate(result["stages"][key], scenario) for key in ("writer", "proofreader")}}
                    if args.evaluator_model:
                        result["evaluation"]["llm_stages"] = {}
                        for stage_name in ("writer", "proofreader", "backend_final"):
                            stage_text = result["stages"][stage_name]
                            if stage_text:
                                result["evaluation"]["llm_stages"][stage_name] = llm_evaluate(stage_text, scenario, args.evaluator_model, args.evaluator_provider)
                    results.append(result)
                    save_artifacts("in_progress")
                    print(f"SCENARIO {scenario['id']} checkpoint saved ({result['duration_seconds']:.1f}s)", flush=True)
    except KeyboardInterrupt:
        save_artifacts("interrupted")
        print(f"Interrupted run checkpoint saved.\nJSON: {data_path}\nReport: {report_path}", flush=True)
        return
    save_artifacts("completed")
    print(f"JSON: {data_path}\nReport: {report_path}", flush=True)


if __name__ == "__main__": main()
