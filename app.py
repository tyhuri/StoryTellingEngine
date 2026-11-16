import os, sys, uuid, threading, subprocess, json, urllib.request, urllib.error, hashlib, traceback, gc, time, shutil
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import imageio_ffmpeg
import sharing
import guest_accounts
import email_service
import cloudflare_tunnel

ROOT = Path(__file__).resolve().parent

# Load private local configuration without requiring python-dotenv.
ENV_FILE = ROOT / ".env"
if ENV_FILE.exists():
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            if not os.environ.get(key.strip()):
                os.environ[key.strip()] = value.strip().strip("\\\"").strip("\\'")

# The owner has already accepted the XTTS CPML terms during setup. Keep this
# explicit opt-in available even when the server is launched outside start.ps1.
os.environ.setdefault("COQUI_TOS_AGREED", "1")

# Windows consoles may default to cp1252/cp1250. XTTS and its dependencies can
# emit Hungarian text (including ő/ű) while synthesizing; force safe UTF-8 I/O.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    except (AttributeError, OSError, ValueError):
        pass

DATA = Path(os.environ.get("STE_DATA_DIR", str(ROOT / "data"))).resolve()
DATA.mkdir(parents=True, exist_ok=True)
IS_PRODUCTION = os.environ.get("STE_ENV", "development").lower() == "production"
ADMIN_COOKIE = "ste_admin_session"
GUEST_COOKIE = "ste_guest_session"
# Both the development admin dashboard and the production guest service need
# to observe the same switch. The launch scripts point this at a shared local
# file; isolated/test instances keep their existing per-data-dir default.
MAINTENANCE_FILE = Path(os.environ.get("STE_MAINTENANCE_FILE", str(DATA / "maintenance.json"))).resolve()
VOICE = DATA / "my_voice.wav"
VOICES = DATA / "voices"
BUILTIN_VOICES = ROOT / "static" / "voices"
VOICE_META = VOICES / "profiles.json"
ACTIVE_VOICE = VOICES / "active.json"
VOICES.mkdir(parents=True, exist_ok=True)
OUTPUT = DATA / "output"
OUTPUT.mkdir(parents=True, exist_ok=True)
DATA.mkdir(parents=True, exist_ok=True)
MODEL_NAME = "tts_models/multilingual/multi-dataset/xtts_v2"
torch = None
DEVICE = os.getenv("XTTS_DEVICE", "auto").lower()
STORY_MODEL = os.getenv("STORY_MODEL", "qwen3:8b")
STORY_PROVIDER = os.getenv("STORY_PROVIDER", "gemini").lower()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
tts = None
tts_lock = threading.Lock()
audio_ownership_lock = threading.RLock()
resource_mode = "normal"

app = FastAPI(title="Storytelling Engine - XTTS")
app.middleware("http")(sharing.cloudflare_gate)


def _secure_response(response, path: str):
    """Apply security and cache headers consistently, including early responses."""
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Permissions-Policy", "camera=(self), microphone=(self), geolocation=()")
    if path.startswith(("/api/", "/public-api/")):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
    return response


@app.middleware("http")
async def security_response_headers(request: Request, call_next):
    path = request.url.path
    if _maintenance_enabled() and (
        path == "/guest" or path.startswith("/guest/")
        or (path.startswith("/public-api/") and not path.startswith("/public-api/admin/"))
    ):
        if path.startswith("/public-api/"):
            return _secure_response(JSONResponse(
                {"detail": "A vendégfelület jelenleg karbantartás alatt áll."},
                status_code=503,
                headers={"Retry-After": "1800"},
            ), path)
        return _secure_response(FileResponse(
            ROOT / "static" / "maintenance.html",
            status_code=503,
            headers={"Retry-After": "1800", "Cache-Control": "no-store"},
        ), path)
    if IS_PRODUCTION and request.url.path.startswith("/static/") and request.url.path.lower().endswith(".html") and not _admin_session(request):
        return _secure_response(JSONResponse({"detail": "Nem található."}, status_code=404), path)
    if IS_PRODUCTION and request.url.path.startswith("/api/"):
        if request.url.path == "/api/resource-mode":
            return _secure_response(JSONResponse({"detail": "Nem található."}, status_code=404), path)
        if not _admin_session(request):
            return _secure_response(JSONResponse({"detail": "Adminisztrátori bejelentkezés szükséges."}, status_code=401), path)
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            from urllib.parse import urlsplit
            origin = request.headers.get("origin", "")
            parsed_origin = urlsplit(origin) if origin else None
            expected_host = request.headers.get("host", "").lower()
            if not parsed_origin or parsed_origin.netloc.lower() != expected_host or (sharing.is_cloudflare_request(request) and parsed_origin.scheme != "https"):
                return _secure_response(JSONResponse({"detail": "Érvénytelen kérésforrás."}, status_code=403), path)
    response = await call_next(request)
    return _secure_response(response, path)


app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")

class GenerateRequest(BaseModel):
    text: str = Field(min_length=2, max_length=12000)
    language: str = "hu"
    voice_id: str | None = None
    title: str = "mese"
    guest_id: str | None = None

class AudioCacheRequest(BaseModel):
    text: str = Field(min_length=2, max_length=12000)
    language: str = "hu"
    voice_id: str | None = None
    title: str = "mese"
    guest_id: str | None = None

class StoryRequest(BaseModel):
    theme: str = Field(default="Egy varázslatos erdei kaland", max_length=180)
    aspects: list[str] = Field(default_factory=lambda: ["család", "barátság", "állatok"], max_length=12)
    age: str = "3-5"
    length: str = "short"
    intensity: int = Field(default=2, ge=1, le=5)
    language: str = "hu"
    characters: list[dict] = Field(default_factory=list, max_length=5)

def get_torch():
    global torch
    if torch is None:
        import torch as torch_module
        torch = torch_module
    return torch

def load_tts():
    global tts, DEVICE
    if tts is not None:
        return tts
    from TTS.api import TTS
    requested = os.getenv("XTTS_DEVICE", "auto").lower()
    torch_module = get_torch()
    DEVICE = requested if requested in ("cuda", "cpu") else ("cuda" if torch_module.cuda.is_available() else "cpu")
    if DEVICE == "cuda" and not torch_module.cuda.is_available():
        DEVICE = "cpu"
    try:
        tts = TTS(MODEL_NAME).to(DEVICE)
    except Exception:
        if DEVICE != "cuda":
            raise
        print("CUDA initialisation failed; retrying XTTS on CPU", flush=True)
        DEVICE = "cpu"
        torch_module.cuda.empty_cache()
        tts = TTS(MODEL_NAME).to("cpu")
    print(f"XTTS loaded on demand: {DEVICE}", flush=True)
    return tts

@app.on_event("startup")
def load_model():
    # Keep startup light: the shared LLM can use the GPU until speech synthesis is requested.
    if STORY_PROVIDER not in ("gemini", "ollama"):
        print("Story generation configuration error: STORY_PROVIDER must be 'gemini' or 'ollama'.", flush=True)
    active_story_provider = STORY_PROVIDER if STORY_PROVIDER in ("gemini", "ollama") else "gemini"
    active_story_model = GEMINI_MODEL if active_story_provider == "gemini" else STORY_MODEL
    if active_story_provider == "gemini" and not GEMINI_API_KEY:
        print("Story generation configuration error: GEMINI_API_KEY is required for the Gemini provider.", flush=True)
    print(f"Story Engine ready; XTTS loads on first playback; story provider: {active_story_provider} ({active_story_model})", flush=True)
    cloudflared = ROOT / "bin" / "cloudflared.exe"
    if cloudflared.is_file() and not IS_PRODUCTION:
        def start_quick_tunnel_fallback():
            # Do not create a random temporary hostname when the permanent named
            # tunnel is already healthy. Keep Quick Tunnel only as a real fallback.
            try:
                named = cloudflare_tunnel.status()
                if named.get("running"):
                    print("Cloudflare named tunnel is online; skipping Quick Tunnel fallback", flush=True)
                    return
            except Exception as exc:
                print(f"Cloudflare named tunnel status unavailable: {exc}", flush=True)
            sharing.start_tunnel(cloudflared)
            print("Cloudflare Quick Tunnel fallback starting in background", flush=True)
        threading.Thread(target=start_quick_tunnel_fallback, daemon=True).start()
    else:
        print("Cloudflare sharing unavailable: bin/cloudflared.exe not installed", flush=True)

@app.post("/api/resource-mode")
def set_resource_mode(payload: dict, request: Request):
    """Local-only control endpoint used by Rocky's Resource Manager."""
    global tts, DEVICE, resource_mode
    client = request.client.host if request.client else ""
    if client not in ("127.0.0.1", "::1", "localhost"):
        raise HTTPException(403, "Az erőforrás-kezelő csak helyben érhető el.")
    mode = str(payload.get("mode", "normal")).lower()
    if mode not in ("normal", "gaming", "idle"):
        raise HTTPException(400, "Érvénytelen erőforrás-mód.")
    with tts_lock:
        resource_mode = mode
        if mode != "normal":
            if tts is not None:
                tts = None
                gc.collect()
            if torch is not None and torch.cuda.is_available():
                try:
                    torch.cuda.empty_cache()
                    torch.cuda.ipc_collect()
                except Exception:
                    pass
            if not GEMINI_API_KEY:
                try:
                    unload = json.dumps({"model": STORY_MODEL, "keep_alive": 0}).encode("utf-8")
                    req = urllib.request.Request(OLLAMA_URL + "/api/generate", data=unload,
                        headers={"Content-Type": "application/json"}, method="POST")
                    with urllib.request.urlopen(req, timeout=60) as response:
                        response.read()
                except Exception as exc:
                    print(f"Model unload during {mode} mode: {exc}", flush=True)
        print(f"Resource mode: {mode}; XTTS unloaded={tts is None}", flush=True)
    return {"ok": True, "mode": resource_mode, "tts_loaded": tts is not None}

@app.get("/")
def home(request: Request):
    # The apex domain is the Tyhuri project directory; the dedicated story
    # hostname remains exclusively the public StoryTellingEngine experience.
    hostname = (request.url.hostname or "").lower()
    if hostname in {"tyhuri.hu", "www.tyhuri.hu"}:
        return FileResponse(ROOT / "static" / "landing.html")
    # Production admin is authenticated; public Cloudflare root remains the guest experience.
    if IS_PRODUCTION:
        if sharing.is_cloudflare_request(request):
            return RedirectResponse("/guest", status_code=302)
        if not _admin_session(request):
            return RedirectResponse("/admin-login", status_code=303)
        return FileResponse(ROOT / "static" / "index.html")
    # Public Cloudflare hostnames must never expose the LAN admin dashboard.
    if sharing.is_cloudflare_request(request):
        return RedirectResponse("/guest", status_code=302)
    # Direct LAN access keeps the admin dashboard at the root.
    return FileResponse(ROOT / "static" / "index.html")

@app.get("/app")
def storytelling_app(request: Request):
    if IS_PRODUCTION and not _admin_session(request):
        return RedirectResponse("/admin-login", status_code=303)
    return FileResponse(ROOT / "static" / "index.html")

