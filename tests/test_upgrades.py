import unittest
from jjk.core import GameError
from jjk.upgrades import Game7, paginate

class UpgradeTest(unittest.TestCase):
    def setUp(self):
        self.g = Game7(":memory:")
        self.g.register(1, "a")
        self.g.confirm(1)

    def test_earned_reroll_spends_once(self):
        self.assertRaises(GameError, self.g.earned_reroll, 1, 0)
        self.g.db.execute("UPDATE players SET wins=10")
        self.g.earned_reroll(1, 0)
        self.g.confirm(1)
        self.assertRaises(GameError, self.g.earned_reroll, 1, 0)

    def test_heaven_has_no_energy(self):
        self.g.db.execute("UPDATE heaven SET active=1")
        b = self.g.battle(1)
        self.assertRaises(GameError, self.g.act, 1, b["id"], 1, "tech")

    def test_ban_and_pages(self):
        self.g.set_ban(9, 1, True)
        self.assertTrue(self.g.is_banned(1))
        self.g.set_ban(9, 1, False)
        self.assertFalse(self.g.is_banned(1))
        self.assertEqual(paginate(list(range(14)), -1), ([12, 13], 2, 3))

if __name__ == "__main__":
    unittest.main()
