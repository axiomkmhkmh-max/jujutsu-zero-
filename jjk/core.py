"""Game rules and persistence. No Telegram imports, so it is fully testable."""
import random, secrets, sqlite3
from contextlib import contextmanager

# key: (en, fa, weight, power, ce_cost, cooldown)
TECHNIQUES = {
    "blood": ("Blood Manipulation", "دستکاری خون", 30, 22, 20, 1),
    "speech": ("Cursed Speech", "گفتار نفرین‌شده", 25, 24, 25, 2),
    "boogie": ("Boogie Woogie", "بوگی ووگی", 25, 20, 15, 1),
    "shadows": ("Ten Shadows", "ده سایه", 12, 30, 30, 2),
    "shrine": ("Shrine", "معبد", 5, 36, 35, 2),
    "limitless": ("Limitless", "بی‌کران", 3, 38, 40, 3),
}
ENEMIES = {"fly": ("Fly Head", "مگس‌سر", 60, 9), "curse": ("Grade 3 Curse", "نفرین درجه ۳", 100, 13)}
SCHEMA = """
CREATE TABLE IF NOT EXISTS players(user_id INTEGER PRIMARY KEY, name TEXT NOT NULL, lang TEXT NOT NULL DEFAULT 'fa',
 technique TEXT NOT NULL, hp INTEGER, ce INTEGER, atk INTEGER, df INTEGER, rolls INTEGER NOT NULL DEFAULT 1,
 rerolls INTEGER NOT NULL DEFAULT 3, confirmed INTEGER NOT NULL DEFAULT 0, xp INTEGER NOT NULL DEFAULT 0,
 wins INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS roll_log(id INTEGER PRIMARY KEY, user_id INTEGER, seed TEXT, technique TEXT,
 at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS battles(id INTEGER PRIMARY KEY, user_id INTEGER, enemy TEXT, hp INTEGER, ce INTEGER,
 ehp INTEGER, cd INTEGER DEFAULT 0, turn INTEGER DEFAULT 1, status TEXT DEFAULT 'active');
CREATE UNIQUE INDEX IF NOT EXISTS one_active ON battles(user_id) WHERE status='active';
CREATE TABLE IF NOT EXISTS battle_log(id INTEGER PRIMARY KEY, battle_id INTEGER, turn INTEGER, action TEXT,
 dealt INTEGER, taken INTEGER, black_flash INTEGER);
"""

class GameError(Exception):
    pass

class Game:
    def __init__(self, path="jjk.db", rng=None):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.rng = rng or random.SystemRandom()

    @contextmanager
    def tx(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield self.db
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        self.db.execute("COMMIT")

    def player(self, uid):
        return self.db.execute("SELECT * FROM players WHERE user_id=?", (uid,)).fetchone()

    def _roll(self, uid):
        seed = secrets.token_hex(16)
        r = random.Random(seed)
        tech = r.choices(list(TECHNIQUES), [t[2] for t in TECHNIQUES.values()])[0]
        stats = (r.randint(100, 130), r.randint(80, 110), r.randint(12, 18), r.randint(3, 7))
        self.db.execute("INSERT INTO roll_log(user_id,seed,technique) VALUES(?,?,?)", (uid, seed, tech))
        return (tech, *stats)

    def register(self, uid, name):
        with self.tx() as db:
            if not self.player(uid):
                db.execute("INSERT INTO players(user_id,name,technique,hp,ce,atk,df) VALUES(?,?,?,?,?,?,?)",
                           (uid, name[:32], *self._roll(uid)))
        return self.player(uid)

    def reroll(self, uid, roll_no):
        """roll_no comes from the button, so a repeated tap cannot spend twice."""
        with self.tx() as db:
            p = self.player(uid)
            if not p or p["confirmed"] or p["rolls"] != roll_no or p["rerolls"] < 1:
                raise GameError("stale")
            db.execute("UPDATE players SET technique=?,hp=?,ce=?,atk=?,df=?,rolls=rolls+1,rerolls=rerolls-1 "
                       "WHERE user_id=?", (*self._roll(uid), uid))
        return self.player(uid)

    def confirm(self, uid):
        self.db.execute("UPDATE players SET confirmed=1 WHERE user_id=?", (uid,))

    def toggle_lang(self, uid):
        self.db.execute("UPDATE players SET lang=CASE lang WHEN 'fa' THEN 'en' ELSE 'fa' END WHERE user_id=?", (uid,))

    def battle(self, uid):
        """Return the active battle, creating one if needed."""
        with self.tx() as db:
            p = self.player(uid)
            if not p or not p["confirmed"]:
                raise GameError("unconfirmed")
            q = "SELECT * FROM battles WHERE user_id=? AND status='active'"
            if not db.execute(q, (uid,)).fetchone():
                enemy = "fly" if p["wins"] < 2 else "curse"
                db.execute("INSERT INTO battles(user_id,enemy,hp,ce,ehp) VALUES(?,?,?,?,?)",
                           (uid, enemy, p["hp"], p["ce"], ENEMIES[enemy][2]))
            return db.execute(q, (uid,)).fetchone()

    def act(self, uid, battle_id, turn, action):
        with self.tx() as db:
            b = db.execute("SELECT * FROM battles WHERE id=? AND user_id=?", (battle_id, uid)).fetchone()
            if not b or b["status"] != "active" or b["turn"] != turn:
                raise GameError("stale")
            p = self.player(uid)
            _, _, _, power, cost, cooldown = TECHNIQUES[p["technique"]]
            ce, cd, dealt, flash = b["ce"], max(0, b["cd"] - 1), 0, False
            if action == "attack":
                flash = self.rng.random() < 0.05
                dealt = int((p["atk"] + self.rng.randint(0, 4)) * (2.5 if flash else 1))
                ce = min(p["ce"], ce + 8)
            elif action == "tech":
                if b["cd"] > 0:
                    raise GameError("cooldown")
                if ce < cost:
                    raise GameError("energy")
                ce, cd, dealt = ce - cost, cooldown, power + self.rng.randint(0, 6)
            elif action == "guard":
                ce = min(p["ce"], ce + 15)
            elif action != "retreat":
                raise GameError("stale")
            ehp, hp, taken, status = max(0, b["ehp"] - dealt), b["hp"], 0, "active"
            if action == "retreat":
                status = "fled"
            elif ehp == 0:
                status = "won"
            else:
                taken = max(1, ENEMIES[b["enemy"]][3] - p["df"])
                if turn % 3 == 0:  # telegraphed heavy attack
                    taken *= 2
                if action == "guard":
                    taken //= 3
                hp = max(0, hp - taken)
                if hp == 0:
                    status = "lost"
            db.execute("UPDATE battles SET hp=?,ce=?,ehp=?,cd=?,turn=turn+1,status=? WHERE id=?",
                       (hp, ce, ehp, cd, status, battle_id))
            db.execute("INSERT INTO battle_log(battle_id,turn,action,dealt,taken,black_flash) VALUES(?,?,?,?,?,?)",
                       (battle_id, turn, action, dealt, taken, flash))
            if status == "won":  # reward in the same transaction
                db.execute("UPDATE players SET xp=xp+?, wins=wins+1 WHERE user_id=?",
                           (ENEMIES[b["enemy"]][2] // 2, uid))
        return db.execute("SELECT * FROM battles WHERE id=?", (battle_id,)).fetchone(), dealt, taken, flash
