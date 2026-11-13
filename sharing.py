import json, os, threading, time
from pathlib import Path
from collections import deque
from starlette.responses import HTMLResponse, JSONResponse, FileResponse

ROOT = Path(__file__).resolve().parent
STATE_FILE = ROOT / "data" / "sharing.json"
EVENTS = deque(maxlen=100)
LOCK = threading.RLock()
TUNNEL = {"process": None, "url": "", "error": "", "started": False}
_last_attempt = {}
_rate_windows = {}

def allow_rate(ip, action, limit=5, window_seconds=3600):
    now = time.time()
    key = (ip or "unknown", action)
    with LOCK:
        recent = [stamp for stamp in _rate_windows.get(key, []) if now - stamp < window_seconds]
        if len(recent) >= limit:
            _rate_windows[key] = recent
            return False
        recent.append(now)
        _rate_windows[key] = recent
        return True

def read_state():
    with LOCK:
        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            return {"enabled": bool(data.get("enabled", False))}
        except Exception:
            return {"enabled": False}

def write_state(enabled):
    with LOCK:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps({"enabled": bool(enabled)}, indent=2), encoding="utf-8")
        return read_state()

def record_attempt(ip, path):
    now = time.time()
    key = (ip, path)
    with LOCK:
        if now - _last_attempt.get(key, 0) < 3:
            return
        _last_attempt[key] = now
        EVENTS.appendleft({"time": now, "ip": ip or "unknown", "path": path[:120]})

def get_events():
    with LOCK:
        return list(EVENTS)[:30]

def set_tunnel_status(url=None, error=None, process=None):
    with LOCK:
        if url is not None: TUNNEL["url"] = url
        if error is not None: TUNNEL["error"] = error
        if process is not None: TUNNEL["process"] = process

def tunnel_status():
    with LOCK:
        p = TUNNEL.get("process")
        running = bool(p and p.poll() is None)
        return {"running": running, "url": TUNNEL.get("url", ""), "error": TUNNEL.get("error", "")}

def start_tunnel(executable):
    with LOCK:
        p = TUNNEL.get("process")
        if p and p.poll() is None:
            return
        TUNNEL["url"] = ""
        TUNNEL["error"] = ""
        config = ROOT / "data" / "quick-tunnel.yml"
        config.parent.mkdir(parents=True, exist_ok=True)
        # An empty config prevents ~/.cloudflared/config.yml ingress rules from
        # catching the randomized trycloudflare.com hostname and returning 404.
        config.write_text("{}\n", encoding="utf-8")
        log = (ROOT / "data" / "cloudflared.log").open("w", encoding="utf-8")
        try:
            p = __import__("subprocess").Popen(
                [str(executable), "--config", str(config), "tunnel", "--protocol", "http2", "--url", "http://127.0.0.1:8787", "--no-autoupdate"],
                cwd=str(ROOT), stdout=log, stderr=log, stdin=__import__("subprocess").DEVNULL,
                creationflags=getattr(__import__("subprocess"), "CREATE_NO_WINDOW", 0)
            )
            TUNNEL["process"] = p
            TUNNEL["started"] = True
        except Exception as exc:
            TUNNEL["error"] = str(exc)
        finally:
            log.close()

async def cloudflare_gate(request, call_next):
    # Cloudflare Tunnel supplies CF-Connecting-IP; ordinary LAN requests do not.
    external = bool(request.headers.get("cf-connecting-ip"))
    path = request.url.path
    if external:
        allowed = path in ("/", "/guest", "/guest/characters", "/public-api/characters", "/public-api/status", "/public-api/story", "/public-api/audio-cache/check", "/public-api/generate", "/public-api/auth/register", "/public-api/auth/login", "/public-api/auth/logout", "/public-api/auth/verify-email", "/public-api/auth/forgot-password", "/public-api/auth/reset-password", "/public-api/account/email", "/public-api/account/email/resend", "/public-api/me", "/public-api/voice", "/public-api/stories") or path.startswith("/public-api/audio/") or path.startswith("/public-api/audio-download/") or path.startswith("/public-api/stories/") or path.startswith("/public-api/characters/")
        if not allowed:
            record_attempt(request.headers.get("cf-connecting-ip"), path)
            return JSONResponse({"detail": "Not found"}, status_code=404)
        if not read_state()["enabled"]:
            record_attempt(request.headers.get("cf-connecting-ip"), path)
            if path == "/guest":
                html = (ROOT / "static" / "guest.html").read_text(encoding="utf-8")
                html = html.replace("%%SHARE_DISABLED%%", "true")
                return HTMLResponse(html, status_code=503)
            return JSONResponse({"detail": "A külső megosztás jelenleg ki van kapcsolva."}, status_code=503)
    return await call_next(request)
