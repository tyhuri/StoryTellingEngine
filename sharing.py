import json, os, threading, time, ipaddress
from pathlib import Path
from collections import deque
from starlette.responses import HTMLResponse, JSONResponse, FileResponse

ROOT = Path(__file__).resolve().parent
DATA_ROOT = Path(os.environ.get("STE_DATA_DIR", str(ROOT / "data"))).resolve()
STATE_FILE = DATA_ROOT / "sharing.json"
EVENTS = deque(maxlen=100)
LOCK = threading.RLock()
TUNNEL = {"process": None, "url": "", "error": "", "started": False}
_last_attempt = {}
_rate_windows = {}
_rate_window_seconds = {}
_rate_last_prune = 0.0

def _is_loopback_peer(peer):
    """Recognize loopback peers, including IPv4-mapped IPv6 socket addresses."""
    try:
        address = ipaddress.ip_address(str(peer or ""))
        if getattr(address, "ipv4_mapped", None):
            address = address.ipv4_mapped
        return address.is_loopback
    except ValueError:
        return False


def client_ip(request):
    """Use Cloudflare's client IP only when the TCP peer is the local tunnel proxy."""
    peer = request.client.host if request.client else ""
    forwarded = request.headers.get("cf-connecting-ip", "").strip()
    if _is_loopback_peer(peer) and forwarded:
        return forwarded[:64]
    return (peer or "unknown")[:64]


def is_cloudflare_request(request):
    """A forwarded header is trusted only from the local cloudflared process."""
    peer = request.client.host if request.client else ""
    return _is_loopback_peer(peer) and bool(request.headers.get("cf-connecting-ip"))


def is_lan_request(request):
    """Allow local and private-network clients, but reject direct public Internet peers."""
    peer = request.client.host if request.client else ""
    try:
        address = ipaddress.ip_address(peer)
        if getattr(address, "ipv4_mapped", None):
            address = address.ipv4_mapped
        return address.is_loopback or address.is_private
    except ValueError:
        return False


