import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import app

class GuestVoiceProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.users = Path(self.temp.name)
        self.users_patch = patch.object(app.guest_accounts, "USERS_DIR", self.users)
        self.users_patch.start()
    def tearDown(self):
        self.users_patch.stop()
        self.temp.cleanup()
    def _add_profile(self, user_id, voice_id, filename):
        folder = self.users / user_id
        folder.mkdir(parents=True, exist_ok=True)
        (folder / filename).write_bytes(b"voice sample")
        profiles = app._guest_voice_profiles(user_id)
        profiles.append({"id": voice_id, "name": voice_id, "filename": filename})
        app._write_guest_voice_profiles(user_id, profiles)
    def test_legacy_single_voice_is_migrated_without_data_loss(self):
        folder = self.users / "legacy-user"
        folder.mkdir()
        original = folder / "voice.wav"
        original.write_bytes(b"legacy recording")
        profiles = app._guest_voice_profiles("legacy-user")
        self.assertEqual(len(profiles), 1)
        self.assertEqual(profiles[0]["id"], "default")
        self.assertEqual(original.read_bytes(), b"legacy recording")
        path, profile = app._voice_path(guest_id="legacy-user")
        self.assertEqual(path, original)
        self.assertEqual(profile["id"], "default")
    def test_profiles_and_active_selection_are_account_scoped(self):
        self._add_profile("user-a", "voice-a", "a.wav")
        self._add_profile("user-b", "voice-b", "b.wav")
        app._set_guest_active_voice("user-a", "voice-a")
        app._set_guest_active_voice("user-b", "voice-b")
        path_a, _ = app._voice_path(guest_id="user-a")
        path_b, _ = app._voice_path(guest_id="user-b")
        self.assertEqual(path_a.name, "a.wav")
        self.assertEqual(path_b.name, "b.wav")
        self.assertNotEqual(path_a.parent, path_b.parent)
    def test_sample_download_is_scoped_to_the_authenticated_account(self):
        self._add_profile("owner", "voice-a", "a.wav")
        with patch.object(app, "guest_user", return_value="owner"):
            response = app.guest_get_voice_sample("voice-a", SimpleNamespace())
        self.assertEqual(Path(response.path).read_bytes(), b"voice sample")
        with patch.object(app, "guest_user", return_value="other-user"):
            with self.assertRaises(app.HTTPException) as raised:
                app.guest_get_voice_sample("voice-a", SimpleNamespace())
        self.assertEqual(raised.exception.status_code, 404)

    def test_upload_rejects_a_fourth_profile(self):
        for index in range(3):
            self._add_profile("three-profiles", f"voice-{index}", f"{index}.wav")
        class UnusedUpload:
            filename = "sample.wav"
            async def read(self):
                raise AssertionError("Upload must be rejected before reading the file")
        with patch.object(app, "guest_user", return_value="three-profiles"), \
             patch.object(app.sharing, "client_ip", return_value="127.0.0.1"), \
             patch.object(app.sharing, "allow_rate", return_value=True):
            with self.assertRaises(app.HTTPException) as raised:
                asyncio.run(app.guest_upload_voice(SimpleNamespace(), UnusedUpload(), "Fourth"))
        self.assertEqual(raised.exception.status_code, 409)
        self.assertEqual(len(app._guest_voice_profiles("three-profiles")), 3)

if __name__ == "__main__":
    unittest.main()