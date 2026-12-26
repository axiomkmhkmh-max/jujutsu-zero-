import asyncio, os
from aiogram import Bot, Dispatcher, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import CallbackQuery, Message
from . import bot as base
from .core import GameError
from .stage2 import CLANS, DUNGEONS, ITEMS, Game2
from .upgrades import paginate

ADMINS = {int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()}
T = {"fa": dict(menu="📜 منو", inv="🎒 کوله", shop="🏪 فروشگاه", dg="🏯 سیاه‌چال", back="🔙 بازگشت", online="🌍 آنلاین", home="💠 بازار و رویداد", clan="خاندان",
                coins="سکه", equip="پوشیدن", sell="فروش", empty="کوله خالی است", coinsx="سکه کافی نیست",
                busy="اول مبارزه فعلی را تمام کن", name="نام باید ۲ تا ۲۴ نویسه باشد: /name نام"),
     "en": dict(menu="📜 Menu", inv="🎒 Inventory", shop="🏪 Shop", dg="🏯 Dungeons", back="🔙 Back", online="🌍 Online", home="💠 Market & events", clan="Clan",
                coins="Coins", equip="Equip", sell="Sell", empty="Inventory is empty", coinsx="Not enough coins",
                busy="Finish your current battle first", name="Name needs 2-24 characters: /name Name")}
base_profile = base.profile
pages = {}  # (user_id, page name) -> current page number

def paged(uid, page, rows):
    shown, i, total = paginate(rows, pages.get((uid, page), 0))
    if total > 1:
        shown = shown + [[("◀️", f"p:{page}:{i - 1}"), (f"{i + 1}/{total}", "p:noop:0"), ("▶️", f"p:{page}:{i + 1}")]]
    return shown

def profile(p):
    text, markup = base_profile(p)
    t, fa = T[p["lang"]], p["lang"] == "fa"
    text += f"\n{t['clan']}: {CLANS[p['clan']][fa]} | {t['coins']}: {p['coins']}"
    if p.get("heaven"):
        text += "\n⛓ " + ("محدودیت آسمانی" if fa else "Heavenly Restriction")
    markup.inline_keyboard.append(base.kb([(t["menu"], "m:menu")]).inline_keyboard[0])
    return text, markup

base.profile = profile
router = Router()

def view(uid, page):
    g = base.game
    p = g.player(uid)
    t, fa, back = T[p["lang"]], p["lang"] == "fa", [(T[p["lang"]]["back"], "me")]
    head = f"{t['coins']}: {p['coins']}"
    if page == "inv":
        rows, owned = [], g.owned(uid)
        for k, r in owned.items():
            mark = "✅ " if r["equipped"] else ""
            rows.append([(f"{mark}{ITEMS[k][fa]} ×{r['qty']} | {t['equip']}", f"m:eq:{k}"),
                         (f"{t['sell']} {ITEMS[k][3] // 2}", f"m:sell:{k}:{r['qty']}")])
        return (head if owned else t["empty"]), base.kb(*paged(uid, page, rows), back)
    if page == "shop":
        rows = [[(f"{v[fa]} - {v[3]} ({' '.join(f'+{n} {s}' for s, n in v[4].items())})",
                  f"m:buy:{k}:{g._qty(uid, k)}")] for k, v in ITEMS.items() if g.enabled(k)]
        return head, base.kb(*paged(uid, page, rows), back)
    if page == "dg":
        return t["dg"], base.kb(*[[(v[fa], f"m:go:{k}")] for k, v in DUNGEONS.items()], back)
    return head, base.kb([(t["inv"], "m:inv"), (t["shop"], "m:shop")], [(t["dg"], "m:dg")],
                         [(t["online"], "o:home")], [(t["home"], "e:home")], back)

async def edit(c, content):
    try:
        await c.message.edit_text(content[0], reply_markup=content[1], parse_mode="HTML")
    except TelegramBadRequest:
        pass  # unchanged or too old to edit
    await c.answer()

@router.callback_query(F.data.startswith("m:"))
async def menu(c: CallbackQuery):
    g, uid = base.game, c.from_user.id
    p = g.player(uid)
    if not p:
        return await c.answer("/start")
    _, page, *args = c.data.split(":")
    try:
        if page == "go":
            b = g.enter(uid, args[0])
            return await edit(c, base.battle_view(g.player(uid), b))
        if page == "eq":
            g.equip(uid, args[0]); page = "inv"
        elif page in ("buy", "sell"):
            getattr(g, page)(uid, args[0], int(args[1]))
            page = "shop" if page == "buy" else "inv"
    except GameError as e:
        key = "coinsx" if str(e) == "coins" else str(e)
        return await c.answer(T[p["lang"]].get(key) or base.TXT[p["lang"]][key], show_alert=True)
    await edit(c, view(uid, page))

@router.message(Command("name"), F.chat.type == "private")
async def name(m: Message, command: CommandObject):
    try:
        base.game.rename(m.from_user.id, command.args or "")
    except GameError:
        p = base.game.player(m.from_user.id)
        return await m.answer(T[p["lang"] if p else "fa"]["name"])
    await base.start(m)

def admin_view():
    g = base.game
    count = g.db.execute("SELECT COUNT(*) FROM players").fetchone()[0]
    rows = [[(f"{'🟢' if g.enabled(k) else '🔴'} {v[1]}", f"adm:{k}")] for k, v in ITEMS.items()]
    return f"بازیکنان: {count}\n/give USER_ID AMOUNT", base.kb(*rows)

@router.message(Command("admin"), F.from_user.id.in_(ADMINS), F.chat.type == "private")
async def admin(m: Message):
    text, markup = admin_view()
    await m.answer(text, reply_markup=markup)

@router.callback_query(F.data.startswith("adm:"), F.from_user.id.in_(ADMINS))
async def admin_toggle(c: CallbackQuery):
    base.game.toggle_item(c.from_user.id, c.data[4:])
    await edit(c, admin_view())

@router.message(Command("give"), F.from_user.id.in_(ADMINS), F.chat.type == "private")
async def give(m: Message, command: CommandObject):
    try:
        uid, amount = map(int, (command.args or "").split())
        base.game.grant(m.from_user.id, uid, amount)
    except (ValueError, GameError):
        return await m.answer("/give USER_ID AMOUNT")
    await m.answer("✅")

async def main():
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise SystemExit("BOT_TOKEN is not set")
    data_dir = os.getenv("RAILWAY_VOLUME_MOUNT_PATH", ".")
    base.game = Game2(os.getenv("DB_PATH") or os.path.join(data_dir, "jjk.db"))
    fallback = Router()
    fallback.message.register(base.start, CommandStart(), F.chat.type == "private")
    fallback.callback_query.register(base.on_button)
    dp = Dispatcher()
    dp.include_routers(router, fallback)
    await dp.start_polling(Bot(token))

if __name__ == "__main__":
    asyncio.run(main())
