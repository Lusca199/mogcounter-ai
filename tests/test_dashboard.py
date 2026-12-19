import asyncio
import json
import unittest

try:
    from web_dashboard.main import (
        health,
        api_leaderboard,
        api_card,
        api_ledger,
        _sanitize_hex_color,
        _sanitize_https_url,
    )
    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False


class TestDashboardAndSanitization(unittest.TestCase):
    def test_color_and_url_sanitization(self):
        if not FASTAPI_AVAILABLE:
            self.skipTest("fastapi/asyncpg not installed on host environment")

        self.assertEqual(_sanitize_hex_color("#f59e0b", "#000000"), "#f59e0b")
        self.assertEqual(_sanitize_hex_color("invalid", "#ea580c"), "#ea580c")
        self.assertEqual(
            _sanitize_https_url("https://example.com/avatar.png"),
            "https://example.com/avatar.png",
        )
        self.assertEqual(_sanitize_https_url("http://example.com/avatar.png"), "")
        self.assertEqual(
            _sanitize_https_url('https://example.com/bad "quote.png'), ""
        )

    def test_dashboard_endpoints_with_none_db(self):
        if not FASTAPI_AVAILABLE:
            self.skipTest("fastapi/asyncpg not installed on host environment")

        import database

        prev_pool = database.pool
        database.pool = None
        try:
            health_data = asyncio.run(health())
            self.assertEqual(health_data["status"], "ok")
            self.assertFalse(health_data["db_connected"])

            lb_data = asyncio.run(api_leaderboard())
            self.assertIn("players", lb_data)
            self.assertIn("overview", lb_data)

            card_data = asyncio.run(api_card("999999"))
            self.assertFalse(card_data["found"])
            self.assertIn("tier", card_data)

            ledger_data = asyncio.run(api_ledger())
            self.assertEqual(ledger_data["events"], [])
        finally:
            database.pool = prev_pool


if __name__ == "__main__":
    unittest.main()
