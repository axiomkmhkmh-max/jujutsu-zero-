"""Shared panel primitives (same pattern as SENKA): context, output, signed buttons, action registry."""
import hashlib
import hmac
import html
import os

SEP = "━━━━━━━━━━━━━━"
REGISTRY, INPUTS = {}, {}
PAGE = 8
_secret = hashlib.sha256(("cb:" + os.getenv("BOT_TOKEN", "dev")).encode()).digest()
RED_CODES = {"mkc", "dud", "ueq", "run", "sell"}
GREEN_CODES = {"ok", "buy", "eq", "use", "exp", "sum", "dua", "mkby", "bid", "grab", "qc", "dly", "frg"}
PLAIN_CODES = {"home", "noop"}


def action(code):
    def deco(fn):
        REGISTRY[code] = fn
        return fn
    return deco


def input_handler(kind):
    def deco(fn):
        INPUTS[kind] = fn
        return fn
    return deco


class Ctx:
    def __init__(self, game, uid, name, chat_id, private=True, reply=None, title="", username=None):
        self.game, self.uid, self.name, self.chat_id = game, uid, name, chat_id
        self.private, self.reply, self.title, self.username = private, reply, title, username
        self._fa = None

    @property
    def p(self):
        return self.game.player(self.uid)

    @property
    def fa(self):
        if self._fa is None:  # asked once per update: lists call this thousands of times
            row = self.game.db.execute("SELECT lang FROM players WHERE user_id=?", (self.uid,)).fetchone()
            self._fa = not row or row["lang"] == "fa"
        return self._fa

    def t(self, fa, en):
        return fa if self.fa else en

    def n(self, row):
        """Localised name from a table row that starts with (en, fa)."""
        return row[1] if self.fa else row[0]


class Out:
    def __init__(self, text="", rows=None, alert=None, new=False, send=None, dice=False):
        self.text, self.rows, self.alert, self.new, self.send, self.dice = text, rows, alert, new, send or [], dice


def esc(value):
    return html.escape(str(value))


def head(ctx, fa, en):
    return f"🟣 <b>JUJUTSU: ZERO</b> | <b>{ctx.t(fa, en)}</b>\n{SEP}\n"


def btn(label, code, arg="", public=False):
    return (label, code, str(arg), public)


def nav(ctx, back=None):
    row = [btn(ctx.t("🔙 بازگشت", "🔙 Back"), *back)] if back else []
    return row + [btn(ctx.t("🏠 خانه", "🏠 Home"), "home")]


def chunk(seq, size=2):
    return [seq[i:i + size] for i in range(0, len(seq), size)]


def paged(rows, page, code, prefix=""):
    """Slice button rows and add ◀️ page ▶️. The argument of the pager is prefix + page number."""
    pages = max(1, (len(rows) + PAGE - 1) // PAGE)
    page = int(page or 0) % pages
    shown = rows[page * PAGE:(page + 1) * PAGE]
    if pages > 1:
        shown = shown + [[btn("◀️", code, f"{prefix}{(page - 1) % pages}"), btn(f"{page + 1}/{pages}", "noop"),
                          btn("▶️", code, f"{prefix}{(page + 1) % pages}")]]
    return shown


def style(code):
    if code in PLAIN_CODES:
        return None
    return "danger" if code in RED_CODES else "success" if code in GREEN_CODES else "primary"


def _sign(body):
    return hmac.new(_secret, body.encode(), hashlib.sha256).hexdigest()[:10]


def make_cb(code, arg, owner):
    body = f"{code}:{arg}:{owner}"
    data = f"{body}:{_sign(body)}"
    if len(data.encode()) > 64:
        raise ValueError("callback data too long: " + data)
    return data


def parse_cb(data, uid):
    """(code, arg, allowed) or None for a forged or outdated button. arg may itself contain ':'."""
    parts = (data or "").rsplit(":", 2)
    if len(parts) != 3 or not hmac.compare_digest(parts[2], _sign(f"{parts[0]}:{parts[1]}")):
        return None
    code, _, arg = parts[0].partition(":")
    return code, arg, parts[1] in ("0", str(uid))
