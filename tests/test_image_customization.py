import unittest
import io
from PIL import Image
from utils.image import encode_card_background_webp, draw_card_sync


class TestImageCustomization(unittest.TestCase):
    def test_encode_card_background_webp_valid(self):
        img = Image.new("RGB", (800, 600), color=(10, 20, 30))
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        raw = buf.getvalue()

        webp_bytes, mime = encode_card_background_webp(raw)
        self.assertIsInstance(webp_bytes, bytes)
        self.assertTrue(len(webp_bytes) > 0)
        self.assertEqual(mime, "image/webp")

        # Verifica se o WebP gerado é decodificável e tem dimensões exatas 360x500
        with Image.open(io.BytesIO(webp_bytes)) as decoded:
            self.assertEqual(decoded.size, (360, 500))
            self.assertEqual(decoded.format, "WEBP")

    def test_encode_card_background_webp_invalid(self):
        with self.assertRaises(ValueError):
            encode_card_background_webp(b"not-an-image")
        with self.assertRaises(ValueError):
            encode_card_background_webp(b"")

    def test_draw_card_sync_with_full_prefs(self):
        img = Image.new("RGB", (400, 400), color=(50, 100, 150))
        buf = io.BytesIO()
        img.save(buf, format="WEBP")
        bg_bytes = buf.getvalue()

        stats = {
            "peak_aura": 110,
            "win_streak": 2,
            "best_streak": 4,
            "mogs_given": 8,
            "mogs_received": 1,
            "duels_won": 3,
            "duels_lost": 0,
            "bounty": 25,
            "shield_active": True,
        }
        prefs = {
            "card_color": "#f59e0b",
            "finish": "anodized",
            "bg_opacity": "bold",
            "tagline": "PROTOCOLO ZERO",
        }

        card_buf = draw_card_sync(
            user_name="Lucas Viana",
            aura=95,
            rank=1,
            avatar_bytes=None,
            stats_dict=stats,
            prefs=prefs,
            bg_bytes=bg_bytes,
        )
        self.assertIsInstance(card_buf, io.BytesIO)
        content = card_buf.getvalue()
        self.assertTrue(content.startswith(b"\x89PNG\r\n\x1a\n"))

        # Testa todos os demais finishes para garantir robustez
        for finish_name in ["matte", "grid", "halftone"]:
            prefs["finish"] = finish_name
            cb = draw_card_sync(
                user_name="Tester",
                aura=50,
                rank=2,
                avatar_bytes=None,
                stats_dict=stats,
                prefs=prefs,
                bg_bytes=bg_bytes,
            )
            self.assertTrue(cb.getvalue().startswith(b"\x89PNG\r\n\x1a\n"))


if __name__ == "__main__":
    unittest.main()
