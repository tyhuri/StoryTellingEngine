import unittest
from types import SimpleNamespace

import sharing


class SharingSecurityTests(unittest.TestCase):
    def setUp(self):
        with sharing.LOCK:
            sharing._rate_windows.clear()
            sharing._rate_last_prune = 0.0

    def test_forwarded_ip_is_trusted_only_from_loopback_proxy(self):
        proxied = SimpleNamespace(
            client=SimpleNamespace(host="127.0.0.1"),
            headers={"cf-connecting-ip": "203.0.113.7"},
        )
        direct = SimpleNamespace(
            client=SimpleNamespace(host="192.168.1.44"),
            headers={"cf-connecting-ip": "198.51.100.9"},
        )
        self.assertEqual(sharing.client_ip(proxied), "203.0.113.7")
        self.assertTrue(sharing.is_cloudflare_request(proxied))
        self.assertEqual(sharing.client_ip(direct), "192.168.1.44")
        self.assertFalse(sharing.is_cloudflare_request(direct))

    def test_public_peer_is_not_treated_as_lan_even_with_spoofed_header(self):
        public = SimpleNamespace(
            client=SimpleNamespace(host="8.8.8.8"),
            headers={"cf-connecting-ip": "203.0.113.7"},
        )
        self.assertFalse(sharing.is_lan_request(public))
        self.assertFalse(sharing.is_cloudflare_request(public))
        self.assertEqual(sharing.client_ip(public), "8.8.8.8")

    def test_private_lan_peer_is_allowed(self):
        lan = SimpleNamespace(
            client=SimpleNamespace(host="192.168.1.44"),
            headers={},
        )
        self.assertTrue(sharing.is_lan_request(lan))

    def test_rate_limit_rejects_after_limit(self):
        self.assertTrue(sharing.allow_rate("203.0.113.7", "login", limit=2))
        self.assertTrue(sharing.allow_rate("203.0.113.7", "login", limit=2))
        self.assertFalse(sharing.allow_rate("203.0.113.7", "login", limit=2))

    def test_rate_limit_buckets_are_separated_by_action_and_ip(self):
        self.assertTrue(sharing.allow_rate("203.0.113.7", "login", limit=1))
        self.assertTrue(sharing.allow_rate("203.0.113.7", "register", limit=1))
        self.assertTrue(sharing.allow_rate("203.0.113.8", "login", limit=1))

    def test_expired_rate_windows_are_pruned(self):
        with sharing.LOCK:
            sharing._rate_windows[("old-ip", "old-action")] = [1.0]
            sharing._rate_last_prune = 0.0
        self.assertTrue(sharing.allow_rate("new-ip", "new-action", limit=1, window_seconds=60))
        self.assertNotIn(("old-ip", "old-action"), sharing._rate_windows)

    def test_public_voice_sections_route_is_allowed_through_cloudflare(self):
        import asyncio
        from unittest.mock import patch
        request = SimpleNamespace(
            client=SimpleNamespace(host="127.0.0.1"),
            headers={"cf-connecting-ip": "203.0.113.7"},
            url=SimpleNamespace(path="/public-api/voice/sections"),
        )
        reached = []
        async def call_next(_request):
            reached.append(True)
            return "ok"
        with patch.object(sharing, "is_cloudflare_request", return_value=True), \
             patch.object(sharing, "is_lan_request", return_value=False), \
             patch.object(sharing, "read_state", return_value={"enabled": True}):
            result = asyncio.run(sharing.cloudflare_gate(request, call_next))
        self.assertEqual(result, "ok")
        self.assertEqual(reached, [True])


if __name__ == "__main__":
    unittest.main()
