import unittest
from jjk.core import GameError
from jjk.market import Game5

class MarketTest(unittest.TestCase):
    def setUp(self):
        self.g = Game5(":memory:", clock=lambda: 0)
        for uid in (1, 2):
            self.g.register(uid, f"p{uid}")
            self.g.confirm(uid)
            self.g.db.execute("UPDATE extras SET coins=1000 WHERE user_id=?", (uid,))

    def test_sale_pays_seller_once_with_tax(self):
        self.g.buy(1, "knife", 0)
        self.g.list_item(1, "knife", 100, 1)
        listing = self.g.listings()[0]["id"]
        self.g.take_listing(2, listing)
        self.assertRaises(GameError, self.g.take_listing, 2, listing)
        self.assertEqual((self.g.player(1)["coins"], self.g.player(2)["coins"]), (992, 920))

    def test_craft(self):
        self.g.buy(1, "knife", 0)
        self.g.buy(1, "knife", 1)
        self.g.craft(1, "club", 2)
        self.assertEqual(set(self.g.owned(1)), {"club"})

    def test_event_claim_once(self):
        self.g.event(1)
        self.assertRaises(GameError, self.g.claim, 1)
        self.g.db.execute("UPDATE players SET wins=3 WHERE user_id=1")
        self.g.claim(1)
        self.assertRaises(GameError, self.g.claim, 1)
        self.assertEqual(self.g.player(1)["coins"], 1120)

if __name__ == "__main__":
    unittest.main()
