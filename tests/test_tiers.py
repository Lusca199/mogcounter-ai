import unittest
from utils.tiers import (
    get_aura_tier,
    SHOP_ITEMS,
    calculate_mog_steal,
    calculate_duel_tax,
    calculate_transfer_tax,
    calculate_daily_reward,
)


class TestTiersAndCalculations(unittest.TestCase):
    def test_get_aura_tier_boundaries(self):
        # Sovereign: >= 100
        self.assertEqual(get_aura_tier(150)["key"], "sovereign")
        self.assertEqual(get_aura_tier(100)["key"], "sovereign")
        # Apex: 50..99
        self.assertEqual(get_aura_tier(99)["key"], "apex")
        self.assertEqual(get_aura_tier(50)["key"], "apex")
        # Ascendant: 15..49
        self.assertEqual(get_aura_tier(49)["key"], "ascendant")
        self.assertEqual(get_aura_tier(15)["key"], "ascendant")
        # Contender: 1..14
        self.assertEqual(get_aura_tier(14)["key"], "contender")
        self.assertEqual(get_aura_tier(1)["key"], "contender")
        # Neutral: 0
        self.assertEqual(get_aura_tier(0)["key"], "neutral")
        # Subzero: -1..-19
        self.assertEqual(get_aura_tier(-1)["key"], "subzero")
        self.assertEqual(get_aura_tier(-19)["key"], "subzero")
        # Obliterated: <= -20
        self.assertEqual(get_aura_tier(-20)["key"], "obliterated")
        self.assertEqual(get_aura_tier(-100)["key"], "obliterated")

    def test_shop_items(self):
        expected = ["shield", "crit_charm", "lucky_coin"]
        for key in expected:
            self.assertIn(key, SHOP_ITEMS)
            item = SHOP_ITEMS[key]
            self.assertIn("name", item)
            self.assertIn("price", item)
            self.assertIsInstance(item["price"], int)
            self.assertGreater(item["price"], 0)

    def test_calculate_mog_steal(self):
        # diff < 5 -> base 1
        self.assertEqual(calculate_mog_steal(10, 12, crit=False), 1)
        self.assertEqual(calculate_mog_steal(10, 12, crit=True), 2)
        # diff 5..9 -> base 2
        self.assertEqual(calculate_mog_steal(10, 15, crit=False), 2)
        self.assertEqual(calculate_mog_steal(10, 15, crit=True), 4)
        # diff >= 10 -> base 3
        self.assertEqual(calculate_mog_steal(10, 20, crit=False), 3)
        self.assertEqual(calculate_mog_steal(10, 20, crit=True), 6)

    def test_calculate_duel_tax(self):
        tax, net = calculate_duel_tax(100)
        self.assertEqual(tax, 5)
        self.assertEqual(net, 95)

    def test_calculate_transfer_tax(self):
        # < 20 -> 0 tax
        tax, net = calculate_transfer_tax(15)
        self.assertEqual(tax, 0)
        self.assertEqual(net, 15)

        # >= 20 -> >= 1 tax (5%)
        tax, net = calculate_transfer_tax(100)
        self.assertEqual(tax, 5)
        self.assertEqual(net, 95)

    def test_calculate_daily_reward(self):
        self.assertEqual(calculate_daily_reward(1), 3)
        self.assertEqual(calculate_daily_reward(2), 4)
        self.assertEqual(calculate_daily_reward(6), 8)
        self.assertEqual(calculate_daily_reward(10), 8)


if __name__ == "__main__":
    unittest.main()
