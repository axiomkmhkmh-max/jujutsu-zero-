"""Clans, nicknames, items, shop, dungeons, admin. Item and dungeon content is game-original."""
import random
from .core import ENEMIES, Game, GameError

CLANS = {"none": ("No clan", "بدون خاندان", 55, {}), "gojo": ("Gojo", "گوجو", 3, {"ce": 20}),
         "zenin": ("Zenin", "زنین", 14, {"atk": 3}), "kamo": ("Kamo", "کامو", 14, {"hp": 15}),
         "inumaki": ("Inumaki", "اینوماکی", 14, {"df": 2})}
# key: (en, fa, slot, price, bonus)
ITEMS = {
    "knife": ("Worn Blade", "تیغه فرسوده", "weapon", 80, {"atk": 3}),
    "club": ("Sealed Club", "گرز مهرشده", "weapon", 220, {"atk": 7}),
    "coat": ("Warded Uniform", "یونیفرم محافظ", "armor", 100, {"df": 2, "hp": 10}),
    "charm": ("Talisman Cord", "بند طلسم", "charm", 150, {"ce": 20}),
}
# key: (en, fa, floors as (hp, atk), clear bonus, drop)
DUNGEONS = {
    "rain": ("Veil of Hollow Rain", "پرده باران تهی", [(70, 10), (90, 12), (130, 15)], 60, "coat"),
    "shrine": ("The Sunken Shrine", "معبد غرق‌شده", [(120, 15), (150, 18), (220, 21)], 150, "club"),
}
for k, (en, fa, floors, _, _) in DUNGEONS.items():
    for i, (hp, atk) in enumerate(floors):
        ENEMIES[f"d_{k}_{i}"] = (f"{en} {i + 1}/{len(floors)}", f"{fa} {i + 1}/{len(floors)}", hp, atk)

