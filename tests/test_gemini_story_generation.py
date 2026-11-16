import io
import json
import unittest
from unittest.mock import patch

from fastapi import HTTPException

import app


class GeminiStoryGenerationTests(unittest.TestCase):
    def setUp(self):
        self.payload = app.StoryRequest(theme="A kíváncsi sün", language="hu", age="3-5", length="short")

    def generate(self):
        try:
            return 200, app.create_story(self.payload)
        except HTTPException as exc:
            return exc.status_code, {"detail": exc.detail}

    @staticmethod
    def gemini_response(text):
        return io.BytesIO(json.dumps({"candidates": [{"content": {"parts": [{"text": text}]}}]}).encode())

    def gemini_config(self, key="test-key"):
        return (
            patch.object(app, "STORY_PROVIDER", "gemini"),
            patch.object(app, "GEMINI_MODEL", "gemini-test-model"),
            patch.object(app, "GEMINI_API_KEY", key),
        )

    def test_success_contract_and_no_ollama_call(self):
        patches = self.gemini_config()
        with patches[0], patches[1], patches[2], patch("app.urllib.request.urlopen", return_value=self.gemini_response("A sün és a csillag\n\nVolt egyszer egy sün.")) as urlopen:
            status, result = self.generate()
        self.assertEqual(status, 200)
        self.assertEqual(result["story"], "A sün és a csillag\n\nVolt egyszer egy sün.")
        self.assertEqual(result["provider"], "gemini")
        self.assertEqual(result["model"], "gemini-test-model")
        self.assertEqual(result["characters"], len(result["story"]))
        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_header("X-goog-api-key"), "test-key")
        self.assertNotIn("test-key", request.full_url)

    def test_missing_key_returns_configuration_error(self):
        patches = self.gemini_config("")
        with patches[0], patches[1], patches[2], patch("app.urllib.request.urlopen") as urlopen:
            status, result = self.generate()
        self.assertEqual(status, 503)
        self.assertIn("hiányzik", result["detail"])
        urlopen.assert_not_called()

    def test_authentication_failure_is_sanitized_and_does_not_fallback(self):
        error = __import__("urllib.error", fromlist=["HTTPError"]).HTTPError("https://example.test", 401, "Unauthorized", {}, io.BytesIO(b"secret"))
        patches = self.gemini_config()
        with patches[0], patches[1], patches[2], patch("app.urllib.request.urlopen", side_effect=error), patch.object(app.urllib.request, "Request"):
            status, result = self.generate()
        self.assertEqual(status, 502)
        self.assertIn("hitelesítése", result["detail"])
        self.assertNotIn("secret", str(result))

    def test_rate_limit_and_timeout_have_specific_messages(self):
        import urllib.error
        patches = self.gemini_config()
        err429 = urllib.error.HTTPError("https://example.test", 429, "busy", {}, io.BytesIO())
        with patches[0], patches[1], patches[2], patch("app.urllib.request.urlopen", side_effect=err429) as call:
            status, result = self.generate()
        self.assertEqual(status, 502)
        self.assertIn("kvótakorlát", result["detail"])
        self.assertEqual(call.call_count, 3)

        patches = self.gemini_config()
        with patches[0], patches[1], patches[2], patch("app.urllib.request.urlopen", side_effect=TimeoutError()):
            status, result = self.generate()
        self.assertEqual(status, 504)
        self.assertIn("időtúllépés", result["detail"])

    def test_invalid_response_is_reported(self):
        patches = self.gemini_config()
        with patches[0], patches[1], patches[2], patch("app.urllib.request.urlopen", return_value=self.gemini_response(" ")):
            status, result = self.generate()
        self.assertEqual(status, 502)
        self.assertIn("használható mesét", result["detail"])

    def test_transient_server_error_retries_and_malformed_json_is_sanitized(self):
        import urllib.error
        patches = self.gemini_config()
        unavailable = urllib.error.HTTPError("https://example.test", 503, "unavailable", {}, io.BytesIO(b"internal detail"))
        with patches[0], patches[1], patches[2], patch("app.urllib.request.urlopen", side_effect=unavailable) as call:
            status, result = self.generate()
        self.assertEqual(status, 502)
        self.assertEqual(call.call_count, 3)
        self.assertNotIn("internal detail", result["detail"])

        patches = self.gemini_config()
        with patches[0], patches[1], patches[2], patch("app.urllib.request.urlopen", return_value=io.BytesIO(b"not-json")):
            status, result = self.generate()
        self.assertEqual(status, 502)
        self.assertIn("használható mesét", result["detail"])

    def test_qwen_remains_available_by_explicit_provider_selection(self):
        local = io.BytesIO(json.dumps({"message": {"content": "Helyi történet"}}).encode())
        with patch.object(app, "STORY_PROVIDER", "ollama"), patch.object(app, "STORY_MODEL", "qwen-test"), patch("app.urllib.request.urlopen", return_value=local) as urlopen:
            status, result = self.generate()
        self.assertEqual(status, 200)
        self.assertEqual(result["provider"], "ollama")
        self.assertEqual(result["model"], "qwen-test")
        self.assertTrue(urlopen.call_args.args[0].full_url.endswith("/api/chat"))


if __name__ == "__main__":
    unittest.main()
