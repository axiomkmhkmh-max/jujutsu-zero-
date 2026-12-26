import unittest
from jjk import pack1
from jjk.content import validate
from jjk.warcore import PRIZE, WEEK, Game6

class WarTest(unittest.TestCase):
    def test_prize_once_after_week_ends(self):
        now = [10]
        g = Game6(":memory:", clock=lambda: now[0])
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

    def test_pack_is_valid(self):
        report = validate()
        self.assertEqual((report["items"], report["dungeons"], report["errors"]), (28, 11, []))

if __name__ == "__main__":
    unittest.main()
