import unittest
from jjk.core import GameError
from jjk.stage2 import DUNGEONS, Game2

class Stage2Test(unittest.TestCase):
    def setUp(self):
        self.g = Game2(":memory:")
        self.g.register(1, "Yuji")
        self.g.confirm(1)

    def test_shop_no_double_spend(self):
        atk = self.g.player(1)["atk"]
        self.g.buy(1, "knife", 0)
        self.assertRaises(GameError, self.g.buy, 1, "knife", 0)
        self.g.equip(1, "knife")
        self.assertEqual(self.g.player(1)["atk"], atk + 3)
        self.g.sell(1, "knife", 1)
        self.assertEqual((self.g.player(1)["coins"], self.g.player(1)["atk"]), (60, atk))

    def test_dungeon_clear_pays_once(self):
        self.g.db.execute("UPDATE players SET atk=999")
        for _ in DUNGEONS["rain"][2]:
            b = self.g.enter(1, "rain")
            self.g.act(1, b["id"], 1, "attack")
        coins = self.g.player(1)["coins"]
        self.g.settle(1)
        self.assertEqual(self.g.player(1)["coins"], coins)
        self.assertIn("coat", self.g.owned(1))

    def test_name_and_admin(self):
        self.g.rename(1, "  Nobara ")
        self.assertEqual(self.g.player(1)["name"], "Nobara")
        self.g.toggle_item(9, "club")
        self.assertRaises(GameError, self.g.buy, 1, "club", 0)

if __name__ == "__main__":
    unittest.main()
