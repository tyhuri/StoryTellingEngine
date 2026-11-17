"""Loopback-only runner and viewer for local StoryTellingEngine benchmark artifacts."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
APP_ROOT = HERE.parents[1]
RESULTS = HERE / "results"
PAGE = HERE / "ui.html"
RUN_ID = re.compile(r"^[A-Za-z0-9_-]{1,100}$")
SCENARIOS = json.loads((HERE / "scenarios.json").read_text(encoding="utf-8"))
SCENARIO_IDS = {item["id"] for item in SCENARIOS}
STATE_LOCK = threading.Lock()
STATE = {"status": "idle", "run_id": None, "selected": [], "repeat": 1, "total": 0,
         "started": 0, "completed": 0, "current": None, "stage": None, "message": "Ready",
         "started_at": None, "finished_at": None, "exit_code": None, "recent": [], "pid": None}
PROCESS: subprocess.Popen | None = None


def safe_state() -> dict:
    with STATE_LOCK:
        result = dict(STATE)
        result["recent"] = list(STATE["recent"])
        return result


def append_recent(line: str) -> None:
    # Runner output is intentionally limited to scenario/stage progress and artifact paths.
    with STATE_LOCK:
        STATE["recent"].append(line[:220])
        STATE["recent"] = STATE["recent"][-30:]


def consume_process(process: subprocess.Popen) -> None:
    global PROCESS
    try:
        assert process.stdout is not None
        for raw_line in process.stdout:
            line = raw_line.strip()
            if not line:
                continue
            append_recent(line)
            match = re.match(r"^\[(\d+)/(\d+)\]\s+(.+)$", line)
            stage = re.match(r"^STAGE\s+(\S+)\s+(\S+)\s+(started|finished)(?:\s+\(([^)]+)\))?$", line)
            scenario_done = re.match(r"^SCENARIO\s+(\S+)\s+finished", line)
            report = re.match(r"^JSON:\s+(.+\.json)$", line)
            with STATE_LOCK:
                if match:
                    cycle, repeat, scenario = match.groups()
                    STATE["current"] = scenario
                    STATE["stage"] = None
                    STATE["started"] = min(STATE["total"], STATE["started"] + 1)
                    STATE["message"] = f"Starting {scenario} (repeat {cycle}/{repeat})"
                elif stage:
                    scenario, stage_name, action, duration = stage.groups()
                    STATE["current"] = scenario
                    STATE["stage"] = stage_name
                    if action == "finished":
                        STATE["message"] = f"{scenario}: {stage_name} finished in {duration}"
                    else:
                        STATE["message"] = f"{scenario}: {stage_name} running"
                elif scenario_done:
                    STATE["completed"] = min(STATE["total"], STATE["completed"] + 1)
                    STATE["message"] = f"{scenario_done.group(1)} complete ({STATE['completed']}/{STATE['total']})"
                elif report:
                    STATE["run_id"] = Path(report.group(1)).stem
                    STATE["message"] = "Run complete; loading results"
        code = process.wait()
        with STATE_LOCK:
            STATE["exit_code"] = code
            STATE["status"] = "cancelled" if STATE["status"] == "cancelling" else ("completed" if code == 0 else "failed")
            STATE["finished_at"] = time.time()
            STATE["stage"] = None
            STATE["message"] = "Benchmark cancelled" if STATE["status"] == "cancelled" else ("Benchmark complete" if code == 0 else f"Benchmark exited with code {code}")
            STATE["current"] = None
    except Exception as exc:
        with STATE_LOCK:
            STATE["status"] = "failed"
            STATE["finished_at"] = time.time()
            STATE["message"] = f"Runner monitor error: {type(exc).__name__}"
    finally:
        with STATE_LOCK:
            PROCESS = None


class Handler(BaseHTTPRequestHandler):
    server_version = "StoryTellingEngine-Benchmark-UI/1.1"

    def respond(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def json_response(self, value, status: int = 200) -> None:
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.respond(status, body, "application/json; charset=utf-8")

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/":
            self.respond(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            return
        if path == "/api/scenarios":
            self.json_response([{k: row.get(k) for k in ("id", "kind", "age", "length", "theme")} for row in SCENARIOS])
            return
        if path == "/api/progress":
            self.json_response(safe_state())
            return
        if path == "/api/runs":
            runs = []
            for file in sorted(RESULTS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
                try:
                    data = json.loads(file.read_text(encoding="utf-8"))
                    rows = data.get("results", [])
                    runs.append({"id": file.stem, "created_at": data.get("created_at"), "scenarios": len(rows),
                                 "completed": sum(bool((row.get("stages") or {}).get("backend_final")) for row in rows)})
                except (OSError, json.JSONDecodeError):
                    continue
            self.json_response(runs)
            return
        if path.startswith("/api/run/"):
            run_id = path.removeprefix("/api/run/")
            if not RUN_ID.fullmatch(run_id):
                self.json_response({"error": "invalid run id"}, 400)
                return
            file = (RESULTS / f"{run_id}.json").resolve()
            if file.parent != RESULTS.resolve() or not file.is_file():
                self.json_response({"error": "run not found"}, 404)
                return
            try:
                self.json_response(json.loads(file.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                self.json_response({"error": "could not read run"}, 500)
            return
        self.respond(404, b"not found", "text/plain; charset=utf-8")

    def do_POST(self) -> None:  # noqa: N802
        global PROCESS
        # Require same-origin JSON to avoid cross-site form submissions to this local service.
        host = self.headers.get("Host", "")
        if not host.startswith(("127.0.0.1:", "localhost:")):
            self.json_response({"error": "loopback host required"}, 403)
            return
        origin = self.headers.get("Origin")
        if origin and not origin.endswith("//" + host):
            self.json_response({"error": "same-origin request required"}, 403)
            return
        if self.headers.get_content_type() != "application/json":
            self.json_response({"error": "application/json required"}, 415)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > 12000:
                raise ValueError("invalid request size")
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            self.json_response({"error": "invalid JSON request"}, 400)
            return
        path = urlparse(self.path).path
        if path == "/api/cancel":
            with STATE_LOCK:
                proc = PROCESS
                if proc is None or proc.poll() is not None:
                    self.json_response({"error": "no active benchmark"}, 409)
                    return
                proc.terminate()
                STATE["status"] = "cancelling"
                STATE["message"] = "Stopping after the current operation is interrupted"
            self.json_response({"ok": True})
            return
        if path != "/api/start":
            self.json_response({"error": "not found"}, 404)
            return
        selected = body.get("scenarios")
        if not isinstance(selected, list) or not selected or any(x not in SCENARIO_IDS for x in selected):
            self.json_response({"error": "select one or more known scenarios"}, 400)
            return
        selected = list(dict.fromkeys(selected))
        try:
            repeat = int(body.get("repeat", 1))
        except (TypeError, ValueError):
            repeat = 0
        if repeat < 1 or repeat > 3:
            self.json_response({"error": "repeat must be between 1 and 3 to limit local free-tier usage"}, 400)
            return
        with STATE_LOCK:
            if PROCESS is not None and PROCESS.poll() is None:
                self.json_response({"error": "a benchmark is already running"}, 409)
                return
            RESULTS.mkdir(parents=True, exist_ok=True)
            command = [sys.executable, "-u", str(HERE / "run.py"), "--batch-size", "1", "--repeat", str(repeat)]
            for scenario_id in selected:
                command.extend(["--scenario", scenario_id])
            PROCESS = subprocess.Popen(command, cwd=APP_ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                       text=True, encoding="utf-8", errors="replace", bufsize=1)
            STATE.update({"status": "running", "run_id": None, "selected": selected, "repeat": repeat,
                          "total": len(selected) * repeat, "started": 0, "completed": 0, "current": None,
                          "stage": None, "message": "Benchmark process started", "started_at": time.time(),
                          "finished_at": None, "exit_code": None, "recent": [], "pid": PROCESS.pid})
            threading.Thread(target=consume_process, args=(PROCESS,), daemon=True).start()
            pid = PROCESS.pid
        self.json_response({"ok": True, "pid": pid, "total": len(selected) * repeat})

    def log_message(self, fmt: str, *args) -> None:
        return


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", choices=["127.0.0.1", "localhost"],
                        help="Loopback only; remote binding is intentionally disabled")
    parser.add_argument("--port", type=int, default=8791)
    args = parser.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"StoryTellingEngine benchmark UI: http://127.0.0.1:{args.port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
