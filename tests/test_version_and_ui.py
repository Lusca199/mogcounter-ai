import unittest
import re
import asyncio
from pathlib import Path

try:
    import version
except ImportError:
    version = None

try:
    import web_dashboard.main as web_main
    import database
except ImportError:
    web_main = None
    database = None


class TestVersionAndUI(unittest.TestCase):

    def test_version_values_and_pattern(self):
        if version is None:
            self.skipTest("version module not loaded yet")
        
        self.assertEqual(version.VERSION, "1.00")
        self.assertEqual(version.SEASON, 1)
        
        pattern = getattr(version, "VERSION_PATTERN", r"^\d+\.\d{2}[b-z]?$")
        
        valid_cases = ["1.00", "1.00b", "1.01", "1.12c", "2.00"]
        invalid_cases = ["1.0.0", "1.0", "1.00a", "v1.00", "abc"]
        
        for case in valid_cases:
            self.assertTrue(bool(re.match(pattern, case)), f"Expected '{case}' to be valid")
            
        for case in invalid_cases:
            self.assertFalse(bool(re.match(pattern, case)), f"Expected '{case}' to be invalid")

    def test_templates_copy_and_banlist(self):
        templates_dir = Path("/home/viana/mogcounter-ai/web_dashboard/templates")
        
        banned_strings = [
            "Painel de Aura",
            "Ranking de Aura",
            "Eventos no ledger",
            "Top 25 por aura",
            "Ledger recente",
            "registrado no ledger"
        ]
        
        required_strings = {
            "leaderboard.html": ["Ranking", "Top 25"],
            "index.html": ["Ranking"]
        }
        
        for filename, expected_list in required_strings.items():
            filepath = templates_dir / filename
            if not filepath.exists():
                continue
            content = filepath.read_text(encoding="utf-8")
            
            for banned in banned_strings:
                self.assertNotIn(banned, content, f"Found banned string '{banned}' in {filename}")
                
            for expected in expected_list:
                self.assertIn(expected, content, f"Missing expected string '{expected}' in {filename}")

    def test_health_endpoint(self):
        if web_main is None or not hasattr(web_main, "health"):
            self.skipTest("web_dashboard.main.health not available")
            
        prev_pool = getattr(database, "pool", None)
        database.pool = None
        try:
            result = asyncio.run(web_main.health())
            self.assertIsInstance(result, dict)
            if version:
                self.assertEqual(result.get("version"), version.VERSION)
                self.assertEqual(result.get("season"), version.SEASON)
        finally:
            database.pool = prev_pool


if __name__ == "__main__":
    unittest.main()
