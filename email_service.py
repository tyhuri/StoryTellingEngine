"""Brevo transactional email delivery for StoryTellingEngine."""
import html
import json
import os
import urllib.error
import urllib.request


def configured():
    return bool(os.environ.get("BREVO_API_KEY", "").strip()
                and os.environ.get("BREVO_SENDER_EMAIL", "noreply@tyhuri.hu").strip())


def send_email(to_email, subject, html_content, text_content):
    api_key = os.environ.get("BREVO_API_KEY", "").strip()
    sender_email = os.environ.get("BREVO_SENDER_EMAIL", "noreply@tyhuri.hu").strip()
    sender_name = os.environ.get("BREVO_SENDER_NAME", "StoryTellingEngine").strip()
    reply_to = os.environ.get("BREVO_REPLY_TO", "").strip()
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
        "StoryTellingEngine - verify your email address",
        f'<p>Hello,</p><p>Verify the email address for your StoryTellingEngine account:</p>'
        f'<p><a href="{safe_url}">Verify email address</a></p>'
        f'<p>This link expires in 24 hours. If you did not request it, ignore this message.</p>',
        f"Verify your email address: {url}\nThis link expires in 24 hours.",
    )


def send_password_reset(to_email, token):
    url = _link("reset", token)
    safe_url = html.escape(url, quote=True)
    send_email(
        to_email,
        "StoryTellingEngine - password reset",
        f'<p>A password reset was requested for your StoryTellingEngine account.</p>'
        f'<p><a href="{safe_url}">Set a new password</a></p>'
        f'<p>This link expires in 30 minutes and can only be used once. '
        f'If you did not request this, ignore this message.</p>',
        f"Set a new password: {url}\nThis link expires in 30 minutes and can only be used once.",
    )
