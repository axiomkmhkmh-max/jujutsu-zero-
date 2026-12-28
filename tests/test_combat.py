import random, unittest
from jjk.combat import Game3
from jjk.core import TECHNIQUES, GameError
from jjk.moves import DOMAIN_COST, domain_damage, moveset
from jjk import catalog  # noqa: F401  (loads every technique)

class CombatTest(unittest.TestCase):
    def setUp(self):
        self.g = Game3(":memory:", random.Random(1))
        self.g.register(1, "Yuji")
        self.g.confirm(1)

    def test_domain_once(self):
        b = self.g.enter(1, "shrine")
        start, power, atk = b["ehp"], TECHNIQUES[self.g.player(1)["technique"]][3], self.g.player(1)["atk"]
        b, dealt, taken, _ = self.g.act(1, b["id"], 1, "domain")
        burst, sure_hit = domain_damage(power, atk)
        self.assertEqual((dealt, taken, b["ehp"]), (burst + sure_hit, 0, max(0, start - burst - sure_hit)))
        self.assertGreater(dealt, DOMAIN_COST)
        self.assertRaises(GameError, self.g.act, 1, b["id"], 2, "domain")

    def test_moves_cost_energy_and_are_level_locked(self):
        self.g.db.execute("UPDATE players SET technique='shadows' WHERE user_id=1")
        b = self.g.enter(1, "shrine")
        self.assertRaises(GameError, self.g.act, 1, b["id"], 1, "m9")  # Mahoraga needs level 20
        after, dealt, _, _ = self.g.act(1, b["id"], 1, "m0")
        self.assertEqual(b["ce"] - after["ce"], 12)
        self.assertGreater(dealt, 0)

    def test_every_technique_has_a_move_set(self):
        for key in TECHNIQUES:
            moves, finisher = moveset(key)
            self.assertTrue(moves and finisher[1])
        self.assertEqual(len(moveset("shadows")[0]), 10)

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
