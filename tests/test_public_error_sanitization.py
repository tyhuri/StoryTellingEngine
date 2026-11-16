import unittest
from fastapi import HTTPException

import app


class PublicErrorSanitizationTests(unittest.TestCase):
    def test_server_error_detail_is_replaced_with_safe_message(self):
        original = HTTPException(502, "C:\\private\\project\\model-cache\\traceback")
        safe = app._public_error(original, "A mese most nem készíthető el. Próbáld újra később.", 502)
        self.assertEqual(safe.status_code, 502)
        self.assertEqual(safe.detail, "A mese most nem készíthető el. Próbáld újra később.")
        self.assertNotIn("private", safe.detail)
        self.assertNotIn("traceback", safe.detail)

    def test_client_validation_error_is_preserved(self):
        original = HTTPException(400, "Érvénytelen meseszöveg.")
        safe = app._public_error(original, "Általános hiba.", 502)
        self.assertIs(safe, original)

    def test_unexpected_exception_uses_safe_fallback(self):
        original = RuntimeError("C:\\private\\ffmpeg.exe: diagnostic output")
        safe = app._public_error(original, "A hangminta feldolgozása sikertelen.", 400)
        self.assertEqual(safe.status_code, 400)
        self.assertEqual(safe.detail, "A hangminta feldolgozása sikertelen.")
        self.assertNotIn("ffmpeg", safe.detail)

    def test_recovery_action_does_not_expose_process_error_details(self):
        from unittest.mock import patch
        from urllib.error import URLError

        with (
            patch.object(app, "GEMINI_API_KEY", ""),
            patch.object(app.shutil, "which", return_value="C:\\private\\ollama.exe"),
            patch.object(app.urllib.request, "urlopen", side_effect=URLError("C:\\private\\ollama.log")),
            patch.object(app.subprocess, "Popen", side_effect=OSError("C:\\private\\ollama.exe: access denied")),
        ):
            result = app.recover_services()

        failure = next(action for action in result["actions"] if "újraindítása nem sikerült" in action)
        self.assertEqual(failure, "Az Ollama újraindítása nem sikerült. Ellenőrizd a szolgáltatás naplóját.")
        self.assertNotIn("private", failure)
        self.assertNotIn("access denied", failure)

    def test_gemini_fallback_does_not_return_or_log_api_key(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from urllib.error import HTTPError

        secret = "TEST_ONLY_API_KEY_DO_NOT_LOG"
        error = HTTPError(
            f"https://example.invalid/generate?key={secret}",
            403,
            "forbidden",
            hdrs=None,
            fp=None,
        )
        output = StringIO()
        with redirect_stdout(output):
            message = app._gemini_fallback_message(error)

        self.assertIn("helyi Ollama", message)
        self.assertNotIn(secret, message)
        self.assertNotIn(secret, output.getvalue())
        self.assertIn("HTTP 403", output.getvalue())


if __name__ == "__main__":
    unittest.main()