@app.get("/admin-login")
def admin_login_page():
    return FileResponse(ROOT / "static" / "admin-login.html")

@app.post("/public-api/admin/login")
def production_admin_login(payload: dict, request: Request):
    if not IS_PRODUCTION: raise HTTPException(404, "Nem található.")
    if not sharing.allow_rate(sharing.client_ip(request), "admin_login", limit=5, window_seconds=900):
        raise HTTPException(429, "Túl sok bejelentkezési kísérlet. Próbáld újra később.")
    try: token = guest_accounts.admin_login(str(payload.get("email", "")), str(payload.get("password", "")))
    except ValueError: raise HTTPException(401, "Érvénytelen e-mail-cím vagy jelszó.")
    response = JSONResponse({"ok": True})
    response.set_cookie(ADMIN_COOKIE, token, max_age=8*60*60, httponly=True,
        secure=(request.url.scheme == "https" or sharing.is_cloudflare_request(request)), samesite="lax", path="/")
    return response

@app.post("/public-api/admin/logout")
def production_admin_logout(request: Request):
    guest_accounts.revoke_admin_session(request.cookies.get(ADMIN_COOKIE, ""))
    response = JSONResponse({"ok": True})
    response.delete_cookie(ADMIN_COOKIE, path="/", httponly=True, samesite="lax")
    return response

@app.get("/public-api/admin/me")
def production_admin_me(request: Request):
    admin = _admin_session(request)
    if not admin: raise HTTPException(401, "Adminisztrátori bejelentkezés szükséges.")
    return {"ok": True, "email": admin["email"]}

@app.get("/health")
def health():
    active_story_provider = STORY_PROVIDER if STORY_PROVIDER in ("gemini", "ollama") else "gemini"
    active_story_model = GEMINI_MODEL if active_story_provider == "gemini" else STORY_MODEL
    return {"ok": True, "service": "StoryTellingEngine", "story_provider": active_story_provider,
            "story_model": active_story_model, "speech_model_loaded": tts is not None,
            "resource_mode": resource_mode}

@app.get("/public-api/health")
def public_health():
    # Read-only liveness endpoint for guest pages; never exposes admin diagnostics.
    return {"ok": True, "service": "StoryTellingEngine"}

@app.get("/admin/users")
@app.get("/users")
def admin_users_page(request: Request):
    _local_admin_request(request)
    return FileResponse(ROOT / "static" / "admin-users.html")

@app.get("/characters")
def admin_characters_page(request: Request):
    _local_admin_request(request)
    return FileResponse(ROOT / "static" / "characters.html")

@app.get("/guest")
def guest_home(request: Request):
    # Keep the public landing page separate from the authenticated guest workspace.
    # Password-reset and email-verification links still resolve through the workspace.
    if request.url.query and any(key in request.query_params for key in ("reset", "verify")):
        return RedirectResponse("/guest/app?" + request.url.query, status_code=302)
    return FileResponse(ROOT / "static" / "guest.html")

@app.get("/guest/app")
def guest_workspace():
    return _guest_workspace_html("home")

@app.get("/guest/story")
def guest_story_page():
    return _guest_workspace_html("story")

@app.get("/guest/voices")
def guest_voices_page():
    return _guest_workspace_html("profile")

@app.get("/guest/library")
def guest_library_page():
    return _guest_workspace_html("library")

def _guest_workspace_html(page: str):
    html = (ROOT / "static" / "guest-app.html").read_text(encoding="utf-8")
    return HTMLResponse(html.replace("%%SHARE_DISABLED%%", "false").replace("%%GUEST_PAGE%%", page))

@app.get("/guest/characters")
def guest_characters_page():
    return FileResponse(ROOT / "static" / "guest-characters.html")

@app.get("/privacy")
def privacy_page():
    return FileResponse(ROOT / "static" / "privacy.html")

def _admin_session(request: Request):
    return guest_accounts.admin_for_token(request.cookies.get(ADMIN_COOKIE, ""))

def _local_admin_request(request: Request):
    if IS_PRODUCTION:
        if not _admin_session(request): raise HTTPException(401, "Adminisztrátori bejelentkezés szükséges.")
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin", "")
            from urllib.parse import urlsplit
            parsed_origin = urlsplit(origin) if origin else None
            expected_host = request.headers.get("host", "").lower()
            if not parsed_origin or parsed_origin.netloc.lower() != expected_host or (sharing.is_cloudflare_request(request) and parsed_origin.scheme != "https"):
                raise HTTPException(403, "Érvénytelen kérésforrás.")
        return True
    if sharing.is_cloudflare_request(request) or not sharing.is_lan_request(request):
        raise HTTPException(403, "Az adminisztrációs vezérlők csak a helyi hálózatról érhetők el.")
    return True

def _maintenance_enabled() -> bool:
    try:
        state = json.loads(MAINTENANCE_FILE.read_text(encoding="utf-8"))
        return bool(state.get("enabled", False))
    except (OSError, ValueError, TypeError):
        return False


@app.get("/api/admin/maintenance")
def get_maintenance_settings(request: Request):
    _local_admin_request(request)
    return {"enabled": _maintenance_enabled()}


