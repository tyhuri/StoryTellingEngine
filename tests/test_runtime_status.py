import io
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

import app


class RuntimeStatusTests(unittest.TestCase):
    def get_gemini_status(self, ollama_models):
        payload = json.dumps({"models": [{"name": name} for name in ollama_models]}).encode("utf-8")

        def fake_urlopen(*args, **kwargs):
            return io.BytesIO(payload)

        with (
            patch.object(app, "GEMINI_API_KEY", "test-key"),
            patch.object(app, "STORY_PROVIDER", "gemini"),
            patch.object(app, "STORY_MODEL", "qwen3:8b"),
            patch.object(app, "GEMINI_MODEL", "gemini-test-model"),
            patch.object(app, "tts", None),
            patch.object(app, "VOICE", Path("__missing_test_voice__.wav")),
            patch.object(app, "_read_voice_profiles", return_value=[]),
            patch("app.urllib.request.urlopen", side_effect=fake_urlopen),
        ):
            return app.status()

    def test_gemini_status_reports_configured_model_without_fallback(self):
        status = self.get_gemini_status(["qwen3:8b"])
        self.assertEqual(status["story_provider"], "gemini")
        self.assertEqual(status["story_model"], "gemini-test-model")
        self.assertIsNone(status["story_fallback_model"])
        self.assertIsNone(status["story_fallback_ready"])

    def test_gemini_status_does_not_report_ollama_fallback(self):
        status = self.get_gemini_status(["other-model"])
        self.assertEqual(status["story_provider"], "gemini")
        self.assertIsNone(status["story_fallback_model"])
        self.assertIsNone(status["story_fallback_ready"])

    def test_recovery_feedback_is_hungarian(self):
        fake_torch = SimpleNamespace(cuda=SimpleNamespace(
            is_available=lambda: True, empty_cache=lambda: None, ipc_collect=lambda: None
        ))
        with (
            patch.object(app, "tts", object()),
            patch.object(app, "GEMINI_API_KEY", "test-key"),
            patch.object(app, "_read_voice_profiles", return_value=[]),
            patch("app.urllib.request.urlopen", side_effect=OSError("offline")),
            patch.dict("sys.modules", {"torch": fake_torch}),
        ):
            result = app.recover_services()
        self.assertIn("Az XTTS-modell felszabadította a memóriát; a következő felolvasáskor újratöltődik.", result["actions"])
        self.assertIn("A GPU gyorsítótára kiürítve.", result["actions"])
        self.assertIn("A mesegenerálás aktív szolgáltatója a Gemini; az Ollama nem szükséges.", result["actions"])
        self.assertIn("Érvényes hangprofilok: 0 db.", result["actions"])

    def test_public_health_is_read_only_and_reachable_without_guest_sharing(self):
        client = TestClient(app.app)
        with patch.object(app.sharing, "is_cloudflare_request", return_value=True), patch.object(
            app.sharing, "read_state", return_value={"enabled": False}
        ):
            response = client.get("/public-api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True, "service": "StoryTellingEngine"})

    def test_public_recovery_is_rate_limited_to_one_attempt_per_120_seconds(self):
        client = TestClient(app.app)
        with (
            patch.object(app.sharing, "is_cloudflare_request", return_value=True),
            patch.object(app.sharing, "read_state", return_value={"enabled": True}),
            patch.object(app.sharing, "client_ip", return_value="203.0.113.10"),
            patch.object(app.sharing, "allow_rate", return_value=True) as allow_rate,
            patch.object(app, "recover_services", return_value={"ok": True, "actions": ["test"]}) as recover,
        ):
            response = client.post("/public-api/recover")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["cooldown_seconds"], 120)
        allow_rate.assert_called_once_with("203.0.113.10", "guest-recovery", limit=1, window_seconds=120)
        recover.assert_called_once()

    def test_public_recovery_returns_429_and_retry_after_when_cooling_down(self):
        client = TestClient(app.app)
        with (
            patch.object(app.sharing, "is_cloudflare_request", return_value=True),
            patch.object(app.sharing, "read_state", return_value={"enabled": True}),
            patch.object(app.sharing, "client_ip", return_value="203.0.113.10"),
            patch.object(app.sharing, "allow_rate", return_value=False),
            patch.object(app, "recover_services") as recover,
        ):
            response = client.post("/public-api/recover")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.headers.get("retry-after"), "120")
        recover.assert_not_called()


if __name__ == "__main__":
    unittest.main()
