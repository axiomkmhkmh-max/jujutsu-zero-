import unittest
from jjk import panel
from jjk.gacha import Game8

class PanelTest(unittest.TestCase):
    def test_reset_and_log_channel(self):
        g = Game8(":memory:")
        panel.setup(g)
        g.register(1, "a")
        g.confirm(1)
        panel.set_log_channel(g, 9, -100123)
        self.assertEqual(panel.log_channel(g), -100123)
        panel.reset(g, 9, 1)
        self.assertIsNone(g.player(1))
        self.assertFalse(g.register(1, "a")["confirmed"])

if __name__ == "__main__":
    unittest.main()
