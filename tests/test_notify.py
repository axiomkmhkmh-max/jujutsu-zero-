import unittest

from jjk import notify
from jjk.rpg import Game9


class NotifyTest(unittest.TestCase):
    def test_each_player_once_per_version(self):
        g = Game9(":memory:")
        notify.setup(g)
        for uid in (1, 2, 3):
            g.register(uid, "x")
        g.db.execute("INSERT INTO banned VALUES(3)")
        self.assertEqual([u for u, _ in notify.pending(g, "a")], [1, 2])
        notify.mark(g, 1, "a")
        self.assertEqual([u for u, _ in notify.pending(g, "a")], [2])  # resumes after a restart
        notify.mark(g, 2, "a")
        self.assertEqual(notify.pending(g, "a"), [])
        self.assertEqual(len(notify.pending(g, "b")), 2)  # new deploy
        notify.forget(g)
        self.assertEqual(len(notify.pending(g, "a")), 2)
        g.db.close()

    def test_version_is_stable(self):
        self.assertEqual(notify.code_version(), notify.code_version())


if __name__ == "__main__":
    unittest.main()