@app.put("/api/admin/maintenance")
def update_maintenance_settings(payload: dict, request: Request):
    _local_admin_request(request)
    enabled = bool(payload.get("enabled", False))
    MAINTENANCE_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = MAINTENANCE_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps({"enabled": enabled}, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(MAINTENANCE_FILE)
    return {"ok": True, "enabled": enabled}


@app.get("/api/share/settings")
def share_settings(request: Request):
    _local_admin_request(request)
    log_path = DATA / "cloudflared.log"
    log_text = ""
    try:
        log_text = log_path.read_text(encoding="utf-8", errors="replace")[-20000:]
    except Exception:
        pass
    import re
    urls = re.findall(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com", log_text)
    status = sharing.tunnel_status()
    try:
        named = cloudflare_tunnel.status()
    except Exception:
        named = {}
    named_url = ("https://" + named["hostname"]) if named.get("hostname") else ""
    quick_url = (urls[-1] if urls else status["url"]) if status["running"] else ""
    # Prefer the stable named tunnel whenever it is healthy. Use a Quick Tunnel
    # only as a fallback, and never advertise a configured-but-stopped hostname.
    preferred_url = named_url if named.get("running") and named_url else quick_url
    temporary_url = bool(quick_url and preferred_url == quick_url)
    return {"enabled": sharing.read_state()["enabled"],
            "tunnel_running": bool(named.get("running") or status["running"]),
            "url": preferred_url,
            "quick_url": quick_url,
            "temporary_url": temporary_url,
            "error": named.get("error", status["error"]),
            "tunnel_configured": named.get("configured", False),
            "tunnel_state": named.get("state", "UNKNOWN"),
            "tunnel_process_ids": named.get("process_ids", []),
            "tunnel_last_result": named.get("last_result"),
            "tunnel_hostname": named.get("hostname", ""),
            "guest_url": "/guest"}

@app.get("/api/share/tunnel")
def share_tunnel_status(request: Request):
    _local_admin_request(request)
    try:
        return cloudflare_tunnel.status()
    except Exception as exc:
        return {"configured": False, "running": False, "state": "ERROR", "error": str(exc)[:500]}

@app.post("/api/share/tunnel/restart")
def restart_share_tunnel(request: Request):
    _local_admin_request(request)
    try:
        return {"ok": True, **cloudflare_tunnel.restart()}
    except Exception as exc:
        raise HTTPException(500, "A Cloudflare Tunnel újraindítása nem sikerült: " + str(exc)[:500])

@app.post("/api/share/settings")
def update_share_settings(payload: dict, request: Request):
    _local_admin_request(request)
    enabled = bool(payload.get("enabled", False))
    sharing.write_state(enabled)
    return {"ok": True, "enabled": enabled}

@app.get("/api/share/events")
def share_events(request: Request):
    _local_admin_request(request)
    return {"events": sharing.get_events()}

@app.get("/public-api/status")
def public_status():
    return {"ready": True, "enabled": sharing.read_state()["enabled"]}

def _public_error(exc: Exception, fallback: str, status_code: int = 500) -> HTTPException:
    """Log diagnostic details server-side; never expose paths/provider stderr to guests."""
    detail = exc.detail if isinstance(exc, HTTPException) else str(exc)
    print(f"Public operation failed ({type(exc).__name__}): {detail}", flush=True)
    if isinstance(exc, HTTPException) and 400 <= exc.status_code < 500:
        return exc
    code = exc.status_code if isinstance(exc, HTTPException) and 500 <= exc.status_code < 600 else status_code
    return HTTPException(code, fallback)


def _gemini_error_category(exc: Exception) -> tuple[str, str]:
    """Return a safe user message and category without exposing provider diagnostics."""
    status = getattr(exc, "code", None)
    if isinstance(exc, urllib.error.HTTPError):
        status = exc.code
    if status in (401, 403): return "authentication", "A Gemini hitelesítése vagy konfigurációja hibás."
    if status == 429: return "rate_limit", "A Gemini kérési vagy kvótakorlátja elérte a határát. Próbáld később."
    if isinstance(exc, (TimeoutError, urllib.error.URLError)) and (isinstance(exc, TimeoutError) or isinstance(getattr(exc, "reason", None), TimeoutError)):
        return "timeout", "A mesegenerálás időtúllépés miatt nem sikerült. Próbáld újra."
    if isinstance(exc, ValueError): return "invalid_response", "A Gemini nem adott használható mesét. Próbáld újra."
    return "provider_error", "A mesegenerálás szolgáltatói hiba miatt nem sikerült. Próbáld később."


@app.post("/public-api/story")
def public_story(payload: dict, request: Request):
    if not sharing.read_state()["enabled"]:
        raise HTTPException(503, "A külső megosztás jelenleg ki van kapcsolva.")
    ip = sharing.client_ip(request)
    if not sharing.allow_rate(ip, "story", limit=5):
        raise HTTPException(429, "Elérted az óránkénti mesegenerálási korlátot. Próbáld később.")
    uid = guest_user(request)
    allowed = {k: payload[k] for k in ("theme", "aspects", "age", "length", "intensity", "language") if k in payload}
    requested = payload.get("characters", [])
    if not isinstance(requested, list) or len(requested)>5: raise HTTPException(400,"Legfeljebb 5 karakter választható.")
    owned={c["id"]:c for c in guest_accounts.list_characters(uid)}
    try: allowed["characters"]=[owned[str(c)] for c in requested]
    except (KeyError,TypeError): raise HTTPException(403,"A kiválasztott karakter nem a saját fiókodhoz tartozik.")
    try:
        return create_story(StoryRequest(**allowed))
    except Exception as exc:
        raise _public_error(exc, "A mese most nem készíthető el. Próbáld újra később.", 502) from exc

@app.post("/public-api/audio-cache/check")
def public_audio_check(payload: dict, request: Request):
    if not sharing.read_state()["enabled"]:
        raise HTTPException(503, "A külső megosztás jelenleg ki van kapcsolva.")
    uid = guest_user(request)
    if not sharing.allow_rate(sharing.client_ip(request), "audio_cache_check", limit=60):
        raise HTTPException(429, "Túl sok hangellenőrzési kérés. Próbáld újra később.")
    req = AudioCacheRequest(text=payload.get("text", ""), language=payload.get("language", "hu"),
                            title=payload.get("title", "mese"), guest_id=uid)
    result = check_audio_cache(req)
    if result.get("cached"):
        result["audio_url"] = "/public-api/audio/" + result["filename"]
    return result

@app.post("/public-api/generate")
def public_generate(payload: dict, request: Request):
    uid = guest_user(request)
    if not sharing.read_state()["enabled"]:
        raise HTTPException(503, "A külső megosztás jelenleg ki van kapcsolva.")
    ip = sharing.client_ip(request)
    if not sharing.allow_rate(ip, "speech", limit=5):
        raise HTTPException(429, "Elérted az óránkénti felolvasási korlátot. Próbáld később.")
    uid = guest_user(request)
    req = GenerateRequest(text=payload.get("text", ""), language=payload.get("language", "hu"),
                          title=payload.get("title", "mese"), guest_id=uid)
    try:
        with audio_ownership_lock:
            result = generate(req)
            guest_accounts.add_audio(uid, result["filename"])
    except Exception as exc:
        raise _public_error(exc, "A felolvasás most nem sikerült. Próbáld újra később.", 502) from exc
    result["audio_url"] = "/public-api/audio/" + result["filename"]
    return result

@app.get("/public-api/audio/{filename}")
def public_audio(filename: str, request: Request, token: str = ""):
    if not sharing.read_state()["enabled"]:
        raise HTTPException(503, "A külső megosztás jelenleg ki van kapcsolva.")
    uid = guest_accounts.user_for_token(token or request.cookies.get(GUEST_COOKIE, ""))
    if not uid: raise HTTPException(401, "Bejelentkezés szükséges.")
    if not guest_accounts.owns_audio(uid, filename): raise HTTPException(404, "A hangfájl nem található a fiókodban.")
    return get_audio(filename)

@app.get("/api/status")
def status():
    story_ready = False
    try:
        with urllib.request.urlopen(OLLAMA_URL + "/api/tags", timeout=2) as response:
            tags = json.loads(response.read().decode("utf-8"))
            story_ready = any(m.get("name") == STORY_MODEL for m in tags.get("models", []))
    except Exception:
        pass
    return {
        "ready": True,
        "tts_loaded": tts is not None,
        "voice_saved": any((VOICES / v.get("filename", "")).is_file() for v in _read_voice_profiles()) or VOICE.exists(),
        "device": DEVICE if tts is not None else "on-demand",
        "gpu": get_torch().cuda.get_device_name(0) if tts is not None and get_torch().cuda.is_available() else "not loaded",
        "story_ready": story_ready,
        "story_model": GEMINI_MODEL if STORY_PROVIDER == "gemini" else STORY_MODEL,
        "story_provider": STORY_PROVIDER if STORY_PROVIDER in ("gemini", "ollama") else "gemini",
        "story_fallback_model": None,
        "story_fallback_ready": None,
        "gemini_configured": bool(GEMINI_API_KEY),
        "languages": ["hu", "en", "de", "pl", "cs", "fr", "es", "it", "pt", "tr", "nl", "ru"]
    }

@app.post("/api/recover")
def recover_services():
    """One-click soft recovery: release a stuck TTS/GPU model and reconnect local story service."""
    global tts
    actions = []
    with tts_lock:
        if tts is not None:
            tts = None
            gc.collect()
            actions.append("Az XTTS-modell felszabadította a memóriát; a következő felolvasáskor újratöltődik.")
        try:
            import torch as torch_module
            if torch_module.cuda.is_available():
                torch_module.cuda.empty_cache()
                try:
                    torch_module.cuda.ipc_collect()
                except Exception:
                    pass
                actions.append("A GPU gyorsítótára kiürítve.")
        except Exception:
            pass

    ollama_online = False
    try:
        with urllib.request.urlopen(OLLAMA_URL + "/api/tags", timeout=3) as response:
            response.read()
        ollama_online = True
    except Exception:
        if not GEMINI_API_KEY:
            executable = shutil.which("ollama")
            if executable:
                try:
                    flags = getattr(subprocess, "DETACHED_PROCESS", 0x00000008) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
                    subprocess.Popen([executable, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     stdin=subprocess.DEVNULL, creationflags=flags)
                    for _ in range(8):
                        time.sleep(1)
                        try:
                            with urllib.request.urlopen(OLLAMA_URL + "/api/tags", timeout=2) as response:
                                response.read()
                            ollama_online = True
                            actions.append("Az Ollama szolgáltatás újraindult.")
                            break
                        except Exception:
                            pass
                except Exception as exc:
                    print(f"Ollama restart failed: {type(exc).__name__}: {exc}", flush=True)
                    actions.append("Az Ollama újraindítása nem sikerült. Ellenőrizd a szolgáltatás naplóját.")

    if ollama_online:
        actions.append("Az Ollama API elérhető.")
    elif GEMINI_API_KEY:
        actions.append("A mesegenerálás aktív szolgáltatója a Gemini; az Ollama nem szükséges.")
    else:
        actions.append("Az Ollama nem érhető el. Ellenőrizd a telepítést, vagy indítsd el kézzel.")

    voices = [v for v in _read_voice_profiles() if (VOICES / v.get("filename", "")).is_file()]
    actions.append(f"Érvényes hangprofilok: {len(voices)} db.")
    return {"ok": True, "actions": actions, "ollama_online": ollama_online,
            "gemini_configured": bool(GEMINI_API_KEY), "tts_loaded": tts is not None}


@app.post("/public-api/recover")
def public_recover(request: Request):
    """Guest-triggered soft recovery, limited to one attempt per client IP per 120 seconds."""
    if not sharing.read_state()["enabled"]:
        raise HTTPException(503, "A külső megosztás jelenleg ki van kapcsolva.")
    ip = sharing.client_ip(request)
    if not sharing.allow_rate(ip, "guest-recovery", limit=1, window_seconds=120):
        raise HTTPException(429, "A következő helyreállítási kísérlet előtt várj két percet.",
                            headers={"Retry-After": "120"})
    result = recover_services()
    return {"ok": True, "actions": result.get("actions", []), "cooldown_seconds": 120}


@app.post("/api/story")
def create_story(req: StoryRequest):
    global DEVICE
    if resource_mode != "normal":
        raise HTTPException(503, f"A mesegenerálás szünetel ebben az erőforrás-módban: {resource_mode}.")
    lengths = {
        "short": ("250–350 szó", 750),
        "medium": ("500–700 szó", 1500),
        "long": ("850–1 050 szó", 2400)
    }
    if req.length not in lengths:
        raise HTTPException(400, "Érvénytelen történethossz.")
    words, token_budget = lengths[req.length]
    age_guidance = {
        "2-3": "2–3 éveseknek: nagyon egyszerű mondatok, konkrét történések, ismétlődés, puha és megnyugtató konfliktus",
        "3-5": "3–5 éveseknek: egyszerű, jól követhető történet, kevés szereplő, játékos ismétlődés",
        "5-7": "5–7 éveseknek: összetettebb kaland, könnyen érthető motivációk, finom humor",
        "8-10": "8–10 éveseknek: gazdagabb cselekmény, több fordulat, árnyaltabb szereplők"
    }
    age_text = age_guidance.get(req.age, age_guidance["3-5"])
    intensity = {
        1: "Nagyon nyugodt, konfliktus és veszély nélkül; szinte altatódal-hangulat.",
        2: "Enyhén kalandos, apró és gyorsan megoldódó akadállyal.",
        3: "Közepesen izgalmas, valódi, de gyermekbarát kihívással.",
        4: "Izgalmasabb kaland, némi feszültséggel, de biztonságos és megnyugtató megoldással.",
        5: "A korosztálynak megfelelően kifejezetten kalandos, de továbbra sem ijesztő, erőszakmentes."
    }[req.intensity]
    aspects = ", ".join(req.aspects) if req.aspects else "kedvesség, kíváncsiság és együttműködés"
    if len(req.characters) > 5:
        raise HTTPException(400, "Legfeljebb 5 karakter adható meg.")
    character_lines = []
    for i, ch in enumerate(req.characters, 1):
        if not isinstance(ch, dict): raise HTTPException(400, "Érvénytelen karakteradat.")
        name = str(ch.get("name", "")).strip()[:50]
        if not name: raise HTTPException(400, "Minden karakternek legyen neve.")
        character_lines.append(
            f"{i}. {name}: leírás={str(ch.get('description',''))[:700]}; "
            f"személyiség={str(ch.get('personality',''))[:700]}; "
            f"megjelenés={str(ch.get('appearance',''))[:700]}; "
            f"szerep={str(ch.get('role',''))[:700]}"
        )
    character_guidance = ("\nKarakter-referenci\u00e1k (nem k\u00f6telez\u0151 tulajdons\u00e1glista):\n" + "\n".join(character_lines) +
        "\nA kiv\u00e1lasztott karaktereket a t\u00f6rt\u00e9nethez ill\u0151en szerepeltesd, \u00e9s tartsd k\u00f6vetkezetesen a nev\u00fcket, alapvet\u0151 identit\u00e1sukat "
        "\u00e9s kapcsolataikat. A le\u00edr\u00e1sok, szem\u00e9lyis\u00e9gjegyek, k\u00fcls\u0151 jellemz\u0151k \u00e9s szerepek opcion\u00e1lis h\u00e1tt\u00e9r-inform\u00e1ci\u00f3k "
        "\u00e9s inspir\u00e1ci\u00f3k, nem k\u00f6telez\u0151 elemek. Csak azokat a r\u00e9szleteket haszn\u00e1ld, amelyek term\u00e9szetesen illenek a jelenethez vagy a cselekm\u00e9nyhez. Ne "
        "eml\u00edtsd vagy hangs\u00falyozd az \u00f6sszes profilr\u00e9szletet. Ne er\u0151ltess egyetlen r\u00e9szletet sem puszt\u00e1n az\u00e9rt, mert szerepel a profilban. "
        "Ne mosd \u00f6ssze a karaktereket, \u00e9s ne v\u00e1ltoztasd meg az identit\u00e1sukat vagy a kapcsolataikat.") if character_lines else ""
    language = {"hu":"magyarul", "en":"in English", "de":"auf Deutsch", "pl":"po polsku", "cs":"česky", "fr":"en français", "es":"en español", "it":"in italiano", "pt":"em português", "tr":"Türkçe", "nl":"in het Nederlands", "ru":"по-русски"}.get(req.language, "magyarul")
    prompt = f"""Írj egy teljes, eredeti, felolvasható gyermekmesét {language}.
Téma: {req.theme}{character_guidance}
Megjelenítendő értékek és motívumok: {aspects}
Célkorosztály: {age_text}
Terjedelem: körülbelül {words}.
Izgalmi szint: {intensity}
Követelmények:
- Előbb tervezz magadban egyszerű, követhető cselekményt: ki a főszereplő, mit szeretne, mi akadályozza, hogyan oldja meg, és mi változik a végére.
- A megadott téma és a kifejezetten kért történetelemek legyenek a cselekmény alapjai. A kiválasztott karaktereket a történethez illően szerepeltesd, de a karakterprofilok opcionális inspirációk: csak a jelenethez illő tulajdonságokat használd, ne próbáld mindegyiket bemutatni. Ne zsúfold tele a történetet profilrészletekkel. A megjelenő karakterek identitását, faját és kapcsolatait ne változtasd meg.
- Legyen eleje, közepe és kerek, kielégítő lezárása; a végén minden fontos konfliktus oldódjon meg.
- Az értékek a szereplők döntésein és tettein keresztül jelenjenek meg, ne tanmeseként vagy kioktató felsorolásként.
- Kifejezetten természetes, mai magyar prózát írj. Olyan mondatokat használj, amelyeket egy magyar szülő magától is mondana vagy felolvasna.
- Kerüld az angolos szórendet, a tükörfordítást, a magyartalan szókapcsolatokat, a fölösleges töltelékszavakat, a túl sok jelzőt és a mesterkélt költői képeket.
- A párbeszéd legyen életszerű; a szereplők ne beszéljenek felnőttes bölcsességeket vagy egymás után ismételt tanulságokat.
- Legyen változatos, de egyszerűen követhető mondatritmusa; kerüld a túl hosszú és a szándékosan túlbonyolított mondatokat.
- A konfliktus legyen az adott korosztálynak és izgalmi szintnek megfelelő. Ne legyen grafikus erőszak, kegyetlenség, halál, fenyegető horror vagy tartós félelem.
- A befejezés legyen érzelmileg biztonságos; esti mesénél fokozatosan nyugodjon le a történet.
- Terjedelem: valóban közelítsd meg a kért szószámot; ne zárd le idő előtt, és ne ismételj gondolatokat csak a hossz kedvéért.
- Válasz előtt csendben olvasd át a teljes mesét, és javítsd a nyelvtani hibákat, a természetellenes fordulatokat, az ismétléseket és a folytonossági hibákat.
- Ne írj címen és a mese szövegén kívül semmilyen magyarázatot vagy megjegyzést.
A válasz legelső sora önálló, rövid és találó cím legyen. A cím után hagyj egy üres sort, majd következzen a teljes mese. Ne használj a cím elé feliratot vagy idézőjelet."""
    if req.language == "hu":
        system_prompt = (
            "/no_think Magyar anyanyelvű, szerkesztői igényességű gyermekirodalmi szerzőként írj. "
            "A magyar legyen az eredeti alkotás nyelve: ne fordíts angolból, ne használj angolos mondatszerkezetet. "
            "A természetes, mai, élő magyar nyelv fontosabb a látványos vagy költőinek szánt megfogalmazásnál. "
            "Használj pontos magyar vonzatokat, ragokat, névelőket, birtokos szerkezeteket, igeidőket és "
            "határozott/határozatlan igeragozást. A szórend a magyar mondat hangsúlyát és információs szerkezetét kövesse. "
            "Csak valóban használatos magyar szavakat és természetes szókapcsolatokat alkalmazz. "
            "Tilos a tükörfordítás, a magyartalan kollokáció, a fölösleges jelzőhalmozás, a modorosság, "
            "a művi bölcsesség, a közhelyes tanulság és az öncélú metafora. "
            "A párbeszédek legyenek rövidek, életszerűek és a szereplők személyiségéhez illők; "
            "a magyar párbeszéd központozását helyesen használd. "
            "Ne ismételd ugyanazt a gondolatot más szavakkal, és ne töltsd ki a terjedelmet üres körmondatokkal. "
            "A kiválasztott karakterek szerepeljenek a történetben, de a profiljukban megadott részletek opcionálisak. "
            "Csak a történet szempontjából releváns tulajdonságokat használd; ne erőltesd az összes jellemző bemutatását. "
            "A megjelenő karakterek neve, identitása, faja és kapcsolatai maradjanak következetesek. "
            "Mielőtt válaszolsz, csendben ellenőrizd és javítsd a teljes szöveget: "
            "olvasd úgy, mintha egy magyar gyermekkönyv-szerkesztő hangosan felolvasná; "
            "írd át a döcögős, idegenszerű mondatokat, javítsd a nyelvtant, a párbeszédeket, "
            "az ismétléseket és a történet következetlenségeit. Ne mutasd meg a vázlatot vagy az ellenőrzést. "
            "A végeredmény természetes, gördülékeny, felolvasható magyar próza legyen. "
            "Csak a végleges mesét add vissza, címmel együtt."
        )
    else:
        system_prompt = (
            "/no_think You are an experienced children's literature author. Write directly in the "
            "requested language with native-level grammar and idiomatic phrasing. Never translate literally. "
            "Use vivid but age-appropriate prose, natural dialogue and varied sentence structure. "
            "Avoid repetition and preachy morals. Output only the finished story with its title."
        )
    def gemini_call(contents, instruction, max_tokens, temperature):
        body = {
            "systemInstruction": {"parts": [{"text": instruction}]},
            "contents": [{"role": "user", "parts": [{"text": contents}]}],
            "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens}
        }
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
        request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", "x-goog-api-key": GEMINI_API_KEY}, method="POST")
        for attempt in range(3):
            try:
                with urllib.request.urlopen(request, timeout=120) as response:
                    result = json.loads(response.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as exc:
                if exc.code != 429 and not 500 <= exc.code <= 599: raise
                if attempt == 2: raise
                time.sleep(0.5 * (2 ** attempt))
        candidates = result.get("candidates", [])
        parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
        return "".join(part.get("text", "") for part in parts).strip()

    provider = STORY_PROVIDER if STORY_PROVIDER in ("gemini", "ollama") else "gemini"
    story = ""
    if provider == "gemini":
        if not GEMINI_API_KEY:
            raise HTTPException(503, "A mesegenerálás nincs beállítva: a szerveren hiányzik a Gemini API-kulcs.")
        try:
            generation_started = time.monotonic()
            # Gemini counts internal planning and generated text against the output cap; give it
            # more headroom than the local Ollama token budgets to avoid cut-off stories.
            gemini_token_budget = min(token_budget * 4, 7000)
            story = gemini_call(prompt, system_prompt, gemini_token_budget, 0.75)
            if not story:
                raise ValueError("Gemini returned an empty story")
            print(f"Story generation provider=gemini model={GEMINI_MODEL} latency_s={time.monotonic()-generation_started:.2f} outcome=success", flush=True)
        except Exception as exc:
            category, message = _gemini_error_category(exc)
            status_code = 504 if category == "timeout" else 502
            elapsed = time.monotonic()-generation_started if "generation_started" in locals() else 0
            print(f"Story generation provider=gemini model={GEMINI_MODEL} latency_s={elapsed:.2f} category={category}", flush=True)
            raise HTTPException(status_code, message)

    if not story:
        payload = json.dumps({
            "model": STORY_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "stream": False,
            "think": False,
            "keep_alive": "5m",
            "options": {"num_ctx": 4096, "temperature": 0.55, "top_p": 0.85, "repeat_penalty": 1.15, "num_predict": token_budget}
        }).encode("utf-8")
        request = urllib.request.Request(OLLAMA_URL + "/api/chat", data=payload, headers={"Content-Type":"application/json"}, method="POST")
        try:
            with tts_lock:
                moved_tts_to_cpu = False
                if tts is not None and DEVICE == "cuda":
                    try:
                        tts.to("cpu")
                        get_torch().cuda.empty_cache()
                        moved_tts_to_cpu = True
                    except Exception as move_error:
                        print(f"Could not move XTTS to CPU before story generation: {move_error}")
                try:
                    with urllib.request.urlopen(request, timeout=480) as response:
                        result = json.loads(response.read().decode("utf-8"))
                finally:
                    if moved_tts_to_cpu:
                        try:
                            tts.to("cuda")
                            get_torch().cuda.empty_cache()
                        except Exception as restore_error:
                            DEVICE = "cpu"
                            tts.to("cpu")
                            print(f"Keeping XTTS on CPU to avoid GPU memory pressure: {restore_error}", flush=True)
            story = result.get("message", {}).get("content", "").strip()
            if not story:
                raise ValueError("The local model returned an empty story")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[-800:]
            raise HTTPException(502, f"Helyi mesemodell-hiba: {detail}")
        except Exception as exc:
            raise HTTPException(502, f"A mese generálása nem sikerült: {exc}")

    return {"story": story, "model": GEMINI_MODEL if provider == "gemini" else STORY_MODEL,
            "provider": provider, "characters": len(story)}


def _read_voice_profiles():
    try:
        profiles = json.loads(VOICE_META.read_text(encoding="utf-8")) if VOICE_META.exists() else []
        return profiles if isinstance(profiles, list) else []
    except Exception:
        return []

def _write_voice_profiles(profiles):
    temp = VOICE_META.with_suffix(".tmp")
    temp.write_text(json.dumps(profiles, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(VOICE_META)

def _active_voice_id():
    try:
        value = json.loads(ACTIVE_VOICE.read_text(encoding="utf-8"))
        return value.get("voice_id")
    except Exception:
        return None

def _set_active_voice(voice_id):
    ACTIVE_VOICE.write_text(json.dumps({"voice_id": voice_id}), encoding="utf-8")

def _guest_voice_profiles(user_id):
    folder = guest_accounts.USERS_DIR / user_id
    folder.mkdir(parents=True, exist_ok=True)
    metadata = folder / "voice_profiles.json"
    if metadata.is_file():
        try:
            profiles = json.loads(metadata.read_text(encoding="utf-8"))
            if isinstance(profiles, list):
                return [p for p in profiles if isinstance(p, dict) and p.get("filename") and (folder / Path(p["filename"]).name).is_file()]
        except (ValueError, OSError):
            raise HTTPException(500, "A hangprofilok adatai nem olvashat\u00f3k.")
    legacy = guest_accounts.voice_path(user_id)
    if legacy.is_file():
        profile = {"id": "default", "name": "Saj\u00e1t hang", "filename": legacy.name, "duration": None,
                   "created_at": __import__("datetime").datetime.now().isoformat()}
        metadata.write_text(json.dumps([profile], ensure_ascii=False, indent=2), encoding="utf-8")
        (folder / "active_voice.json").write_text(json.dumps({"voice_id": "default"}), encoding="utf-8")
        return [profile]
    return []

def _write_guest_voice_profiles(user_id, profiles):
    folder = guest_accounts.USERS_DIR / user_id
    folder.mkdir(parents=True, exist_ok=True)
    temp = folder / "voice_profiles.tmp"
    temp.write_text(json.dumps(profiles, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(folder / "voice_profiles.json")

def _guest_active_voice_id(user_id):
    path = guest_accounts.USERS_DIR / user_id / "active_voice.json"
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("voice_id") or "builtin-male"
    except (OSError, ValueError, AttributeError):
        return "builtin-male"

def _set_guest_active_voice(user_id, voice_id):
    path = guest_accounts.USERS_DIR / user_id / "active_voice.json"
    path.write_text(json.dumps({"voice_id": voice_id}), encoding="utf-8")

def _voice_path(voice_id=None, guest_id=None):
    if guest_id:
        selected = voice_id or _guest_active_voice_id(guest_id)
        builtins = {
            "builtin-male": {"id":"builtin-male","name":"Alapértelmezett férfi hang","filename":"builtin_male.wav","builtin":True},
            "builtin-female": {"id":"builtin-female","name":"Alapértelmezett női hang","filename":"builtin_female.wav","builtin":True},
        }
        if selected in builtins:
            profile = builtins[selected]
            path = BUILTIN_VOICES / profile["filename"]
            if path.is_file(): return path, profile
        profiles = _guest_voice_profiles(guest_id)
        profile = next((p for p in profiles if p.get("id") == selected), None)
        if profile:
            path = guest_accounts.USERS_DIR / guest_id / Path(profile["filename"]).name
            if path.is_file():
                return path, profile
        raise HTTPException(400, "V\u00e1lassz vagy r\u00f6gz\u00edts hangprofilt a fi\u00f3kodban.")
    profiles = _read_voice_profiles()
    selected = voice_id or _active_voice_id()
    profile = next((v for v in profiles if v.get("id") == selected), None)
    if profile:
        path = VOICES / profile["filename"]
        if path.is_file():
            if profile.get("id") == "legacy" and VOICE.exists():
                backup = DATA / "my_voice_legacy_backup.wav"
                if not backup.exists():
                    VOICE.replace(backup)
            return path, profile
    # Backward compatibility: adopt the original single-sample file if present.
    if VOICE.is_file():
        legacy = VOICES / "legacy_default.wav"
        if not legacy.exists():
            import shutil
            shutil.copy2(VOICE, legacy)
        # Move the original out of the migration source path so deleting the profile
        # cannot silently recreate it on the next request. Keep a private backup.
        backup = DATA / "my_voice_legacy_backup.wav"
        if VOICE.exists() and not backup.exists():
            VOICE.replace(backup)
        profile = {"id": "legacy", "name": "Saját hang", "filename": legacy.name,
                   "duration": None, "created_at": __import__("datetime").datetime.now().isoformat()}
        profiles = [v for v in profiles if v.get("id") != "legacy"] + [profile]
        _write_voice_profiles(profiles)
        _set_active_voice("legacy")
        return legacy, profile
    if profiles:
        for profile in profiles:
            path = VOICES / profile.get("filename", "")
            if path.is_file():
                _set_active_voice(profile["id"])
                return path, profile
    raise HTTPException(400, "Nincs mentett hangprofil. Először tölts fel egy hangmintát.")

@app.get("/api/voices")
def list_voices():
    # Migrate legacy voice on first access without deleting the original.
    try:
        _voice_path()
    except HTTPException:
        pass
    profiles = _read_voice_profiles()
    valid = [v for v in profiles if (VOICES / v.get("filename", "")).is_file()]
    active = _active_voice_id()
    if valid and not any(v["id"] == active for v in valid):
        active = valid[0]["id"]
        _set_active_voice(active)
    return {"voices": valid, "active_voice_id": active}

class VoiceRenameRequest(BaseModel):
    name: str = Field(min_length=1, max_length=40)

class ActiveVoiceRequest(BaseModel):
    voice_id: str = Field(min_length=1, max_length=80)

@app.post("/api/voices/active")
def set_active_voice(req: ActiveVoiceRequest):
    profiles = _read_voice_profiles()
    if not any(v.get("id") == req.voice_id and (VOICES / v.get("filename", "")).is_file() for v in profiles):
        raise HTTPException(404, "A hangprofil nem található.")
    _set_active_voice(req.voice_id)
    return {"ok": True, "active_voice_id": req.voice_id}

@app.patch("/api/voices/{voice_id}")
def rename_voice(voice_id: str, req: VoiceRenameRequest):
    name = req.name.strip()
    if not name:
        raise HTTPException(400, "A hangprofil neve nem lehet üres.")
    profiles = _read_voice_profiles()
    profile = next((v for v in profiles if v.get("id") == voice_id), None)
    if not profile:
        raise HTTPException(404, "A hangprofil nem található.")
    profile["name"] = name
    _write_voice_profiles(profiles)
    return {"ok": True, "voice": profile}

@app.delete("/api/voices/{voice_id}")
def delete_voice(voice_id: str):
    profiles = _read_voice_profiles()
    profile = next((v for v in profiles if v.get("id") == voice_id), None)
    if not profile:
        raise HTTPException(404, "A hangprofil nem található.")
    path = VOICES / profile["filename"]
    if path.exists():
        path.unlink()
    profiles = [v for v in profiles if v.get("id") != voice_id]
    _write_voice_profiles(profiles)
    active = _active_voice_id()
    if active == voice_id:
        _set_active_voice(profiles[0]["id"] if profiles else "")
    return {"ok": True, "deleted": voice_id, "remaining": len(profiles)}

@app.post("/api/voice/sections")
async def upload_voice_sections(files: list[UploadFile] = File(...), name: str = Form("Saját hang")):
    if len(files) != 6:
        raise HTTPException(400, "A hangprofilhoz mind a 6 szekció felvétele szükséges.")
    name = name.strip()[:40]
    if not name:
        raise HTTPException(400, "Adj nevet a hangprofilnak.")
    sources = []
    converted = DATA / f"voice_sections_{uuid.uuid4().hex}.wav"
    try:
        total_bytes = 0
        for index, upload in enumerate(files):
            raw = await upload.read()
            total_bytes += len(raw)
            if len(raw) < 1000:
                raise HTTPException(400, f"A {index + 1}. szekció felvétele üres vagy túl rövid.")
            if total_bytes > 25 * 1024 * 1024:
                raise HTTPException(400, "A felvételek összmérete legfeljebb 25 MB lehet.")
            suffix = Path(upload.filename or "recording.webm").suffix.lower()
            if suffix not in (".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac", ".webm", ".mp4"):
                suffix = ".audio"
            source = DATA / f"voice_section_{uuid.uuid4().hex}{suffix}"
            source.write_bytes(raw)
            sources.append(source)
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        args = [ffmpeg, "-y"]
        for source in sources:
            args += ["-i", str(source)]
        filters, labels = [], []
        for index in range(len(sources)):
            filters.append(f"[{index}:a]aresample=24000,aformat=sample_fmts=s16:channel_layouts=mono[a{index}]")
            labels.append(f"[a{index}]")
        filters.append("".join(labels) + f"concat=n={len(sources)}:v=0:a=1[out]")
        args += ["-filter_complex", ";".join(filters), "-map", "[out]", "-c:a", "pcm_s16le", str(converted)]
        result = subprocess.run(args, capture_output=True, text=True, timeout=180)
        if result.returncode != 0 or not converted.exists():
            raise ValueError(result.stderr[-700:])
        import soundfile as sf
        info = sf.info(str(converted))
        if info.duration < 4 or info.duration > 600:
            raise HTTPException(400, "Az összefűzött felvétel 4–600 másodperc közötti legyen.")
        voice_id = uuid.uuid4().hex
        filename = f"{voice_id}.wav"
        converted.replace(VOICES / filename)
        profiles = _read_voice_profiles()
        profile = {"id": voice_id, "name": name, "filename": filename, "duration": round(info.duration, 1),
                   "created_at": __import__("datetime").datetime.now().isoformat(), "sections": len(files)}
        profiles.append(profile)
        _write_voice_profiles(profiles)
        _set_active_voice(voice_id)
        return {"ok": True, "duration": round(info.duration, 1), "voice": profile, "active_voice_id": voice_id}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(400, "A hangszekciók összefűzése sikertelen: " + str(exc)[:250])
    finally:
        for source in sources:
            source.unlink(missing_ok=True)
        converted.unlink(missing_ok=True)


@app.post("/api/voice")
async def upload_voice(file: UploadFile = File(...), name: str = Form("Saját hang")):
    raw = await file.read()
    if len(raw) < 5000 or len(raw) > 25 * 1024 * 1024:
        raise HTTPException(400, "A hangfájl mérete 5 KB és 25 MB közötti legyen.")
    name = name.strip()[:40]
    if not name:
        raise HTTPException(400, "Adj nevet a hangprofilnak.")
    suffix = Path(file.filename or "recording.wav").suffix.lower()
    if suffix not in (".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac", ".webm", ".mp4"):
        suffix = ".audio"
    source = DATA / f"upload_{uuid.uuid4().hex}{suffix}"
    converted = DATA / f"voice_{uuid.uuid4().hex}.wav"
    source.write_bytes(raw)
    try:
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        result = subprocess.run(
            [ffmpeg, "-y", "-i", str(source), "-vn", "-ac", "1", "-ar", "24000",
             "-c:a", "pcm_s16le", str(converted)],
            capture_output=True, text=True, timeout=90
        )
        if result.returncode != 0 or not converted.exists():
            raise ValueError(result.stderr[-700:])
        import soundfile as sf
        info = sf.info(str(converted))
        if info.duration < 4 or info.duration > 600:
            raise HTTPException(400, "A felvétel 4–600 másodperc közötti legyen.")
        voice_id = uuid.uuid4().hex
        filename = f"{voice_id}.wav"
        target = VOICES / filename
        converted.replace(target)
        profiles = _read_voice_profiles()
        profile = {"id": voice_id, "name": name, "filename": filename,
                   "duration": round(info.duration, 1),
                   "created_at": __import__("datetime").datetime.now().isoformat()}
        profiles.append(profile)
        _write_voice_profiles(profiles)
        _set_active_voice(voice_id)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(400, f"A hangfájl feldolgozása nem sikerült: {exc}")
    finally:
        source.unlink(missing_ok=True)
        converted.unlink(missing_ok=True)
    return {"ok": True, "duration": round(info.duration, 1), "voice": profile,
            "active_voice_id": voice_id}

def get_audio_cache_path(req: GenerateRequest | AudioCacheRequest):
    voice_path, profile = _voice_path(req.voice_id, getattr(req, "guest_id", None))
    voice_hash = hashlib.sha256()
    with voice_path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            voice_hash.update(chunk)
    identity = json.dumps({
        "text": req.text.strip(),
        "language": req.language,
        "voice": voice_hash.hexdigest(),
        "voice_id": profile["id"],
        "model": MODEL_NAME,
        # Bump when waveform post-processing changes so old clipped files are not reused.
        "cache_version": 3
    }, ensure_ascii=False, sort_keys=True).encode("utf-8")
    key = hashlib.sha256(identity).hexdigest()
    title = (req.title or "mese").strip()
    title = __import__("re").sub(r"[^\w\-]+", "_", title, flags=__import__("re").UNICODE).strip("_")[:60] or "mese"
    named_path = OUTPUT / f"{title}_{key[:12]}.wav"
    legacy_cache = OUTPUT / f"cache_{key}.wav"
    if not named_path.exists() and legacy_cache.is_file():
        try:
            legacy_cache.replace(named_path)
        except OSError:
            pass
    return named_path, voice_path

@app.post("/api/audio-cache/check")
def check_audio_cache(req: AudioCacheRequest):
    path, _ = get_audio_cache_path(req)
    exists = path.exists() and path.stat().st_size > 1000
    return {
        "cached": exists,
        "filename": path.name if exists else None,
        "audio_url": f"/api/audio/{path.name}" if exists else None
    }

@app.post("/api/generate")
def generate(req: GenerateRequest):
    if resource_mode != "normal":
        raise HTTPException(503, f"A beszédgenerálás szünetel ebben az erőforrás-módban: {resource_mode}.")
    output_path, voice_path = get_audio_cache_path(req)
    try:
        with tts_lock:
            if output_path.exists() and output_path.stat().st_size > 1000:
                print(f"XTTS cache hit: {output_path.name}", flush=True)
                return {"audio_url": f"/api/audio/{output_path.name}",
                        "filename": output_path.name, "cached": True}
            temp_path = OUTPUT / f"tmp_{uuid.uuid4().hex}.wav"
            print("TTS cache miss; preparing speech generation", flush=True)
            if DEVICE == "cuda":
                try:
                    unload = json.dumps({"model": STORY_MODEL, "keep_alive": 0}).encode("utf-8")
                    unload_req = urllib.request.Request(OLLAMA_URL + "/api/generate", data=unload,
                        headers={"Content-Type": "application/json"}, method="POST")
                    with urllib.request.urlopen(unload_req, timeout=15) as response:
                        response.read()
                    print("Released Ollama model VRAM before XTTS", flush=True)
                except Exception as unload_error:
                    print(f"Ollama unload skipped: {unload_error}", flush=True)
            model = load_tts()
            print(f"XTTS inference started on {DEVICE}; text length={len(req.text)}", flush=True)
            try:
                model.tts_to_file(
                    text=req.text.strip(),
                    speaker_wav=str(voice_path),
                    language=req.language,
                    file_path=str(temp_path),
                    split_sentences=True
                )
                if not temp_path.exists() or temp_path.stat().st_size < 1000:
                    raise RuntimeError("XTTS did not create a valid audio file")

                # XTTS can finish its final phoneme very close to the WAV boundary.
                # Some mobile/browser decoders stop output abruptly at EOF, so add
                # a short natural tail and soften only the file edges. Keep the
                # internal waveform untouched to avoid muffling consonants.
                import numpy as np
                import soundfile as sf
                samples, sample_rate = sf.read(
                    str(temp_path), dtype="float32", always_2d=True
                )
                if samples.size == 0 or sample_rate <= 0:
                    raise RuntimeError("XTTS produced an empty or invalid waveform")
                fade_in = min(int(sample_rate * 0.008), len(samples) // 2)
                fade_out = min(int(sample_rate * 0.025), len(samples) // 2)
                if fade_in:
                    samples[:fade_in] *= np.linspace(
                        0.0, 1.0, fade_in, dtype=np.float32
                    )[:, None]
                if fade_out:
                    samples[-fade_out:] *= np.linspace(
                        1.0, 0.0, fade_out, dtype=np.float32
                    )[:, None]
                tail = np.zeros((int(sample_rate * 0.8), samples.shape[1]), dtype=np.float32)
                samples = np.concatenate((samples, tail), axis=0)
                sf.write(str(temp_path), samples, sample_rate, subtype="PCM_16")
                if temp_path.stat().st_size < 1000:
                    raise RuntimeError("Processed speech audio is unexpectedly small")
                temp_path.replace(output_path)
            finally:
                temp_path.unlink(missing_ok=True)
            print(f"XTTS inference completed and cached: {output_path.stat().st_size} bytes", flush=True)
    except Exception as exc:
        print(f"Speech generation failed: {exc}", flush=True)
        traceback.print_exc()
        raise HTTPException(500, f"A beszédgenerálás nem sikerült: {exc}")
    return {"audio_url": f"/api/audio/{output_path.name}",
            "filename": output_path.name, "cached": False}

@app.get("/api/audio/{filename}")
def get_audio(filename: str):
    if not filename.endswith(".wav") or Path(filename).name != filename:
        raise HTTPException(404, "Nem található.")
    path = OUTPUT / filename
    if not path.exists():
        raise HTTPException(404, "Nem található.")
    return FileResponse(path, media_type="audio/wav", filename=filename)

@app.get("/api/audio-download/{filename}")
def download_audio(filename: str):
    if not filename.endswith(".wav") or Path(filename).name != filename:
        raise HTTPException(404, "Nem található.")
    path = OUTPUT / filename
    if not path.exists():
        raise HTTPException(404, "Nem található.")
    return FileResponse(path, media_type="audio/wav",
                        filename=filename, headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@app.get("/api/storage")
def storage_info():
    files = []
    total = 0
    for path in OUTPUT.iterdir():
        if not path.is_file() or path.suffix.lower() != ".wav" or path.name.startswith("tmp_"):
            continue
        try:
            stat = path.stat()
        except OSError:
            continue
        kind = "cache" if path.name.startswith("cache_") else ("story" if __import__("re").match(r".+_[0-9a-f]{12}\.wav$", path.name) else "legacy")
        total += stat.st_size
        files.append({"filename": path.name, "size": stat.st_size,
                      "modified": stat.st_mtime, "kind": kind, "deletable": True})
    files.sort(key=lambda item: item["size"], reverse=True)
    return {
        "files": files, "file_count": len(files), "total_bytes": total,
        "cache_bytes": sum(x["size"] for x in files if x["kind"] == "cache"),
        "story_bytes": sum(x["size"] for x in files if x["kind"] == "story"),
        "legacy_bytes": sum(x["size"] for x in files if x["kind"] == "legacy"),
        "voice_sample_bytes": sum((VOICES / v.get("filename", "")).stat().st_size for v in _read_voice_profiles() if (VOICES / v.get("filename", "")).is_file())
    }


@app.delete("/api/storage/{filename}")
def delete_storage_file(filename: str):
    # Only generated WAV files directly inside OUTPUT are eligible.
    if (Path(filename).name != filename or not filename.endswith(".wav")
            or filename.startswith("tmp_")):
        raise HTTPException(400, "Érvénytelen generált hangfájlnév.")
    path = OUTPUT / filename
    if not path.is_file():
        raise HTTPException(404, "A fájl nem található.")
    try:
        size = path.stat().st_size
        path.unlink()
    except OSError as exc:
        raise HTTPException(500, f"A fájl törlése nem sikerült: {exc}")
    return {"ok": True, "deleted": filename, "freed_bytes": size}




ADMIN_CHARACTERS = DATA / "admin_characters.json"
def _admin_characters():
    try:
        data=json.loads(ADMIN_CHARACTERS.read_text(encoding="utf-8")) if ADMIN_CHARACTERS.exists() else []
        return data if isinstance(data,list) else []
    except Exception: return []

@app.get("/api/characters")
def admin_list_characters(request: Request):
    _local_admin_request(request)
    return {"characters": _admin_characters()}

@app.post("/api/characters")
def admin_save_character(payload: dict, request: Request):
    _local_admin_request(request)
    chars=_admin_characters(); cid=str(payload.get("id") or uuid.uuid4().hex)
    name=str(payload.get("name","")).strip()
    if not 1<=len(name)<=50: raise HTTPException(400,"A karakter neve 1–50 karakter legyen.")
    fields={k:str(payload.get(k,"")).strip()[:700] for k in ("description","personality","appearance","role")}
    item={"id":cid,"name":name,**fields}
    old=next((i for i,x in enumerate(chars) if x.get("id")==cid),None)
    if old is None and len(chars)>=5: raise HTTPException(400,"Legfeljebb 5 karakter menthető.")
    if old is None: chars.append(item)
    else: chars[old]=item
    ADMIN_CHARACTERS.write_text(json.dumps(chars,ensure_ascii=False,indent=2),encoding="utf-8")
    return {"ok":True,"character":item}

@app.delete("/api/characters/{character_id}")
def admin_delete_character(character_id: str, request: Request):
    _local_admin_request(request)
    chars=[x for x in _admin_characters() if x.get("id")!=character_id]
    ADMIN_CHARACTERS.write_text(json.dumps(chars,ensure_ascii=False,indent=2),encoding="utf-8")
    return {"ok":True}

@app.get("/public-api/characters")
def public_list_characters(request: Request):
    return {"characters":guest_accounts.list_characters(guest_user(request))}

@app.post("/public-api/characters")
def public_save_character(payload: dict, request: Request):
    uid=guest_user(request)
    try: cid=guest_accounts.save_character(uid,payload,payload.get("id"))
    except ValueError as exc: raise HTTPException(400,str(exc))
    except KeyError as exc: raise HTTPException(404,str(exc))
    return {"ok":True,"id":cid}

@app.delete("/public-api/characters/{character_id}")
def public_delete_character(character_id: str, request: Request):
    if not guest_accounts.delete_character(guest_user(request),character_id): raise HTTPException(404,"A karakter nem található.")
    return {"ok":True}


@app.get("/api/admin/users")
def admin_list_users(request: Request):
    _local_admin_request(request)
    return {"users": guest_accounts.admin_list_users()}

@app.patch("/api/admin/users/{user_id}")
def admin_update_user(user_id: str, payload: dict, request: Request):
    _local_admin_request(request)
    action = str(payload.get("action", ""))
    if action == "disable":
        ok = guest_accounts.set_user_active(user_id, False)
    elif action == "enable":
        ok = guest_accounts.set_user_active(user_id, True)
    elif action == "revoke_sessions":
        ok = guest_accounts.revoke_user_sessions(user_id)
    else:
        raise HTTPException(400, "Ismeretlen művelet.")
    if not ok:
        raise HTTPException(404, "A felhasználó nem található.")
    return {"ok": True, "action": action}

@app.delete("/api/admin/users/{user_id}")
def admin_delete_user(user_id: str, request: Request):
    _local_admin_request(request)
    with audio_ownership_lock:
        if not guest_accounts.delete_user(user_id):
            raise HTTPException(404, "A felhasználó nem található.")
    return {"ok": True}

# Guest accounts: isolated credentials, stories and voice samples.
def guest_user(request: Request):
    token = request.headers.get("authorization", "")
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    elif not token:
        token = request.cookies.get(GUEST_COOKIE, "")
    uid = guest_accounts.user_for_token(token)
    if not uid:
        raise HTTPException(401, "Jelentkezz be a vendégfiókodba.")
    return uid

@app.post("/public-api/auth/register")
def guest_register(payload: dict, request: Request):
    if not sharing.read_state()["enabled"]: raise HTTPException(503, "A külső megosztás ki van kapcsolva.")
    ip=sharing.client_ip(request)
    if not sharing.allow_rate(ip,"register",limit=3): raise HTTPException(429,"Túl sok regisztrációs próbálkozás.")
    email = str(payload.get("email", "")).strip()
    if email:
        try: guest_accounts._normalise_email(email)
        except ValueError as exc: raise HTTPException(400, str(exc))
    try: uid=guest_accounts.register(str(payload.get("username","")),str(payload.get("password","")))
    except ValueError as exc: raise HTTPException(400,str(exc))
    email_status = "not_provided"
    if email:
        try:
            address, verify_token = guest_accounts.set_email(uid, email)
            try:
                email_service.send_verification(address, verify_token)
                email_status = "verification_sent"
            except Exception as exc:
                print(f"Verification email unavailable: {exc}", flush=True)
                email_status = "pending_delivery"
        except ValueError as exc:
            guest_accounts.delete_user(uid)
            raise HTTPException(400, str(exc))
    token = guest_accounts.new_session(uid)
    response = JSONResponse({"username":str(payload.get("username","")).strip(),"email_status":email_status})
    response.set_cookie(GUEST_COOKIE, token, max_age=7*24*60*60, httponly=True,
        secure=(request.url.scheme == "https" or sharing.is_cloudflare_request(request)), samesite="lax", path="/")
    return response

@app.post("/public-api/auth/login")
def guest_login(payload: dict, request: Request):
    if not sharing.read_state()["enabled"]: raise HTTPException(503, "A külső megosztás ki van kapcsolva.")
    ip=sharing.client_ip(request)
    if not sharing.allow_rate(ip,"login",limit=10): raise HTTPException(429,"Túl sok bejelentkezési próbálkozás.")
    try: uid=guest_accounts.login(str(payload.get("username","")),str(payload.get("password","")))
    except ValueError as exc: raise HTTPException(401,str(exc))
    token = guest_accounts.new_session(uid)
    response = JSONResponse({"username":str(payload.get("username","")).strip()})
    response.set_cookie(GUEST_COOKIE, token, max_age=7*24*60*60, httponly=True,
        secure=(request.url.scheme == "https" or sharing.is_cloudflare_request(request)), samesite="lax", path="/")
    return response

@app.post("/public-api/auth/logout")
def guest_logout(request: Request):
    token=request.headers.get("authorization","")
    raw = token[7:].strip() if token.lower().startswith("bearer ") else (token or request.cookies.get(GUEST_COOKIE, ""))
    guest_accounts.revoke(raw)
    response = JSONResponse({"ok":True})
    response.delete_cookie(GUEST_COOKIE, path="/", httponly=True, samesite="lax")
    return response

@app.get("/public-api/me")
def guest_me(request: Request):
    uid=guest_user(request)
    account_email = guest_accounts.get_account_email(uid) or {"email": None, "email_verified": 0}
    return {"ok":True,"has_voice":guest_accounts.voice_path(uid).is_file(),
            "email":account_email["email"],"email_verified":bool(account_email["email_verified"]),
            "email_configured":email_service.configured()}

@app.put("/public-api/account/email")
def guest_set_email(payload: dict, request: Request):
    ip = sharing.client_ip(request)
    if not sharing.allow_rate(ip, "set_account_email", limit=5):
        raise HTTPException(429, "Túl sok e-mail-cím-módosítás. Próbáld újra később.")
    uid = guest_user(request)
    try:
        address, verify_token = guest_accounts.set_email(uid, payload.get("email", ""))
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    try:
        email_service.send_verification(address, verify_token)
        return {"ok":True,"email":address,"email_verified":False,"verification_sent":True}
    except Exception as exc:
        print(f"Verification email unavailable: {exc}", flush=True)
        return {"ok":True,"email":address,"email_verified":False,"verification_sent":False,
                "message":"Az e-mail-cím mentve, de az e-mail-küldés még nincs beállítva." }

@app.post("/public-api/account/email/resend")
def guest_resend_verification(request: Request):
    ip = sharing.client_ip(request)
    if not sharing.allow_rate(ip, "resend_email_verification", limit=3):
        raise HTTPException(429, "Túl sok kérés. Próbáld újra később.")
    uid = guest_user(request)
    account = guest_accounts.get_account_email(uid)
    if not account or not account.get("email"):
        raise HTTPException(400, "Először adj meg egy e-mail-címet.")
    if account.get("email_verified"):
        return {"ok":True,"already_verified":True}
    address, verify_token = guest_accounts.set_email(uid, account["email"])
    try:
        email_service.send_verification(address, verify_token)
    except Exception as exc:
        print(f"Verification email unavailable: {exc}", flush=True)
        raise HTTPException(503, "Az e-mail-küldés jelenleg nem érhető el.")
    return {"ok":True,"verification_sent":True}

@app.post("/public-api/auth/verify-email")
def guest_verify_email(payload: dict, request: Request):
    if not sharing.allow_rate(sharing.client_ip(request), "verify_email", limit=10):
        raise HTTPException(429, "Túl sok próbálkozás. Próbáld újra később.")
    if not guest_accounts.verify_email(str(payload.get("token", ""))):
        raise HTTPException(400, "Az ellenőrző hivatkozás érvénytelen vagy lejárt.")
    return {"ok":True}

@app.post("/public-api/auth/forgot-password")
def guest_forgot_password(payload: dict, request: Request):
    ip = sharing.client_ip(request)
    if not sharing.allow_rate(ip, "forgot_password", limit=3):
        raise HTTPException(429, "Túl sok próbálkozás. Próbáld újra később.")
    try:
        result = guest_accounts.create_password_reset(str(payload.get("email", "")))
    except ValueError:
        result = None
    if result:
        address, reset_token = result
        try:
            email_service.send_password_reset(address, reset_token)
        except Exception as exc:
            print(f"Password reset email unavailable: {exc}", flush=True)
    return {"ok":True,"message":"Ha létezik ellenőrzött fiók ehhez az e-mail-címhez, elküldtük a jelszó-visszaállító levelet."}

@app.post("/public-api/auth/reset-password")
def guest_reset_password(payload: dict, request: Request):
    if not sharing.allow_rate(sharing.client_ip(request), "reset_password", limit=5):
        raise HTTPException(429, "Túl sok próbálkozás. Próbáld újra később.")
    try:
        ok = guest_accounts.reset_password(str(payload.get("token", "")), str(payload.get("password", "")))
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    if not ok:
        raise HTTPException(400, "A jelszó-visszaállító hivatkozás érvénytelen vagy lejárt.")
    return {"ok":True,"message":"A jelszó megváltozott. Jelentkezz be újra."}

@app.get("/public-api/voices")
def guest_list_voices(request: Request):
    uid = guest_user(request)
    custom = _guest_voice_profiles(uid)
    builtins = [
        {"id":"builtin-male","name":"Alapértelmezett férfi hang","filename":"builtin_male.wav","builtin":True},
        {"id":"builtin-female","name":"Alapértelmezett női hang","filename":"builtin_female.wav","builtin":True},
    ]
    voices = builtins + custom
    active = _guest_active_voice_id(uid)
    if not any(p["id"] == active for p in voices):
        active = "builtin-male"
        _set_guest_active_voice(uid, active)
    return {"voices": voices, "active_voice_id": active, "limit": 3, "custom_count": len(custom)}

@app.post("/public-api/voices/active")
def guest_set_active_voice(payload: dict, request: Request):
    uid = guest_user(request)
    voice_id = str(payload.get("voice_id", ""))
    profiles = _guest_voice_profiles(uid)
    if voice_id not in ("builtin-male", "builtin-female") and not any(p.get("id") == voice_id for p in profiles):
        raise HTTPException(404, "A hangprofil nem található.")
    _set_guest_active_voice(uid, voice_id)
    return {"ok": True, "active_voice_id": voice_id}

@app.patch("/public-api/voices/{voice_id}")
def guest_rename_voice(voice_id: str, payload: dict, request: Request):
    uid = guest_user(request)
    name = str(payload.get("name", "")).strip()
    if not name or len(name) > 40:
        raise HTTPException(400, "A n\u00e9v 1-40 karakter legyen.")
    if voice_id in ("builtin-male", "builtin-female"):
        raise HTTPException(403, "Az alapértelmezett hangok neve nem módosítható.")
    profiles = _guest_voice_profiles(uid)
    profile = next((p for p in profiles if p.get("id") == voice_id), None)
    if not profile:
        raise HTTPException(404, "A hangprofil nem található.")
    profile["name"] = name
    _write_guest_voice_profiles(uid, profiles)
    return {"ok": True, "voice": profile}

@app.delete("/public-api/voices/{voice_id}")
def guest_delete_voice(voice_id: str, request: Request):
    uid = guest_user(request)
    if voice_id in ("builtin-male", "builtin-female"):
        raise HTTPException(403, "Az alapértelmezett hangok nem törölhetők.")
    profiles = _guest_voice_profiles(uid)
    profile = next((p for p in profiles if p.get("id") == voice_id), None)
    if not profile:
        raise HTTPException(404, "A hangprofil nem található.")
    folder = guest_accounts.USERS_DIR / uid
    filename = Path(profile.get("filename", "")).name
    if filename != profile.get("filename", ""):
        raise HTTPException(400, "\u00c9rv\u00e9nytelen hangprofil-f\u00e1jl.")
    (folder / filename).unlink(missing_ok=True)
    profiles = [p for p in profiles if p.get("id") != voice_id]
    _write_guest_voice_profiles(uid, profiles)
    active = _guest_active_voice_id(uid)
    if active == voice_id:
        active = profiles[0]["id"] if profiles else "builtin-male"
        _set_guest_active_voice(uid, active)
    return {"ok": True, "deleted": voice_id, "remaining": len(profiles), "active_voice_id": active}

@app.get("/public-api/voices/{voice_id}/sample")
def guest_get_voice_sample(voice_id: str, request: Request):
    uid = guest_user(request)
    if voice_id in ("builtin-male", "builtin-female"):
        profile = {"id":voice_id,"name":"Alapértelmezett hang","filename":"builtin_male.wav" if voice_id == "builtin-male" else "builtin_female.wav","builtin":True}
        sample = BUILTIN_VOICES / profile["filename"]
        if not sample.is_file(): raise HTTPException(404, "Az alapértelmezett hangminta nem található.")
        return FileResponse(sample, media_type="audio/wav", filename=profile["filename"])
    profile = next((p for p in _guest_voice_profiles(uid) if p.get("id") == voice_id), None)
    if not profile:
        raise HTTPException(404, "A hangprofil nem található.")
    filename = Path(profile.get("filename", "")).name
    if filename != profile.get("filename", ""):
        raise HTTPException(400, "Érvénytelen hangprofil-fájl.")
    sample = guest_accounts.USERS_DIR / uid / filename
    if not sample.is_file():
        raise HTTPException(404, "A hangminta nem található.")
    return FileResponse(sample, media_type="audio/wav", filename=f"{profile.get('name', 'voice')}.wav")


@app.post("/public-api/voices/{voice_id}/sample")
async def guest_replace_voice_sample(voice_id: str, request: Request, file: UploadFile = File(...)):
    uid = guest_user(request)
    if voice_id in ("builtin-male", "builtin-female"):
        raise HTTPException(403, "Az alapértelmezett hangminták nem cserélhetők.")
    if not sharing.allow_rate(sharing.client_ip(request), "voice_upload", limit=6):
        raise HTTPException(429, "Túl sok hangminta-feltöltés. Próbáld újra később.")
    profiles = _guest_voice_profiles(uid)
    profile = next((p for p in profiles if p.get("id") == voice_id), None)
    if not profile:
        raise HTTPException(404, "A hangprofil nem található.")
    raw = await file.read()
    if len(raw) < 5000 or len(raw) > 25 * 1024 * 1024:
        raise HTTPException(400, "A hangminta 5 KB és 25 MB közötti legyen.")
    suffix = Path(file.filename or "recording.webm").suffix.lower()
    if suffix not in (".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac", ".webm", ".mp4"):
        suffix = ".audio"
    source = DATA / f"guest_replace_{uuid.uuid4().hex}{suffix}"
    converted = DATA / f"guest_voice_replace_{uuid.uuid4().hex}.wav"
    source.write_bytes(raw)
    try:
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        result = subprocess.run([ffmpeg, "-y", "-i", str(source), "-vn", "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le", str(converted)], capture_output=True, text=True, timeout=90)
        if result.returncode != 0 or not converted.exists():
            raise ValueError(result.stderr[-500:])
        import soundfile as sf
        info = sf.info(str(converted))
        if info.duration < 4 or info.duration > 600:
            raise HTTPException(400, "A felvétel 4-600 másodperc közötti legyen.")
        filename = Path(profile.get("filename", "")).name
        if filename != profile.get("filename", ""):
            raise HTTPException(400, "Érvénytelen hangprofil-fájl.")
        target = guest_accounts.USERS_DIR / uid / filename
        if not target.is_file():
            raise HTTPException(404, "A korábbi hangminta nem található.")
        replacement = target.with_name(f".{target.stem}.replacement.wav")
        converted.replace(replacement)
        replacement.replace(target)
        profile["duration"] = round(info.duration, 1)
        profile["updated_at"] = __import__("datetime").datetime.now().isoformat()
        _write_guest_voice_profiles(uid, profiles)
        return {"ok": True, "voice": profile, "duration": profile["duration"]}
    except HTTPException:
        raise
    except Exception as exc:
        print(f"Guest voice replacement failed: {type(exc).__name__}: {exc}", flush=True)
        raise HTTPException(400, "A hangminta feldolgozása sikertelen. Ellenőrizd a fájlt, majd próbáld újra.") from exc
    finally:
        source.unlink(missing_ok=True)
        converted.unlink(missing_ok=True)


@app.post("/public-api/voice")
async def guest_upload_voice(request: Request, file: UploadFile = File(...), name: str = Form("Saj\u00e1t hang")):
    uid = guest_user(request)
    if not sharing.allow_rate(sharing.client_ip(request), "voice_upload", limit=6):
        raise HTTPException(429, "T\u00fal sok hangminta-felt\u00f6lt\u00e9s. Pr\u00f3b\u00e1ld \u00fajra k\u00e9s\u0151bb.")
    profiles = _guest_voice_profiles(uid)
    if len(profiles) >= 3:
        raise HTTPException(409, "Egy fi\u00f3khoz legfeljebb 3 hangprofil tartozhat. T\u00f6r\u00f6lj egyet \u00faj profil l\u00e9trehoz\u00e1s\u00e1hoz.")
    name = name.strip()[:40]
    if not name:
        raise HTTPException(400, "Adj nevet a hangprofilnak.")
    raw = await file.read()
    if len(raw) < 5000 or len(raw) > 25 * 1024 * 1024:
        raise HTTPException(400, "A hangminta 5 KB \u00e9s 25 MB k\u00f6z\u00f6tti legyen.")
    suffix = Path(file.filename or "recording.webm").suffix.lower()
    if suffix not in (".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac", ".webm", ".mp4"):
        suffix = ".audio"
    source = DATA / f"guest_upload_{uuid.uuid4().hex}{suffix}"
    converted = DATA / f"guest_voice_{uuid.uuid4().hex}.wav"
    source.write_bytes(raw)
    try:
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        result = subprocess.run([ffmpeg, "-y", "-i", str(source), "-vn", "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le", str(converted)], capture_output=True, text=True, timeout=90)
        if result.returncode != 0 or not converted.exists():
            raise ValueError(result.stderr[-500:])
        import soundfile as sf
        info = sf.info(str(converted))
        if info.duration < 4 or info.duration > 600:
            raise HTTPException(400, "A felv\u00e9tel 4-600 m\u00e1sodperc k\u00f6z\u00f6tti legyen.")
        profiles = _guest_voice_profiles(uid)
        if len(profiles) >= 3:
            raise HTTPException(409, "Egy fiókhoz legfeljebb 3 hangprofil tartozhat.")
        voice_id = uuid.uuid4().hex
        filename = f"voice_{voice_id}.wav"
        folder = guest_accounts.USERS_DIR / uid
        folder.mkdir(parents=True, exist_ok=True)
        converted.replace(folder / filename)
        profile = {"id": voice_id, "name": name, "filename": filename, "duration": round(info.duration, 1),
                   "created_at": __import__("datetime").datetime.now().isoformat()}
        profiles.append(profile)
        _write_guest_voice_profiles(uid, profiles)
        _set_guest_active_voice(uid, voice_id)
        return {"ok": True, "duration": round(info.duration, 1), "voice": profile,
                "active_voice_id": voice_id, "remaining_slots": 3 - len(profiles)}
    except HTTPException:
        raise
    except Exception as exc:
        print(f"Guest voice upload failed: {type(exc).__name__}: {exc}", flush=True)
        raise HTTPException(400, "A hangminta feldolgozása sikertelen. Ellenőrizd a fájlt, majd próbáld újra.") from exc
    finally:
        source.unlink(missing_ok=True)
        converted.unlink(missing_ok=True)


@app.post("/public-api/voice/sections")
async def guest_upload_voice_sections(request: Request, files: list[UploadFile] = File(...), name: str = Form("Saját hang")):
    uid = guest_user(request)
    if not sharing.allow_rate(sharing.client_ip(request), "voice_upload", limit=6):
        raise HTTPException(429, "Túl sok hangminta-feltöltés. Próbáld újra később.")
    profiles = _guest_voice_profiles(uid)
    if len(profiles) >= 3:
        raise HTTPException(409, "Egy fiókhoz legfeljebb 3 hangprofil tartozhat.")
    if len(files) != 6:
        raise HTTPException(400, "A hangprofilhoz mind a 6 szekció felvétele szükséges.")
    name = name.strip()[:40]
    if not name:
        raise HTTPException(400, "Adj nevet a hangprofilnak.")
    sources = []
    converted = DATA / f"guest_voice_sections_{uuid.uuid4().hex}.wav"
    try:
        total_bytes = 0
        for index, upload in enumerate(files):
            raw = await upload.read()
            total_bytes += len(raw)
            if len(raw) < 1000:
                raise HTTPException(400, f"A {index + 1}. szekció felvétele üres vagy túl rövid.")
            if total_bytes > 25 * 1024 * 1024:
                raise HTTPException(400, "A felvételek összmérete legfeljebb 25 MB lehet.")
            suffix = Path(upload.filename or "recording.webm").suffix.lower()
            if suffix not in (".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac", ".webm", ".mp4"):
                suffix = ".audio"
            source = DATA / f"guest_section_{uuid.uuid4().hex}{suffix}"
            source.write_bytes(raw)
            sources.append(source)
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        args = [ffmpeg, "-y"]
        for source in sources:
            args += ["-i", str(source)]
        filters = []
        labels = []
        for index in range(len(sources)):
            filters.append(f"[{index}:a]aresample=24000,aformat=sample_fmts=s16:channel_layouts=mono[a{index}]")
            labels.append(f"[a{index}]")
        filters.append("".join(labels) + f"concat=n={len(sources)}:v=0:a=1[out]")
        args += ["-filter_complex", ";".join(filters), "-map", "[out]", "-c:a", "pcm_s16le", str(converted)]
        result = subprocess.run(args, capture_output=True, text=True, timeout=180)
        if result.returncode != 0 or not converted.exists():
            raise ValueError(result.stderr[-700:])
        import soundfile as sf
        info = sf.info(str(converted))
        if info.duration < 4 or info.duration > 600:
            raise HTTPException(400, "Az összefűzött felvétel 4-600 másodperc közötti legyen.")
        voice_id = uuid.uuid4().hex
        filename = f"voice_{voice_id}.wav"
        folder = guest_accounts.USERS_DIR / uid
        folder.mkdir(parents=True, exist_ok=True)
        converted.replace(folder / filename)
        profile = {"id": voice_id, "name": name, "filename": filename, "duration": round(info.duration, 1),
                   "created_at": __import__("datetime").datetime.now().isoformat(), "sections": len(files)}
        profiles.append(profile)
        _write_guest_voice_profiles(uid, profiles)
        _set_guest_active_voice(uid, voice_id)
        return {"ok": True, "duration": round(info.duration, 1), "voice": profile,
                "active_voice_id": voice_id, "remaining_slots": 3 - len(profiles)}
    except HTTPException:
        raise
    except Exception as exc:
        print(f"Guest voice sections failed: {type(exc).__name__}: {exc}", flush=True)
        raise HTTPException(400, "A hangfelvételek összefűzése sikertelen. Ellenőrizd a fájlokat, majd próbáld újra.") from exc
    finally:
        for source in sources:
            source.unlink(missing_ok=True)
        converted.unlink(missing_ok=True)
@app.post("/public-api/stories")
def guest_save_story(payload: dict, request: Request):
    uid=guest_user(request)
    if not sharing.allow_rate(sharing.client_ip(request), "save_story", limit=30):
        raise HTTPException(429, "Túl sok mentett mese. Próbáld újra később.")
    body=str(payload.get("body","")).strip()
    if len(body)<2 or len(body)>12000: raise HTTPException(400,"Érvénytelen meseszöveg.")
    sid=guest_accounts.add_story(uid,str(payload.get("title","Mese"),)[:180],body,payload.get("audio_filename"))
    return {"ok":True,"id":sid}

@app.get("/public-api/stories")
def guest_list_stories(request: Request):
    return {"stories":guest_accounts.list_stories(guest_user(request))}

@app.delete("/public-api/stories/{story_id}")
def guest_delete_story(story_id: str, request: Request):
    if not guest_accounts.delete_story(guest_user(request),story_id): raise HTTPException(404,"A mese nem található.")
    return {"ok":True}

@app.get("/public-api/audio-download/{filename}")
def public_audio_download(filename: str, request: Request, token: str = ""):
    uid=guest_accounts.user_for_token(token or request.cookies.get(GUEST_COOKIE, ""))
    if not uid: raise HTTPException(401,"Bejelentkezés szükséges.")
    if not guest_accounts.owns_audio(uid,filename): raise HTTPException(404,"A hangfájl nem található a fiókodban.")
    if not filename.endswith(".wav") or Path(filename).name!=filename: raise HTTPException(404,"Nem található.")
    path=OUTPUT/filename
    if not path.is_file(): raise HTTPException(404,"Nem található.")
    return FileResponse(path,media_type="audio/wav",filename=filename,headers={"Content-Disposition":f'attachment; filename="{filename}"'})
