import random, unittest
from jjk.combat import Game3
from jjk.core import GameError

class CombatTest(unittest.TestCase):
    def setUp(self):
        self.g = Game3(":memory:", random.Random(1))
        self.g.register(1, "Yuji")
        self.g.confirm(1)

    def test_domain_once(self):
        b = self.g.enter(1, "shrine")
        b = self.g.act(1, b["id"], 1, "domain")[0]
        self.assertEqual((self.g.effects(b["id"])["domain"], b["ehp"]), (2, 108))
        self.assertRaises(GameError, self.g.act, 1, b["id"], 2, "domain")

    def test_battle_ends_and_pays_once(self):
        b = self.g.battle(1)
        while b["status"] == "active":
            b = self.g.act(1, b["id"], b["turn"], "attack")[0]
        self.assertEqual((b["status"], self.g.player(1)["wins"]), ("won", 1))
        coins = self.g.player(1)["coins"]
        self.g.settle(1)
        self.assertEqual(self.g.player(1)["coins"], coins)

if __name__ == "__main__":
    unittest.main()
