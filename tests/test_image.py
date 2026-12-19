import unittest
import io
from utils.image import draw_card_sync


class TestImageGeneration(unittest.TestCase):
    def test_draw_card_sync_without_stats(self):
        buf = draw_card_sync(
            user_name="LucasViana",
            aura=75,
            rank=1,
            avatar_bytes=None,
            stats_dict=None,
        )
        self.assertIsInstance(buf, io.BytesIO)
        content = buf.getvalue()
        self.assertTrue(content.startswith(b"\x89PNG\r\n\x1a\n"))

    def test_draw_card_sync_with_full_stats(self):
        stats = {
            "peak_aura": 120,
            "win_streak": 3,
            "best_streak": 5,
            "mogs_given": 10,
            "mogs_received": 2,
            "duels_won": 4,
            "duels_lost": 1,
            "bounty": 50,
            "shield_active": True,
        }
        buf = draw_card_sync(
            user_name="ApexSovereign",
            aura=150,
            rank=3,
            avatar_bytes=None,
            stats_dict=stats,
        )
        self.assertIsInstance(buf, io.BytesIO)
        content = buf.getvalue()
        self.assertTrue(content.startswith(b"\x89PNG\r\n\x1a\n"))


if __name__ == "__main__":
    unittest.main()
