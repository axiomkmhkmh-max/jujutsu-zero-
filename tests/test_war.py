import unittest
from jjk.online import PRIZE, WEEK, Game4

class WarTest(unittest.TestCase):
    def test_prize_once_after_week_ends(self):
        now = [10]
        g = Game4(":memory:", clock=lambda: now[0])
        g.register(1, "a")
        g.confirm(1)
        g.db.execute("UPDATE extras SET clan='gojo' WHERE user_id=1")
        g.strike(1)
        self.assertFalse(g.claim_war(1))
        now[0] += WEEK
        coins = g.player(1)["coins"]
        self.assertTrue(g.claim_war(1))
        self.assertFalse(g.claim_war(1))
        self.assertEqual(g.player(1)["coins"], coins + PRIZE)

if __name__ == "__main__":
    unittest.main()
