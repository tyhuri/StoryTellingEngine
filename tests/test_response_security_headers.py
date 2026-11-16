import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import app


class ResponseSecurityHeaderTests(unittest.TestCase):
    def test_unauthenticated_admin_api_401_has_security_and_no_cache_headers(self):
        with (
            patch.object(app, "IS_PRODUCTION", True),
            patch.object(app, "_maintenance_enabled", return_value=False),
            patch.object(app, "_admin_session", return_value=False),
        ):
            with TestClient(app.app, base_url="https://testserver") as client:
                response = client.get("/api/admin/users")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(response.headers["Referrer-Policy"], "no-referrer")
        self.assertIn("microphone", response.headers["Permissions-Policy"])
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(response.headers["Pragma"], "no-cache")


if __name__ == "__main__":
    unittest.main()
