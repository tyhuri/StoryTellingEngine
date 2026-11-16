"""Brevo transactional email delivery for StoryTellingEngine."""
import html
import json
import os
import urllib.error
import urllib.request


def enabled():
    """Email is production-only by default; development requires explicit opt-in."""
    override = os.environ.get("STE_EMAIL_ENABLED")
    if override is not None:
        return override.strip().lower() in {"1", "true", "yes", "on"}
    return os.environ.get("STE_ENV", "development").strip().lower() == "production"


def configured():
    return bool(enabled()
                and os.environ.get("BREVO_API_KEY", "").strip()
                and os.environ.get("BREVO_SENDER_EMAIL", "noreply@story.tyhuri.hu").strip())


def send_email(to_email, subject, html_content, text_content):
    if not enabled():
        raise RuntimeError("Email delivery is disabled in development. Set STE_EMAIL_ENABLED=true to enable it explicitly.")
    api_key = os.environ.get("BREVO_API_KEY", "").strip()
    sender_email = os.environ.get("BREVO_SENDER_EMAIL", "noreply@story.tyhuri.hu").strip()
    sender_name = os.environ.get("BREVO_SENDER_NAME", "StoryTellingEngine").strip()
    reply_to = os.environ.get("BREVO_REPLY_TO", "info@story.tyhuri.hu").strip()
    if not api_key:
        raise RuntimeError("Email delivery is not configured: BREVO_API_KEY is missing.")
    if not sender_email:
        raise RuntimeError("Email delivery is not configured: BREVO_SENDER_EMAIL is missing.")

    payload = {
        "sender": {"name": sender_name, "email": sender_email},
        "to": [{"email": to_email}],
        "subject": subject,
        "htmlContent": html_content,
        "textContent": text_content,
    }
    if reply_to:
        payload["replyTo"] = {"email": reply_to}

    request = urllib.request.Request(
        "https://api.brevo.com/v3/smtp/email",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "accept": "application/json",
            "api-key": api_key,
            "content-type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"Brevo email delivery error ({exc.code}): {detail}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Brevo is unreachable: {exc}") from exc


def _link(action, token):
    from urllib.parse import quote
    base = os.environ.get("APP_PUBLIC_URL", "https://story.tyhuri.hu").rstrip("/")
    return f"{base}/guest?{action}={quote(token)}"


def send_verification(to_email, token):
    url = _link("verify", token)
    safe_url = html.escape(url, quote=True)
    send_email(
        to_email,
        "StoryTellingEngine – e-mail-cím megerősítése",
        f'<p>Szia!</p><p>Kérjük, erősítsd meg a StoryTellingEngine-fiókodhoz tartozó e-mail-címet:</p>'
        f'<p><a href="{safe_url}">E-mail-cím megerősítése</a></p>'
        f'<p>A hivatkozás 24 óráig érvényes. Ha nem te kérted, hagyd figyelmen kívül ezt az üzenetet.</p>',
        f"E-mail-cím megerősítése: {url}\nA hivatkozás 24 óráig érvényes.",
    )


def send_password_reset(to_email, token):
    url = _link("reset", token)
    safe_url = html.escape(url, quote=True)
    send_email(
        to_email,
        "StoryTellingEngine – jelszó visszaállítása",
        f'<p>Jelszó-visszaállítást kértél a StoryTellingEngine-fiókodhoz.</p>'
        f'<p><a href="{safe_url}">Új jelszó beállítása</a></p>'
        f'<p>A hivatkozás 30 percig érvényes, és csak egyszer használható. '
        f'Ha nem te kérted, hagyd figyelmen kívül ezt az üzenetet.</p>',
        f"Új jelszó beállítása: {url}\nA hivatkozás 30 percig érvényes, és csak egyszer használható.",
    )
