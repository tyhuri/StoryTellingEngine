import array
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import soundfile as sf
from fastapi.testclient import TestClient

import app


class MultipartUploadIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = self.root / "data"
        self.users = self.root / "users"
        self.data.mkdir()
        self.users.mkdir()
        self.client_patches = [
            # Production mode suppresses the development Quick Tunnel startup hook.
            patch.object(app, "IS_PRODUCTION", True),
            patch.object(app, "DATA", self.data),
            patch.object(app.guest_accounts, "USERS_DIR", self.users),
            patch.object(app, "guest_user", return_value="integration-user"),
            patch.object(app.sharing, "is_cloudflare_request", return_value=True),
            patch.object(app.sharing, "read_state", return_value={"enabled": True}),
            patch.object(app.sharing, "client_ip", return_value="203.0.113.10"),
            patch.object(app.sharing, "allow_rate", return_value=True),
            patch.object(app, "_maintenance_enabled", return_value=False),
        ]
        for item in self.client_patches:
            item.start()
        self.client = TestClient(app.app, base_url="https://testserver")

    def tearDown(self):
        self.client.close()
        for item in reversed(self.client_patches):
            item.stop()
        self.temp.cleanup()

    @staticmethod
    def wav_bytes(seconds):
        samples = array.array("h", [0]) * round(16000 * seconds)
        payload = io.BytesIO()
        sf.write(payload, samples, 16000, format="WAV", subtype="PCM_16")
        return payload.getvalue()

    def test_single_file_upload_is_parsed_converted_and_saved_to_user_profile(self):
        response = self.client.post(
            "/public-api/voice",
            data={"name": "Single sample"},
            files={"file": ("sample.wav", self.wav_bytes(5), "audio/wav")},
        )

        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["voice"]["name"], "Single sample")
        saved = self.users / "integration-user" / payload["voice"]["filename"]
        self.assertTrue(saved.is_file())
        self.assertEqual(sf.info(saved).samplerate, 24000)
        self.assertEqual(sf.info(saved).channels, 1)
        self.assertAlmostEqual(sf.info(saved).duration, 5, delta=0.1)
        self.assertFalse(list(self.data.glob("guest_upload_*")))
        self.assertFalse(list(self.data.glob("guest_voice_*")))

    def test_six_section_upload_is_parsed_concatenated_and_saved(self):
        files = [
            ("files", (f"section-{index}.wav", self.wav_bytes(1.2), "audio/wav"))
            for index in range(6)
        ]
        response = self.client.post(
            "/public-api/voice/sections",
            data={"name": "Six sections"},
            files=files,
        )

        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["voice"]["sections"], 6)
        saved = self.users / "integration-user" / payload["voice"]["filename"]
        self.assertTrue(saved.is_file())
        info = sf.info(saved)
        self.assertEqual(info.samplerate, 24000)
        self.assertEqual(info.channels, 1)
        self.assertAlmostEqual(info.duration, 7.2, delta=0.2)
        self.assertFalse(list(self.data.glob("guest_section_*")))
        self.assertFalse(list(self.data.glob("guest_voice_sections_*")))


if __name__ == "__main__":
    unittest.main()
