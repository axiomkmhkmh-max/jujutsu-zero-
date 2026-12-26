"""Heavenly Restriction, earned rerolls, bans, pagination (no Telegram imports)."""
from .core import GameError
from .warcore import Game6

HEAVEN_CHANCE, WINS_PER_REROLL, PAGE = 0.05, 10, 6

def paginate(rows, page):
    pages = max(1, (len(rows) + PAGE - 1) // PAGE)
    page %= pages
    return rows[page * PAGE:(page + 1) * PAGE], page, pages

class Game7(Game6):
    def __init__(self, path="jjk.db", *args, **kwargs):
        super().__init__(path, *args, **kwargs)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS heaven(user_id INTEGER, roll INTEGER, active INTEGER, PRIMARY KEY(user_id,roll));
        CREATE TABLE IF NOT EXISTS earned(user_id INTEGER PRIMARY KEY, used INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS banned(user_id INTEGER PRIMARY KEY);
        """)

    def player(self, uid):
        p = super().player(uid)
        if not p:
            return None
        # characters confirmed before this feature never receive it retroactively
        chance = 0 if p["confirmed"] else HEAVEN_CHANCE
        self.db.execute("INSERT OR IGNORE INTO heaven VALUES(?,?,?)", (uid, p["rolls"], self.rng.random() < chance))
        row = self.db.execute("SELECT active FROM heaven WHERE user_id=? AND roll=?", (uid, p["rolls"])).fetchone()
        p["heaven"] = bool(row["active"])
        if p["heaven"]:
            p.update(ce=0, atk=p["atk"] + 6, hp=p["hp"] + 30, df=p["df"] + 2)
        return p

    def tokens(self, uid):
        row = self.db.execute("SELECT used FROM earned WHERE user_id=?", (uid,)).fetchone()
        used = row["used"] if row else 0
        return self.player(uid)["wins"] // WINS_PER_REROLL - used, used

    def earned_reroll(self, uid, seen_used):
        with self.tx() as db:
            self._ready(uid)
            left, used = self.tokens(uid)
            if left < 1 or used != seen_used:
                raise GameError("stale")
            if db.execute("SELECT 1 FROM battles WHERE user_id=? AND status='active'", (uid,)).fetchone():
                raise GameError("busy")
            # back to unconfirmed, so the new roll can receive Heavenly Restriction
            db.execute("UPDATE players SET technique=?,hp=?,ce=?,atk=?,df=?,rolls=rolls+1,confirmed=0 "
                       "WHERE user_id=?", (*self._roll(uid), uid))
            db.execute("INSERT INTO earned VALUES(?,1) ON CONFLICT(user_id) DO UPDATE SET used=used+1", (uid,))

    def is_banned(self, uid):
        return bool(self.db.execute("SELECT 1 FROM banned WHERE user_id=?", (uid,)).fetchone())

    def set_ban(self, admin, uid, ban):
        with self.tx() as db:
            db.execute("INSERT OR IGNORE INTO banned VALUES(?)" if ban else "DELETE FROM banned WHERE user_id=?", (uid,))
            db.execute("INSERT INTO audit(admin,action) VALUES(?,?)", (admin, f"{'ban' if ban else 'unban'} {uid}"))
