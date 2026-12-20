import unittest
from utils.tiers import (
    CARD_FINISHES,
    CARD_OPACITIES,
    CARD_OPACITY_ALIASES,
    TAGLINE_MAX_LEN,
)


class TestTiersCustomization(unittest.TestCase):
    def test_card_finishes_catalog(self):
        expected_finishes = ["matte", "anodized", "grid", "halftone"]
        for finish in expected_finishes:
            self.assertIn(finish, CARD_FINISHES)
            self.assertIn("label", CARD_FINISHES[finish])
            self.assertIn("description", CARD_FINISHES[finish])

    def test_card_opacities_and_aliases(self):
        self.assertEqual(CARD_OPACITIES.get("subtle"), 0.16)
        self.assertEqual(CARD_OPACITIES.get("medium"), 0.28)
        self.assertEqual(CARD_OPACITIES.get("bold"), 0.42)

        self.assertEqual(CARD_OPACITY_ALIASES.get("sutil"), "subtle")
        self.assertEqual(CARD_OPACITY_ALIASES.get("media"), "medium")
        self.assertEqual(CARD_OPACITY_ALIASES.get("médio"), "medium")
        self.assertEqual(CARD_OPACITY_ALIASES.get("forte"), "bold")
        self.assertEqual(CARD_OPACITY_ALIASES.get("alta"), "bold")

    def test_tagline_max_len(self):
        self.assertEqual(TAGLINE_MAX_LEN, 28)


if __name__ == "__main__":
    unittest.main()
