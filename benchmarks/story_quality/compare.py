"""Compare two local benchmark JSON runs by scenario, config and stage output."""
import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("before", type=Path)
parser.add_argument("after", type=Path)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
left = {x["scenario_id"]: x for x in json.loads(args.before.read_text(encoding="utf-8"))["results"]}
right = {x["scenario_id"]: x for x in json.loads(args.after.read_text(encoding="utf-8"))["results"]}
lines = ["# STE benchmark run comparison", "", f"Before: `{args.before.name}` · after: `{args.after.name}`", "",
         "| Scenario | Writer config | Proofreader config | Draft→final chars | Final changed | Frontend/backend |", "|---|---|---|---:|---|---|"]
for sid in sorted(left.keys() | right.keys()):
    a, b = left.get(sid), right.get(sid)
    if not a or not b:
        lines.append(f"| {sid} | missing run | missing run | — | — | — |")
        continue
    ca, cb = a["configuration"], b["configuration"]
    config = f"{ca.get('writer_provider')}/{ca.get('writer_model')} → {cb.get('writer_provider')}/{cb.get('writer_model')}"
    proof = f"{ca.get('proofreader_provider')}/{ca.get('proofreader_model')} → {cb.get('proofreader_provider')}/{cb.get('proofreader_model')}"
    before, after = a["stages"].get("backend_final") or "", b["stages"].get("backend_final") or ""
    delta = len(after) - len(before)
    equal_ui = b["stages"].get("backend_final") == b["stages"].get("frontend_displayed")
    lines.append(f"| {sid} | {config} | {proof} | {delta:+} | {'yes' if before != after else 'no'} | {'match' if equal_ui else 'DIFF'} |")
    lines += ["", f"## {sid} after", "", "```text", after or "(missing)", "```", ""]
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text("\n".join(lines), encoding="utf-8")
print(args.output)
