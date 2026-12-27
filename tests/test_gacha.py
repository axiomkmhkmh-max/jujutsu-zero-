import unittest
from jjk.gacha import TECH_ODDS, TIERS, Game8

class GachaTest(unittest.TestCase):
    def test_odds_add_up(self):
        self.assertEqual(sum(t[3] for t in TIERS.values()), 100)
        for tier, info in TIERS.items():
            self.assertEqual(sum(pc for t, pc in TECH_ODDS.values() if t == tier), info[3])

    def test_draw_is_saved_and_changes_only_on_reroll(self):
        g = Game8(":memory:")
        first = g.register(1, "a")
        self.assertEqual((first["spirit"], first["relic"]), (g.player(1)["spirit"], g.player(1)["relic"]))
        g.reroll(1, 1)
        self.assertEqual(g.db.execute("SELECT COUNT(*) FROM gacha").fetchone()[0], 2)

if __name__ == "__main__":
    unittest.main()
