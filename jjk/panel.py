"""Admin data: activity, log channel setting, character reset (no Telegram imports)."""
import time

RESET_TABLES = ("players", "extras", "inventory", "runs", "battles", "gacha", "heaven", "earned", "pvp", "hits",
                "war", "event_progress", "roll_log")

def setup(game):
    game.db.executescript("""
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE IF NOT EXISTS seen(user_id INTEGER PRIMARY KEY, at REAL);
    """)

def touch(game, uid):
    game.db.execute("INSERT OR REPLACE INTO seen VALUES(?,?)", (uid, time.time()))

def log_channel(game):
    row = game.db.execute("SELECT value FROM settings WHERE key='log'").fetchone()
    return int(row["value"]) if row else None

def set_log_channel(game, admin, chat_id):
    with game.tx() as db:
        db.execute("INSERT OR REPLACE INTO settings VALUES('log',?)", (str(chat_id),))
        db.execute("INSERT INTO audit(admin,action) VALUES(?,?)", (admin, f"log channel {chat_id}"))

def stats(game):
    one = lambda q, *a: game.db.execute(q, a).fetchone()[0]
    return (one("SELECT COUNT(*) FROM players"), one("SELECT COUNT(*) FROM players WHERE confirmed=1"),
            one("SELECT COUNT(*) FROM seen WHERE at>?", time.time() - 86400))

def recent(game):
    rows = game.db.execute("SELECT p.user_id FROM players p LEFT JOIN seen s USING(user_id) "
                           "ORDER BY s.at DESC LIMIT 10").fetchall()
    return [(r["user_id"], game.player(r["user_id"])["name"]) for r in rows]

def reset(game, admin, uid):
    """Delete a character so the next /start registers from scratch. Bans are kept."""
    with game.tx() as db:
        for table in RESET_TABLES:
            db.execute(f"DELETE FROM {table} WHERE user_id=?", (uid,))
        db.execute("UPDATE market SET status='cancelled' WHERE seller=? AND status='open'", (uid,))
        db.execute("INSERT INTO audit(admin,action) VALUES(?,?)", (admin, f"reset {uid}"))
