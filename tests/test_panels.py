"""Drives the real panels the way a player would: every button on every screen gets pressed."""
import random, unittest

from jjk import catalog, router, screens_admin
from jjk.rpg import Game9
from jjk.stage2 import ITEMS
from jjk.ui import Ctx, REGISTRY, make_cb, parse_cb

GROUP = -1001234567890


class Base(unittest.TestCase):
    def setUp(self):
        self.now = 1_800_000_000.0
        self.g = Game9(":memory:", random.Random(5), clock=lambda: self.now)
        from jjk import panel
        panel.setup(self.g)
        screens_admin.OWNERS.clear()
        screens_admin.OWNERS.add(1)
        for uid in (1, 2, 3):
            self.g.register(uid, f"p{uid}")
            self.g.confirm(uid)
            self.g.db.execute("UPDATE extras SET coins=100000 WHERE user_id=?", (uid,))

    def tearDown(self):
        self.g.db.close()

    def ctx(self, uid, private=True, reply=None):
        return Ctx(self.g, uid, f"p{uid}", uid if private else GROUP, private, reply, "" if private else "گپ")

    def press(self, uid, code, arg="", private=True):
        return router.on_button(self.ctx(uid, private), make_cb(code, str(arg), uid))

    def say(self, uid, text, private=False, reply=None):
        return router.on_text(self.ctx(uid, private, reply), text)


class ContentTest(unittest.TestCase):
    def test_counts_and_unique_names(self):
        s = catalog.summary()
        self.assertEqual(s["items"], 2000)
        self.assertGreater(s["dungeons"], 500)
        self.assertGreater(s["events"], 500)
        self.assertEqual(catalog.validate(), [])


