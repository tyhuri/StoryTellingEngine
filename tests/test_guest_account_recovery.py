import tempfile
import unittest
from pathlib import Path

import guest_accounts


class GuestAccountRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ste-account-tests-")
        self.old_db = guest_accounts.DB
        self.old_users_dir = guest_accounts.USERS_DIR
        self.old_output_dir = guest_accounts.OUTPUT_DIR
        root = Path(self.temp.name)
        guest_accounts.DB = root / "accounts.sqlite3"
        guest_accounts.USERS_DIR = root / "users"
        guest_accounts.OUTPUT_DIR = root / "output"
        guest_accounts.OUTPUT_DIR.mkdir()

    def tearDown(self):
        guest_accounts.DB = self.old_db
        guest_accounts.USERS_DIR = self.old_users_dir
        guest_accounts.OUTPUT_DIR = self.old_output_dir
        self.temp.cleanup()

    def test_verified_email_and_single_use_password_reset(self):
        user_id = guest_accounts.register("recovery-user", "original-password-123")
        email, verification_token = guest_accounts.set_email(user_id, "Test.User@example.com")
        self.assertEqual(email, "test.user@example.com")
        self.assertFalse(guest_accounts.get_account_email(user_id)["email_verified"])
        self.assertTrue(guest_accounts.verify_email(verification_token))
        self.assertFalse(guest_accounts.verify_email(verification_token))

        session = guest_accounts.new_session(user_id)
        reset = guest_accounts.create_password_reset(email)
        self.assertIsNotNone(reset)
        self.assertTrue(guest_accounts.reset_password(reset[1], "replacement-password-123"))
        self.assertFalse(guest_accounts.reset_password(reset[1], "another-password-123"))
        self.assertEqual(guest_accounts.login("recovery-user", "replacement-password-123"), user_id)
        self.assertIsNone(guest_accounts.user_for_token(session))

    def test_unverified_email_cannot_start_recovery(self):
        user_id = guest_accounts.register("unverified-user", "original-password-123")
        email, _ = guest_accounts.set_email(user_id, "unverified@example.com")
        self.assertIsNone(guest_accounts.create_password_reset(email))

    def test_email_is_unique_and_validated(self):
        first = guest_accounts.register("first-user", "original-password-123")
        second = guest_accounts.register("second-user", "original-password-123")
        guest_accounts.set_email(first, "shared@example.com")
        with self.assertRaises(ValueError):
            guest_accounts.set_email(second, "shared@example.com")
        with self.assertRaises(ValueError):
            guest_accounts.set_email(second, "not-an-email")

    def test_account_deletion_removes_unshared_audio_but_preserves_shared_cache(self):
        owner = guest_accounts.register("delete-owner", "original-password-123")
        other = guest_accounts.register("remaining-owner", "original-password-123")
        user_folder = guest_accounts.USERS_DIR / owner
        user_folder.mkdir(parents=True)
        (user_folder / "voice.wav").write_bytes(b"private voice sample")
        orphaned = guest_accounts.OUTPUT_DIR / "orphaned.wav"
        shared = guest_accounts.OUTPUT_DIR / "shared.wav"
        orphaned.write_bytes(b"owner-only audio")
        shared.write_bytes(b"shared cached audio")
        guest_accounts.add_audio(owner, orphaned.name)
        guest_accounts.add_audio(owner, shared.name)
        guest_accounts.add_audio(other, shared.name)

        self.assertTrue(guest_accounts.delete_user(owner))

        self.assertFalse(user_folder.exists())
        self.assertFalse(orphaned.exists())
        self.assertTrue(shared.exists())
        self.assertFalse(guest_accounts.owns_audio(owner, shared.name))
        self.assertTrue(guest_accounts.owns_audio(other, shared.name))


if __name__ == "__main__":
    unittest.main()