def allow_rate(ip, action, limit=5, window_seconds=3600):
    global _rate_last_prune
    now = time.time()
    key = (str(ip or "unknown")[:64], str(action)[:64])
    with LOCK:
        # Periodically remove expired buckets so changing source IPs cannot grow
        # this in-memory limiter without bound.
        if now - _rate_last_prune > 300:
            for old_key, stamps in list(_rate_windows.items()):
                old_window = _rate_window_seconds.get(old_key, window_seconds)
                fresh = [stamp for stamp in stamps if now - stamp < old_window]
                if fresh:
                    _rate_windows[old_key] = fresh
                else:
                    _rate_windows.pop(old_key, None)
                    _rate_window_seconds.pop(old_key, None)
            _rate_last_prune = now
        if key not in _rate_windows and len(_rate_windows) >= 10000:
            oldest = min(_rate_windows, key=lambda item: max(_rate_windows[item], default=0))
            _rate_windows.pop(oldest, None)
            _rate_window_seconds.pop(oldest, None)
        _rate_window_seconds[key] = window_seconds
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
    key = (str(ip or "unknown")[:64], str(path or "")[:120])
    with LOCK:
        if now - _last_attempt.get(key, 0) < 3:
            return
        if len(_last_attempt) >= 10000:
            for old_key, stamp in list(_last_attempt.items()):
                if now - stamp > 3600:
                    _last_attempt.pop(old_key, None)
            if len(_last_attempt) >= 10000:
                oldest = min(_last_attempt, key=_last_attempt.get)
                _last_attempt.pop(oldest, None)
        _last_attempt[key] = now
        EVENTS.appendleft({"time": now, "ip": key[0], "path": key[1]})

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
        # A previous app instance may have left its Quick Tunnel child alive.
        # Replace only Quick Tunnels targeting this app; never touch the named tunnel.
        if os.name == "nt":
            try:
                import subprocess
                cleanup = "$p=Get-CimInstance Win32_Process -Filter \"name='cloudflared.exe'\" | Where-Object { $_.CommandLine -like '*--url*http://127.0.0.1:8787*' }; $p | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
                subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", cleanup],
                               capture_output=True, timeout=8, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except Exception:
                pass
        TUNNEL["url"] = ""
        TUNNEL["error"] = ""
        config = DATA_ROOT / "quick-tunnel.yml"
        config.parent.mkdir(parents=True, exist_ok=True)
        # An empty config prevents ~/.cloudflared/config.yml ingress rules from
        # catching the randomized trycloudflare.com hostname and returning 404.
        config.write_text("{}\n", encoding="utf-8")
        log = (DATA_ROOT / "cloudflared.log").open("w", encoding="utf-8")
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
    external = is_cloudflare_request(request)
    path = request.url.path
    if not external and not is_lan_request(request):
        record_attempt(client_ip(request), path)
        return JSONResponse({"detail": "Nem található."}, status_code=404)
    if external:
        # Development Quick Tunnels exist only as a guest-site fallback. The
        # legacy /api routes and admin dashboard are not guest APIs and have no
        # admin-session enforcement outside production, so never expose them.
        if os.environ.get("STE_ENV", "development").lower() != "production" and (
            path == "/app" or path.startswith("/api/")
            or (path.startswith("/static/") and path.lower().endswith(".html"))
        ):
            record_attempt(client_ip(request), path)
            return JSONResponse({"detail": "Nem található."}, status_code=404)
        allowed = path in ("/", "/guest", "/guest/app", "/guest/story", "/guest/voices", "/guest/library", "/admin-login", "/admin/users", "/users", "/characters", "/public-api/admin/login", "/public-api/admin/logout", "/public-api/admin/me", "/app", "/public-api/health", "/api/share/settings", "/api/share/tunnel", "/api/share/tunnel/restart", "/api/share/events", "/api/status", "/api/recover", "/api/story", "/api/voices", "/api/voices/active", "/api/voice", "/api/voice/sections", "/api/audio-cache/check", "/api/generate", "/api/storage", "/api/characters", "/api/admin/users", "/guest/characters", "/privacy", "/public-api/characters", "/public-api/status", "/public-api/recover", "/public-api/story", "/public-api/audio-cache/check", "/public-api/generate", "/public-api/auth/register", "/public-api/auth/login", "/public-api/auth/logout", "/public-api/auth/verify-email", "/public-api/auth/forgot-password", "/public-api/auth/reset-password", "/public-api/account/email", "/public-api/account/email/resend", "/public-api/me", "/public-api/voice", "/public-api/voice/sections", "/public-api/voices", "/public-api/voices/active", "/public-api/stories") or path.startswith(("/public-api/voices/", "/public-api/audio/")) or path.startswith("/public-api/audio-download/") or path.startswith("/public-api/stories/") or path.startswith("/public-api/characters/")
        if path.startswith(("/api/admin/users/", "/api/characters/", "/api/voices/", "/api/storage/", "/api/audio/", "/api/audio-download/", "/static/")):
            allowed = True
        if not allowed:
            record_attempt(client_ip(request), path)
            return JSONResponse({"detail": "Nem található."}, status_code=404)
        admin_paths = {"/admin-login", "/admin/users", "/users", "/characters", "/app", "/public-api/admin/login", "/public-api/admin/logout", "/public-api/admin/me", "/public-api/health", "/api/status", "/api/recover", "/api/story", "/api/voices", "/api/voices/active", "/api/voice", "/api/voice/sections", "/api/audio-cache/check", "/api/generate", "/api/storage", "/api/characters", "/api/admin/users"}
        if not read_state()["enabled"] and path not in admin_paths and not path.startswith(("/static/", "/api/")):
            record_attempt(client_ip(request), path)
            if path == "/guest":
                html = (ROOT / "static" / "guest.html").read_text(encoding="utf-8")
                html = html.replace("const SHARE_DISABLED=false;", "const SHARE_DISABLED=true;")
                return HTMLResponse(html, status_code=503)
            return JSONResponse({"detail": "A külső megosztás jelenleg ki van kapcsolva."}, status_code=503)
    return await call_next(request)
