import hashlib
import secrets
import tempfile
import unittest
from pathlib import Path

import guest_accounts


class PasswordSecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ste-auth-test-")
        self.old_db = guest_accounts.DB
        self.old_users = guest_accounts.USERS_DIR
        guest_accounts.DB = Path(self.temp.name) / "accounts.sqlite3"
        guest_accounts.USERS_DIR = Path(self.temp.name) / "guest_users"
        guest_accounts.USERS_DIR.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        guest_accounts.DB = self.old_db
        guest_accounts.USERS_DIR = self.old_users
        self.temp.cleanup()

    def test_new_guest_password_uses_argon2id_and_rejects_wrong_password(self):
        uid = guest_accounts.register("argon_user", "strong-test-password-123")
        con = guest_accounts.db()
        row = con.execute("SELECT password_scheme,password_hash FROM users WHERE id=?", (uid,)).fetchone()
        con.close()
        self.assertEqual(row["password_scheme"], "argon2id")
        self.assertNotIn(b"strong-test-password-123", row["password_hash"])
        self.assertEqual(guest_accounts.login("argon_user", "strong-test-password-123"), uid)
        with self.assertRaises(ValueError):
            guest_accounts.login("argon_user", "incorrect-password")

    def test_legacy_pbkdf2_hash_is_upgraded_after_successful_login(self):
        salt = secrets.token_bytes(16)
        legacy = hashlib.pbkdf2_hmac("sha256", b"legacy-password-123", salt, 310000)
        con = guest_accounts.db()
        con.execute("INSERT INTO users(id,username,salt,password_hash,created,password_scheme) VALUES(?,?,?,?,?,'pbkdf2')",
                    ("legacy-id", "legacy_user", salt, legacy, 1.0))
        con.commit()
        con.close()
        self.assertEqual(guest_accounts.login("legacy_user", "legacy-password-123"), "legacy-id")
        con = guest_accounts.db()
        scheme = con.execute("SELECT password_scheme FROM users WHERE id='legacy-id'").fetchone()[0]
        con.close()
        self.assertEqual(scheme, "argon2id")

    def test_admin_password_is_argon2id_and_sessions_are_revocable(self):
        guest_accounts.provision_admin("owner@example.com", "admin-test-password-123")
        token = guest_accounts.admin_login("OWNER@example.com", "admin-test-password-123")
        self.assertEqual(guest_accounts.admin_for_token(token)["email"], "owner@example.com")
        guest_accounts.revoke_admin_session(token)
        self.assertIsNone(guest_accounts.admin_for_token(token))

    def test_password_policy_is_12_to_128_characters(self):
        with self.assertRaises(ValueError):
            guest_accounts.register("short_user", "too-short")
        with self.assertRaises(ValueError):
            guest_accounts.register("long_user", "x" * 129)


if __name__ == "__main__":
    unittest.main()
