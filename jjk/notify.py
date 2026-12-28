"""Update notice (same idea as SENKA's service_notify): after a deploy that changed the code,
every player gets one message asking them to /start. No Telegram imports.

The version is a hash of the .py files, so a restart or redeploy of identical code stays silent.
Progress is stored per player, so a crash in the middle of sending resumes where it stopped."""
import hashlib
import os

TEXT = {
    "fa": "🔄 <b>ربات آپدیت شد!</b>\n\nبرای اعمال آپدیت، همین حالا یک بار <b>/start</b> بزن (یا دکمه‌ی زیر را بزن). پیشرفتت کاملاً حفظ می‌شود.",
    "en": "🔄 <b>The bot has been updated!</b>\n\nTo apply the update, send <b>/start</b> once right now (or tap the button below). Your progress is fully kept.",
}
BUTTON = {"fa": "▶️ استارت", "en": "▶️ Start"}


def code_version(root=os.path.dirname(os.path.abspath(__file__))):
    digest = hashlib.sha1()
    for name in sorted(os.listdir(root)):
        if name.endswith(".py"):
            digest.update(name.encode())
            with open(os.path.join(root, name), "rb") as f:
                digest.update(f.read())
    return digest.hexdigest()[:12]


def setup(game):
    game.db.execute("CREATE TABLE IF NOT EXISTS notices(user_id INTEGER PRIMARY KEY, ver TEXT)")


def pending(game, ver, limit=100):
    """[(user_id, lang)] of players who have not had the notice for this version."""
    rows = game.db.execute("SELECT p.user_id, p.lang FROM players p LEFT JOIN notices n USING(user_id) "
                           "WHERE (n.ver IS NULL OR n.ver!=?) AND p.user_id NOT IN (SELECT user_id FROM banned) "
                           "LIMIT ?", (ver, limit)).fetchall()
    return [(r["user_id"], r["lang"] if r["lang"] in TEXT else "fa") for r in rows]


def mark(game, uid, ver):
    game.db.execute("INSERT OR REPLACE INTO notices VALUES(?,?)", (uid, ver))


def forget(game):
    """Admin resend: everyone becomes pending again."""
    game.db.execute("DELETE FROM notices")
