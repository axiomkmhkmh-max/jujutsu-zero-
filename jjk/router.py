"""Turns a button press or a chat message into an Out. No Telegram imports, so it is testable."""
import re

from . import screens, screens_admin
from .core import GameError
from .ui import REGISTRY, Out, parse_cb

WORDS = {
    "home": "پنل|منو|خانه|جوجوتسو|jjk|panel|menu|home", "prof": "پروفایل|مشخصات|profile|me", "exp": "گشت|کاوش|explore",
    "bt": "نبرد|مبارزه|fight|battle", "dgn": "دانجن|سیاهچال|dungeon|dungeons", "bag": "کوله|کیف|اینونتوری|bag|inventory",
    "mkt": "بازار|market", "shp": "فروشگاه|shop", "mkb": "بازار بازیکنان|آگهی ها|listings", "mka": "حراج|auction",
    "gch": "احضار|summon|gacha", "pty": "همراهان|companions", "tech": "تکنیک|تکنیک ها|جادو|technique|techniques",
    "frg": "آهنگری|ساخت|forge|craft", "qst": "ماموریت|ماموریت ها|quests", "dly": "روزانه|جایزه روزانه|daily",
    "rnk": "رتبه بندی|رتبه|ranking|top", "boss": "باس|boss", "evt": "رویداد|ایونت|event", "war": "جنگ خاندان|war",
    "duel": "دوئل|duel", "cdx": "دانشنامه|codex", "set": "تنظیمات|زبان|settings", "hlp": "راهنما|کمک|help", "adm": "ادمین|مدیریت|admin",
}
_NORMAL = str.maketrans({"ي": "ی", "ك": "ک", "أ": "ا", "إ": "ا", "‌": " ", **{c: str(i) for i, c in enumerate("۰۱۲۳۴۵۶۷۸۹")},
                         **{c: str(i) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩")}})


def normalize(text):
    return " ".join((text or "").translate(_NORMAL).lower().split())


LOOKUP = {normalize(w): code for code, words in WORDS.items() for w in words.split("|")}
NEEDS_NO_CHARACTER = {"home", "hlp", "adm"}


def blocked(ctx):
    """Ban and maintenance checks shared by buttons and messages."""
    admin = screens_admin.level(ctx.game, ctx.uid) >= 20
    if not admin and ctx.game.is_banned(ctx.uid):
        return Out(alert="⛔ مسدود هستی")
    if not admin and ctx.game.cfg("maintenance"):
        return Out(alert="🔧 ربات در حال تعمیر است")
    return None


def run(ctx, code, arg=""):
    fn = REGISTRY.get(code)
    if not fn:
        return Out(alert="این دکمه قدیمی است")
    if not ctx.p:
        if code in ("dua", "dud", "grab"):
            return Out(alert="اول بنویس «پنل» و شخصیت بساز")
        return screens.start(ctx)
    if not ctx.p["confirmed"] and code not in ("ok", "rr", "odds", "lang", "home") and not code.startswith("ad"):
        return screens.awakening(ctx)
    try:
        if code == "dud":
            return screens.duel_answer(ctx, arg, accept=False)
        return fn(ctx, arg)
    except GameError as e:
        return screens.error(ctx, e)
    except (ValueError, KeyError, IndexError):
        return Out(alert="این دکمه قدیمی است")


def on_button(ctx, data):
    parsed = parse_cb(data, ctx.uid)
    if not parsed:
        return Out(alert="این دکمه قدیمی است؛ دوباره «پنل» را بنویس")
    code, arg, allowed = parsed
    if not allowed:
        return Out(alert="این پنل مال تو نیست! خودت بنویس «پنل»")
    return blocked(ctx) or run(ctx, code, arg)


def _reply(out):
    out.new = True
    return out


def on_text(ctx, text):
    """Return an Out, or None when the message is not for the bot (normal chat)."""
    g, word = ctx.game, normalize(text)
    if word.startswith("/"):
        word = word[1:].split("@")[0] + (" " + word.split(" ", 1)[1] if " " in word else "")
    if not word:
        return None
    pending = g.db.execute("SELECT 1 FROM pending WHERE user_id=? AND action!='bcast_ready'", (ctx.uid,)).fetchone()
    if pending:
        item = g.pop_pending(ctx.uid)
        if word in ("لغو", "cancel"):
            return Out("لغو شد.", new=True)
        if item and word not in LOOKUP:
            return _reply(screens_admin.answer(ctx, item[0], item[1], text.strip()))
    first, _, rest = word.partition(" ")
    is_word = word in LOOKUP or word == "start" or first in ("start", "کد", "code", "اسم", "name")
    group_word = not ctx.private and (word in ("بردار", "take", "دراپ", "drop", "کاربر") or
                                      (ctx.reply and re.fullmatch(r"(دوئل|duel)( \d+)?|(انتقال|transfer) \d+", word)))
    if not ctx.private:
        item = g.group_message(ctx.chat_id, ctx.title)
        if item and not (is_word or group_word):
            return screens.drop_card(ctx, item)
    if not (is_word or group_word):
        return None
    stop = blocked(ctx)
    if stop:
        return Out(stop.alert, new=True)
    if first in ("start", "پنل") or (word in LOOKUP and LOOKUP[word] == "home"):
        return _reply(screens.start(ctx))
    if not ctx.p:
        return _reply(screens.start(ctx))
    try:
        out = _words(ctx, word, first, rest, text)
    except GameError as e:
        out = Out(screens.error(ctx, e).alert)
    if out is None:
        return None
    if out.alert and not out.text:  # a typed command has no popup, so say it in the chat
        out.text = out.alert
    return _reply(out)


def _words(ctx, word, first, rest, text):
    g = ctx.game
    if word in LOOKUP:
        return run(ctx, LOOKUP[word])
    if first in ("کد", "code") and rest:
        coins, item = g.redeem(ctx.uid, rest)
        return Out(f"🎁 +{coins} 🪙" + (f"\n{screens.iname(ctx, item)}" if item else ""))
    if first in ("اسم", "name") and rest:
        g.rename(ctx.uid, text.strip().split(" ", 1)[1])
        return screens.profile(ctx, "")
    if ctx.private:
        return None
    if word in ("بردار", "take"):
        return screens.grab(ctx, "")
    if word in ("دراپ", "drop"):
        return screens.drop_card(ctx, g.force_drop(ctx.chat_id)) if screens_admin.level(g, ctx.uid) >= 60 else None
    if word == "کاربر":
        if not ctx.reply or screens_admin.level(g, ctx.uid) < 20:
            return None
        return screens_admin.user_card(ctx, ctx.reply[0])
    if first in ("دوئل", "duel"):
        return screens.challenge(ctx, int(rest or 0))
    if first in ("انتقال", "transfer"):
        amount, target = int(rest), ctx.reply[0]
        with g.tx():
            if not 0 < amount <= g.player(ctx.uid)["coins"]:
                raise GameError("coins")
            if target == ctx.uid or not g.player(target):
                raise GameError("foe")
            g._coins(ctx.uid, -amount)
            g._coins(target, amount * (100 - g.cfg("market_tax")) // 100)
        return Out(f"✅ {amount} 🪙 → {ctx.reply[1]}")
    return None
