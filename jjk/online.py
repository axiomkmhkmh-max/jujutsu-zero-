"""Shared world boss, asynchronous PvP and rankings."""
import time
from .combat import Game3
from .core import GameError

BOSS_HP, BOSS_POOL, BOSS_WAIT, DUEL_WAIT = 2000, 600, 600, 300

class Game4(Game3):
    def __init__(self, path="jjk.db", rng=None, clock=time.time):
        super().__init__(path, rng)
        self.clock = clock
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS boss(id INTEGER PRIMARY KEY, hp INTEGER);
        CREATE TABLE IF NOT EXISTS hits(boss_id INTEGER, user_id INTEGER, damage INTEGER, at REAL,
          PRIMARY KEY(boss_id,user_id));
        CREATE TABLE IF NOT EXISTS pvp(user_id INTEGER PRIMARY KEY, rating INTEGER DEFAULT 1000, at REAL DEFAULT 0);
        """)

    def _ready(self, uid):
        p = self.player(uid)
        if not p or not p["confirmed"]:
            raise GameError("unconfirmed")
        return p

    def boss(self):
        """The living boss, spawning the next one if needed."""
        q = "SELECT * FROM boss WHERE hp>0"
        self.db.execute("INSERT INTO boss(hp) SELECT ? WHERE NOT EXISTS(" + q + ")", (BOSS_HP,))
        return self.db.execute(q).fetchone()

    def strike(self, uid):
        with self.tx() as db:
            p, b, now = self._ready(uid), self.boss(), self.clock()
            last = db.execute("SELECT at FROM hits WHERE boss_id=? AND user_id=?", (b["id"], uid)).fetchone()
            if last and now - last["at"] < BOSS_WAIT:
                raise GameError("wait")
            damage = min(b["hp"], p["atk"] * 3 + self.rng.randint(0, 20))
            db.execute("INSERT INTO hits VALUES(?,?,?,?) ON CONFLICT(boss_id,user_id) "
                       "DO UPDATE SET damage=damage+excluded.damage, at=excluded.at", (b["id"], uid, damage, now))
            db.execute("UPDATE boss SET hp=hp-? WHERE id=?", (damage, b["id"]))
            if damage == b["hp"]:  # this hit killed it: pay everyone once, by share
                for row in db.execute("SELECT * FROM hits WHERE boss_id=?", (b["id"],)).fetchall():
                    self._coins(row["user_id"], max(10, BOSS_POOL * row["damage"] // BOSS_HP))
        return damage, damage == b["hp"]

    def rating(self, uid):
        self.db.execute("INSERT OR IGNORE INTO pvp(user_id) VALUES(?)", (uid,))
        return self.db.execute("SELECT * FROM pvp WHERE user_id=?", (uid,)).fetchone()

    def duel(self, uid):
        """Fight another player's saved character. Rating only, so it cannot farm coins."""
        with self.tx() as db:
            me, now = self._ready(uid), self.clock()
            if now - self.rating(uid)["at"] < DUEL_WAIT:
                raise GameError("wait")
            others = db.execute("SELECT user_id FROM players WHERE confirmed=1 AND user_id!=?", (uid,)).fetchall()
            if not others:
                raise GameError("alone")
            foe = self.player(self.rng.choice(others)["user_id"])
            self.rating(foe["user_id"])
            mine, theirs = me["hp"], foe["hp"]
            while mine > 0 and theirs > 0:
                theirs -= max(1, me["atk"] + self.rng.randint(0, 8) - foe["df"])
                if theirs > 0:
                    mine -= max(1, foe["atk"] + self.rng.randint(0, 8) - me["df"])
            won = theirs <= 0
            step = 15 if won else -15
            db.execute("UPDATE pvp SET rating=rating+?, at=? WHERE user_id=?", (step, now, uid))
            db.execute("UPDATE pvp SET rating=rating-? WHERE user_id=?", (step, foe["user_id"]))
        return won, foe["name"]

    def top(self):
        rows = self.db.execute("SELECT user_id, rating FROM pvp ORDER BY rating DESC LIMIT 10").fetchall()
        return [(self.player(r["user_id"])["name"], r["rating"]) for r in rows]

    def clan_top(self):
        return self.db.execute("SELECT clan, SUM(damage) total FROM hits JOIN extras USING(user_id) "
                               "WHERE clan!='none' GROUP BY clan ORDER BY total DESC").fetchall()