class PanelTest(Base):
    def test_every_button_works(self):
        """Breadth-first over the panels; every produced button must encode, parse and run."""
        for uid in (1, 2):
            for key in list(ITEMS)[::40]:
                self.g.give(uid, key, 4)
        queue, seen, per_code = [("home", "")], set(), {}
        while queue:
            code, arg = queue.pop(0)
            out = self.press(1, code, arg)
            self.assertLess(len(out.text), 4096, (code, arg))
            for row in out.rows or []:
                for label, c, a, public in row:
                    self.assertIn(c, REGISTRY, label)
                    data = make_cb(c, a, 0 if public else 9_999_999_999)
                    self.assertIsNotNone(parse_cb(data, 1))
                    if (c, a) not in seen and per_code.get(c, 0) < 6:
                        seen.add((c, a))
                        per_code[c] = per_code.get(c, 0) + 1
                        queue.append((c, a))
        self.assertGreater(len(per_code), 45)

    def test_every_word_opens_a_screen(self):
        for word, code in router.LOOKUP.items():
            self.now += 1000
            out = self.say(1, word)
            self.assertTrue(out and out.text, word)

    def test_group_chat_is_ignored_and_panels_are_owned(self):
        self.assertIsNone(self.say(1, "سلام بچه‌ها چطورید"))
        out = self.say(1, "پنل")
        self.assertTrue(out.new)
        label, code, arg, public = out.rows[0][0]
        other = router.on_button(self.ctx(2, False), make_cb(code, arg, 1))
        self.assertIn("مال تو نیست", other.alert)
        self.assertIn("قدیمی", router.on_button(self.ctx(1), "exp::1:bad").alert)

    def test_new_player_can_register_inside_a_group(self):
        out = self.say(77, "پنل")
        self.assertIn("ok", [b[1] for row in out.rows for b in row])
        self.assertIn("خانه", self.press(77, "ok", private=False).text)

    def test_group_duel_transfer_and_drop(self):
        out = self.say(1, "دوئل ۲۰۰", reply=(2, "p2"))
        duel = out.rows[0][0]
        self.assertTrue(duel[3])
        self.assertTrue(router.on_button(self.ctx(3, False), make_cb("dua", duel[2], 0)).alert)  # not the challenged
        before = self.g.player(1)["coins"] + self.g.player(2)["coins"]
        self.assertIn("🏆", router.on_button(self.ctx(2, False), make_cb("dua", duel[2], 0)).text)
        self.assertEqual(before, self.g.player(1)["coins"] + self.g.player(2)["coins"])
        self.say(1, "انتقال 100", reply=(2, "p2"))
        self.say(1, "دراپ")
        item = self.g.db.execute("SELECT item FROM drops").fetchone()[0]
        self.say(2, "بردار")
        self.assertIn(item, self.g.owned(2))
        self.assertIn("غنیمتی", self.say(3, "بردار").text)

    def test_chatter_drops_treasure(self):
        outs = [self.say(1, f"پیام {i}") for i in range(30)]
        self.assertEqual(sum(o is not None for o in outs), 1)

    def test_market_auction_and_bag(self):
        self.g.give(1, "knife", 3)
        self.press(1, "mkav", "knife.100.3")
        listing = self.g.listings()[0]["id"]
        self.press(2, "mkby", listing)
        self.assertEqual(self.g._qty(2, "knife"), 1)
        self.press(1, "ao", "knife.2")
        a = self.g.auctions()[0]
        self.press(2, "bid", f"{a['id']}.{a['bid']}")
        coins2 = self.g.player(2)["coins"]
        a = self.g.auctions()[0]
        self.press(3, "bid", f"{a['id']}.{a['bid']}")
        self.assertEqual(self.g.player(2)["coins"], coins2 + 40)  # refunded when outbid
        self.now += 90000
        self.g.auction_settle()
        self.assertEqual(self.g._qty(3, "knife"), 1)

    def test_scroll_teaches_and_technique_fights(self):
        scroll = next(k for k, t in catalog.TEACHES.items() if t.startswith("t"))
        self.g.give(1, scroll)
        self.press(1, "use", scroll)
        tech = catalog.TEACHES[scroll]
        self.press(1, "ts", tech)
        self.assertEqual(self.g.player(1)["technique"], tech)
        b = self.g.battle(1)
        self.press(1, "ba", f"{b['id']}.1.tech")

    def test_explore_quests_daily_dungeon_summon(self):
        for _ in range(30):
            self.press(1, "exp")
            while self.g.active_battle(1):
                b = self.g.active_battle(1)
                self.press(1, "ba", f"{b['id']}.{b['turn']}.attack")
        self.press(1, "qc", "explore")
        self.assertEqual(self.g.quest_list(1)[0][2], 1)
        self.press(1, "dly")
        self.assertIn("امروز", self.press(1, "dly").alert)
        self.press(1, "sum")
        key = self.g.companions(1)[0][0]
        atk = self.g.player(1)["atk"]
        self.press(1, "pt", key)
        self.assertGreater(self.g.player(1)["atk"], atk)
        self.assertIn("👹", self.press(2, "dgs", "x000").text)
        self.assertIn("سطح", self.press(2, "dgs", "x519").alert)

    def test_admin_panel(self):
        self.assertIn("دسترسی", self.press(2, "adm").alert)
        self.assertIn("دسترسی", self.press(2, "adrr", 1).alert)
        self.press(1, "adin", "coins.2")
        self.say(1, "500", private=True)
        self.assertEqual(self.g.player(2)["coins"], 100500)
        self.press(1, "adin", "addadmin.0")
        self.say(1, "2 moderator", private=True)
        self.assertEqual(screens_admin.level(self.g, 2), 40)
        self.assertIn("دسترسی", self.press(2, "ade").alert)
        self.press(1, "adin", "code.0")
        text = self.say(1, "300 1", private=True).text
        code = text.split("<code>")[1].split("</code>")[0]
        self.say(3, f"کد {code}")
        self.assertEqual(self.g.player(3)["coins"], 100300)
        self.press(1, "adin", "bcast.0")
        self.say(1, "سلام", private=True)
        self.assertEqual(len(self.press(1, "adcs", "players").send), 3)
        self.press(1, "adt")
        self.assertIn("تعمیر", self.press(3, "home").alert)
        self.press(1, "adt")
        self.press(1, "adban", 3)
        self.assertIn("مسدود", self.press(3, "home").alert)


if __name__ == "__main__":
    unittest.main()