class Game2(Game):
    def __init__(self, path="jjk.db", rng=None):
        super().__init__(path, rng)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS extras(user_id INTEGER PRIMARY KEY, clan TEXT, nick TEXT, coins INTEGER DEFAULT 100);
        CREATE TABLE IF NOT EXISTS inventory(user_id INTEGER, item TEXT, qty INTEGER, equipped INTEGER DEFAULT 0,
          PRIMARY KEY(user_id,item));
        CREATE TABLE IF NOT EXISTS runs(user_id INTEGER, dungeon TEXT, floor INTEGER, PRIMARY KEY(user_id,dungeon));
        CREATE TABLE IF NOT EXISTS rewards(battle_id INTEGER PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS disabled(item TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, admin INTEGER, action TEXT,
          at TEXT DEFAULT CURRENT_TIMESTAMP);
        """)

    def extra(self, uid):
        clan = random.choices(list(CLANS), [c[2] for c in CLANS.values()])[0]
        self.db.execute("INSERT OR IGNORE INTO extras(user_id,clan) VALUES(?,?)", (uid, clan))
        return self.db.execute("SELECT * FROM extras WHERE user_id=?", (uid,)).fetchone()

    def player(self, uid):
        row = super().player(uid)
        if not row:
            return None
        p, x = dict(row), self.extra(uid)
        p.update(clan=x["clan"], coins=x["coins"], name=x["nick"] or p["name"])
        worn = self.db.execute("SELECT item FROM inventory WHERE user_id=? AND equipped=1", (uid,))
        for bonus in [CLANS[x["clan"]][3]] + [ITEMS[r["item"]][4] for r in worn]:
            for stat, value in bonus.items():
                p[stat] += value
        return p

    def rename(self, uid, nick):
        nick = " ".join(nick.split())
        if not 2 <= len(nick) <= 24 or not self.player(uid):
            raise GameError("name")
        self.db.execute("UPDATE extras SET nick=? WHERE user_id=?", (nick, uid))

    def owned(self, uid):
        rows = self.db.execute("SELECT * FROM inventory WHERE user_id=? AND qty>0", (uid,))
        return {r["item"]: r for r in rows}

    def enabled(self, item):
        return not self.db.execute("SELECT 1 FROM disabled WHERE item=?", (item,)).fetchone()

    def _give(self, uid, item):
        self.db.execute("INSERT INTO inventory(user_id,item,qty) VALUES(?,?,1) "
                        "ON CONFLICT(user_id,item) DO UPDATE SET qty=qty+1", (uid, item))

    def _coins(self, uid, amount):
        self.db.execute("UPDATE extras SET coins=coins+? WHERE user_id=?", (amount, uid))

    def _qty(self, uid, item):
        row = self.owned(uid).get(item)
        return row["qty"] if row else 0

    def buy(self, uid, item, seen_qty):
        with self.tx():
            p = self.player(uid)
            if not p or item not in ITEMS or not self.enabled(item) or self._qty(uid, item) != seen_qty:
                raise GameError("stale")
            if p["coins"] < ITEMS[item][3]:
                raise GameError("coins")
            self._coins(uid, -ITEMS[item][3])
            self._give(uid, item)

    def sell(self, uid, item, seen_qty):
        with self.tx() as db:
            if seen_qty < 1 or self._qty(uid, item) != seen_qty:
                raise GameError("stale")
            db.execute("UPDATE inventory SET qty=qty-1, equipped=CASE WHEN qty=1 THEN 0 ELSE equipped END "
                       "WHERE user_id=? AND item=?", (uid, item))
            self._coins(uid, ITEMS[item][3] // 2)

    def equip(self, uid, item):
        with self.tx() as db:
            if not self._qty(uid, item):
                raise GameError("stale")
            for other, spec in ITEMS.items():
                if spec[2] == ITEMS[item][2]:
                    db.execute("UPDATE inventory SET equipped=? WHERE user_id=? AND item=?", (other == item, uid, other))

    def enter(self, uid, key):
        with self.tx() as db:
            p = self.player(uid)
            if not p or not p["confirmed"]:
                raise GameError("unconfirmed")
            if db.execute("SELECT 1 FROM battles WHERE user_id=? AND status='active'", (uid,)).fetchone():
                raise GameError("busy")
            db.execute("INSERT OR IGNORE INTO runs VALUES(?,?,0)", (uid, key))
            floor = db.execute("SELECT floor FROM runs WHERE user_id=? AND dungeon=?", (uid, key)).fetchone()[0]
            enemy = f"d_{key}_{floor}"
            db.execute("INSERT INTO battles(user_id,enemy,hp,ce,ehp) VALUES(?,?,?,?,?)",
                       (uid, enemy, p["hp"], p["ce"], ENEMIES[enemy][2]))
        return self.battle(uid)

    def act(self, uid, battle_id, turn, action):
        result = super().act(uid, battle_id, turn, action)
        self.settle(uid)
        return result

    def settle(self, uid):
        """Pay out each finished battle exactly once, including after a crash."""
        with self.tx() as db:
            self.extra(uid)
            done = db.execute("SELECT * FROM battles WHERE user_id=? AND status!='active' "
                              "AND id NOT IN (SELECT battle_id FROM rewards)", (uid,)).fetchall()
            for b in done:
                db.execute("INSERT INTO rewards VALUES(?)", (b["id"],))
                parts = b["enemy"].split("_")
                if b["status"] == "won":
                    self._coins(uid, ENEMIES[b["enemy"]][2] // 4)
                if parts[0] != "d":
                    continue
                key, floor = parts[1], int(parts[2])
                *_, floors, bonus, drop = DUNGEONS[key]
                if b["status"] == "won" and floor + 1 < len(floors):
                    db.execute("UPDATE runs SET floor=? WHERE user_id=? AND dungeon=?", (floor + 1, uid, key))
                else:
                    db.execute("DELETE FROM runs WHERE user_id=? AND dungeon=?", (uid, key))
                    if b["status"] == "won":
                        self._coins(uid, bonus)
                        if self.enabled(drop):
                            self._give(uid, drop)

    def toggle_item(self, admin, item):
        with self.tx() as db:
            if item not in ITEMS:
                raise GameError("stale")
            if not db.execute("DELETE FROM disabled WHERE item=?", (item,)).rowcount:
                db.execute("INSERT INTO disabled VALUES(?)", (item,))
            db.execute("INSERT INTO audit(admin,action) VALUES(?,?)", (admin, f"toggle {item}"))

    def grant(self, admin, uid, amount):
        with self.tx() as db:
            if not self.player(uid) or not 0 < amount <= 100000:
                raise GameError("stale")
            self._coins(uid, amount)
            db.execute("INSERT INTO audit(admin,action) VALUES(?,?)", (admin, f"grant {uid} {amount}"))
