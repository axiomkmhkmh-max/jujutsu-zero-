import random, unittest
from jjk.core import Game, GameError

class CoreTest(unittest.TestCase):
    def setUp(self):
        self.g = Game(":memory:", random.Random(1))
        self.g.register(1, "Yuji")

    def test_reroll_is_idempotent_and_limited(self):
        self.g.reroll(1, 1)
        self.assertRaises(GameError, self.g.reroll, 1, 1)
        self.g.reroll(1, 2); self.g.reroll(1, 3)
        self.assertRaises(GameError, self.g.reroll, 1, 4)

    def test_register_twice_keeps_character(self):
        before = dict(self.g.player(1))
        self.assertEqual(before, dict(self.g.register(1, "Other")))

    def test_fight_needs_confirm(self):
        self.assertRaises(GameError, self.g.battle, 1)

    def test_full_battle_rewards_once(self):
        self.g.confirm(1)
        b = self.g.battle(1)
        while b["status"] == "active":
            turn = b["turn"]
            b = self.g.act(1, b["id"], turn, "attack")[0]
        self.assertEqual((b["status"], self.g.player(1)["wins"]), ("won", 1))
        self.assertRaises(GameError, self.g.act, 1, b["id"], turn, "attack")

    def test_cooldown_and_owner(self):
        self.g.confirm(1)
        b = self.g.battle(1)
        self.assertRaises(GameError, self.g.act, 2, b["id"], 1, "attack")
        b = self.g.act(1, b["id"], 1, "tech")[0]
        if b["status"] == "active":
            self.assertRaises(GameError, self.g.act, 1, b["id"], 2, "tech")

if __name__ == "__main__":
    unittest.main()
