"""Player marketplace, crafting and rotating events."""
from . import content  # registers extra items before use
from .core import GameError
from .online import Game4
from .stage2 import ITEMS

TAX, EVENT_SECONDS = 10, 3 * 86400
# result: (ingredient, count, coin cost)
RECIPES = {"club": ("knife", 2, 50), "fang": ("club", 2, 150), "vest": ("coat", 2, 80), "seal": ("charm", 2, 100)}
# (en, fa, metric, target, reward)
EVENTS = [("Night of the Broken Veil", "شب پرده شکسته", "wins", 3, 120),
          ("The Hollow Moon Incident", "حادثه ماه تهی", "damage", 150, 150),
          ("Siege of the Forgotten Curtain", "محاصره پرده فراموش‌شده", "wins", 6, 250),
          ("March of the Cursed", "یورش نفرین‌ها", "damage", 400, 320)]

class Game5(Game4):
    def __init__(self, path="jjk.db", *args, **kwargs):
        super().__init__(path, *args, **kwargs)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS market(id INTEGER PRIMARY KEY, seller INTEGER, item TEXT, price INTEGER,
          status TEXT DEFAULT 'open');
        CREATE TABLE IF NOT EXISTS event_progress(user_id INTEGER, win INTEGER, base INTEGER, claimed INTEGER DEFAULT 0,
          PRIMARY KEY(user_id,win));
        """)

    def _take(self, uid, item, count):
        self.db.execute("UPDATE inventory SET qty=qty-?, equipped=CASE WHEN qty<=? THEN 0 ELSE equipped END "
                        "WHERE user_id=? AND item=?", (count, count, uid, item))

    def list_item(self, uid, item, percent, seen_qty):
        with self.tx() as db:
            if percent not in (100, 150) or seen_qty < 1 or self._qty(uid, item) != seen_qty:
                raise GameError("stale")
            self._take(uid, item, 1)  # held by the market until sold or cancelled
            db.execute("INSERT INTO market(seller,item,price) VALUES(?,?,?)",
                       (uid, item, ITEMS[item][3] * percent // 100))

    def listings(self):
        return self.db.execute("SELECT * FROM market WHERE status='open' ORDER BY id DESC LIMIT 8").fetchall()

    def take_listing(self, uid, listing_id):
        """Buy a listing, or cancel it if it is your own."""
        with self.tx() as db:
            p = self._ready(uid)
            m = db.execute("SELECT * FROM market WHERE id=? AND status='open'", (listing_id,)).fetchone()
            if not m:
                raise GameError("stale")
            if m["seller"] != uid:
                if p["coins"] < m["price"]:
                    raise GameError("coins")
                self._coins(uid, -m["price"])
                self._coins(m["seller"], m["price"] * (100 - TAX) // 100)
            db.execute("UPDATE market SET status=? WHERE id=?",
                       ("cancelled" if m["seller"] == uid else "sold", listing_id))
            self._give(uid, m["item"])

    def craft(self, uid, result, seen_qty):
        with self.tx():
            p = self._ready(uid)
            if result not in RECIPES or not self.enabled(result):
                raise GameError("stale")
            item, count, cost = RECIPES[result]
            if self._qty(uid, item) != seen_qty or seen_qty < count:
                raise GameError("materials")
            if p["coins"] < cost:
                raise GameError("coins")
            self._take(uid, item, count)
            self._coins(uid, -cost)
            self._give(uid, result)

    def _metric(self, uid, metric):
        if metric == "wins":
            return self.player(uid)["wins"]
        return self.db.execute("SELECT COALESCE(SUM(damage),0) FROM hits WHERE user_id=?", (uid,)).fetchone()[0]

    def event(self, uid):
        """Current event and progress. Progress counts from the first visit."""
        self._ready(uid)
        window = int(self.clock() // EVENT_SECONDS)
        ev = EVENTS[window % len(EVENTS)]
        value = self._metric(uid, ev[2])
        self.db.execute("INSERT OR IGNORE INTO event_progress(user_id,win,base) VALUES(?,?,?)", (uid, window, value))
        row = self.db.execute("SELECT * FROM event_progress WHERE user_id=? AND win=?", (uid, window)).fetchone()
        return ev, min(ev[3], value - row["base"]), bool(row["claimed"]), window

    def claim(self, uid):
        with self.tx() as db:
            ev, progress, claimed, window = self.event(uid)
            if claimed or progress < ev[3]:
                raise GameError("stale" if claimed else "progress")
            db.execute("UPDATE event_progress SET claimed=1 WHERE user_id=? AND win=?", (uid, window))
            self._coins(uid, ev[4])
