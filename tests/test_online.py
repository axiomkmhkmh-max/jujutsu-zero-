import unittest
from jjk import content
from jjk.core import GameError
from jjk.online import BOSS_HP, Game4

class OnlineTest(unittest.TestCase):
    def setUp(self):
        self.now = 1000.0
        self.g = Game4(":memory:", clock=lambda: self.now)
        for uid in (1, 2):
            self.g.register(uid, f"p{uid}")
            self.g.confirm(uid)

    def test_content_valid(self):
        self.assertEqual(content.validate()["errors"], [])

    def test_boss_cooldown_and_single_payout(self):
        self.g.strike(1)
        self.assertRaises(GameError, self.g.strike, 1)
        coins = self.g.player(1)["coins"]
        self.g.db.execute("UPDATE boss SET hp=1")
        self.assertTrue(self.g.strike(2)[1])
        self.assertGreater(self.g.player(1)["coins"], coins)
        self.assertEqual(self.g.boss()["hp"], BOSS_HP)

    def test_duel_moves_rating(self):
        self.g.duel(1)
        self.assertEqual(sum(r for _, r in self.g.top()), 2000)
        self.assertRaises(GameError, self.g.duel, 1)

if __name__ == "__main__":
    unittest.main()
