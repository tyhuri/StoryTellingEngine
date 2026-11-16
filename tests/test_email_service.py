import os
import unittest
from unittest.mock import patch

import email_service


class EmailDeliveryIsolationTests(unittest.TestCase):
    def test_development_email_is_disabled_by_default(self):
        env = {"STE_ENV": "development", "BREVO_API_KEY": "test-key", "BREVO_SENDER_EMAIL": "sender@example.com"}
        with patch.dict(os.environ, env, clear=True):
            self.assertFalse(email_service.enabled())
            self.assertFalse(email_service.configured())
            with self.assertRaisesRegex(RuntimeError, "disabled in development"):
                email_service.send_email("to@example.com", "subject", "html", "text")

    def test_development_email_can_be_explicitly_enabled(self):
        env = {"STE_ENV": "development", "STE_EMAIL_ENABLED": "true", "BREVO_API_KEY": "test-key", "BREVO_SENDER_EMAIL": "sender@example.com"}
        with patch.dict(os.environ, env, clear=True):
            self.assertTrue(email_service.enabled())
            self.assertTrue(email_service.configured())

    def test_production_email_is_enabled_by_default(self):
        env = {"STE_ENV": "production", "BREVO_API_KEY": "test-key", "BREVO_SENDER_EMAIL": "sender@example.com"}
        with patch.dict(os.environ, env, clear=True):
            self.assertTrue(email_service.enabled())
            self.assertTrue(email_service.configured())


class EmailTemplateLanguageTests(unittest.TestCase):
    @patch.dict(os.environ, {"APP_PUBLIC_URL": "https://story.tyhuri.hu"})
    @patch("email_service.send_email")
    def test_verification_email_is_hungarian_and_uses_ste_domain(self, send_email):
        email_service.send_verification("recipient@example.com", "verify-token")
        recipient, subject, html_content, text_content = send_email.call_args.args

        self.assertEqual(recipient, "recipient@example.com")
        self.assertIn("e-mail-cím megerősítése", subject.lower())
        self.assertIn("Szia!", html_content)
        self.assertIn("E-mail-cím megerősítése", html_content)
        self.assertIn("24 óráig érvényes", html_content)
        self.assertIn("https://story.tyhuri.hu/guest?verify=verify-token", text_content)
        self.assertIn("24 óráig érvényes", text_content)

    @patch.dict(os.environ, {"APP_PUBLIC_URL": "https://story.tyhuri.hu"})
    @patch("email_service.send_email")
    def test_password_reset_email_is_hungarian_and_uses_ste_domain(self, send_email):
        email_service.send_password_reset("recipient@example.com", "reset-token")
        recipient, subject, html_content, text_content = send_email.call_args.args

        self.assertEqual(recipient, "recipient@example.com")
        self.assertIn("jelszó visszaállítása", subject.lower())
        self.assertIn("Jelszó-visszaállítást kértél", html_content)
        self.assertIn("Új jelszó beállítása", html_content)
        self.assertIn("30 percig érvényes", html_content)
        self.assertIn("https://story.tyhuri.hu/guest?reset=reset-token", text_content)
        self.assertIn("csak egyszer használható", text_content)


if __name__ == "__main__":
    unittest.main()
