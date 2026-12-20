import asyncio
import unittest

try:
    from web_dashboard.main import (
        _sanitize_bg_url,
        _sanitize_tagline,
        _serialize_card_data,
        api_card_bg,
    )
    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False


class TestDashboardCustomization(unittest.TestCase):
    def test_sanitize_bg_url(self):
        if not FASTAPI_AVAILABLE:
            self.skipTest("fastapi/asyncpg not installed on host environment")

        self.assertEqual(
            _sanitize_bg_url("/api/card/12345/bg?v=10"),
            "/api/card/12345/bg?v=10"
        )
        self.assertEqual(
            _sanitize_bg_url("/api/card/user_abc/bg"),
            "/api/card/user_abc/bg"
        )
        self.assertEqual(
            _sanitize_bg_url("https://example.com/image.webp"),
            "https://example.com/image.webp"
        )
        self.assertEqual(_sanitize_bg_url("http://example.com/image.webp"), "")
        self.assertEqual(_sanitize_bg_url("javascript:alert(1)"), "")
        self.assertEqual(_sanitize_bg_url("/api/card/../../etc/passwd/bg"), "")

    def test_sanitize_tagline(self):
        if not FASTAPI_AVAILABLE:
            self.skipTest("fastapi/asyncpg not installed on host environment")

        self.assertEqual(_sanitize_tagline("PROTOCOLO ZERO"), "PROTOCOLO ZERO")
        self.assertEqual(_sanitize_tagline("  Aura\nSovereign\t "), "Aura Sovereign")
        long_str = "A" * 50
        sanitized = _sanitize_tagline(long_str)
        self.assertEqual(len(sanitized), 28)

    def test_serialize_card_data_color_fallback(self):
        if not FASTAPI_AVAILABLE:
            self.skipTest("fastapi/asyncpg not installed on host environment")

        card_row = {
            "user_id": "123",
            "user_name": "Lucas",
            "aura": 150,  # Sovereign -> #f59e0b
            "card_color": "",
            "custom_color": "",
            "finish": "matte",
            "bg_opacity": "subtle",
            "tagline": "",
        }
        serialized = _serialize_card_data("123", card_row)
        self.assertEqual(serialized["card_color"], "#f59e0b")
        self.assertEqual(serialized["custom_color"], "")

    def test_api_card_bg_none_pool(self):
        if not FASTAPI_AVAILABLE:
            self.skipTest("fastapi/asyncpg not installed on host environment")

        import database

        prev_pool = database.pool
        database.pool = None
        try:
            res = asyncio.run(api_card_bg("nonexistent"))
            self.assertEqual(res.status_code, 404)
        finally:
            database.pool = prev_pool


if __name__ == "__main__":
    unittest.main()
