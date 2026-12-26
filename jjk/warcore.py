"""Clan war rules (no Telegram imports)."""
from .market import Game5

WEEK, PRIZE = 7 * 86400, 200

class Game6(Game5):
    def __init__(self, path="jjk.db", *args, **kwargs):
        super().__init__(path, *args, **kwargs)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS war(week INTEGER, user_id INTEGER, clan TEXT, points INTEGER,
          PRIMARY KEY(week,user_id));
        CREATE TABLE IF NOT EXISTS war_claims(week INTEGER, user_id INTEGER, PRIMARY KEY(week,user_id));
        """)

    def week(self):
        return int(self.clock() // WEEK)

    def _score(self, uid, points):
        clan = self.player(uid)["clan"]
        if clan != "none":
            self.db.execute("INSERT INTO war VALUES(?,?,?,?) ON CONFLICT(week,user_id) "
                            "DO UPDATE SET points=points+excluded.points", (self.week(), uid, clan, points))

    def strike(self, uid):
        damage, dead = super().strike(uid)
        self._score(uid, max(1, damage // 10))
        return damage, dead

    def duel(self, uid):
        won, foe = super().duel(uid)
        if won:
            self._score(uid, 10)
        return won, foe

    def standings(self, week):
        return self.db.execute("SELECT clan, SUM(points) total FROM war WHERE week=? GROUP BY clan "
                               "ORDER BY total DESC", (week,)).fetchall()

    def claim_war(self, uid):
        """One prize per contributor of last week's winning clan."""
        with self.tx() as db:
            week = self.week() - 1
            top = self.standings(week)
            row = db.execute("SELECT clan FROM war WHERE week=? AND user_id=?", (week, uid)).fetchone()
            if not top or not row or row["clan"] != top[0]["clan"]:
                return False
            if not db.execute("INSERT OR IGNORE INTO war_claims VALUES(?,?)", (week, uid)).rowcount:
                return False
            self._coins(uid, PRIZE)
        return True
