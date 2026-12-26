from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, Message
from . import app, bot as base
from .core import GameError
from .upgrades import Game7, paginate

router = Router()
pages = {}

async def block_banned(handler, event, data):
    user = event.from_user
    if user.id not in app.ADMINS and base.game.is_banned(user.id):
        return await event.answer("⛔")
    return await handler(event, data)

@router.callback_query(F.data.startswith("p:"))
async def turn_page(c: CallbackQuery):
    _, page, number = c.data.split(":")
    if page == "noop" or not base.game.player(c.from_user.id):
        return await c.answer()
    pages[c.from_user.id, page] = int(number)
    await app.edit(c, app.view(c.from_user.id, page))

def reroll_view(uid):
    left, used = base.game.tokens(uid)
    fa = base.game.player(uid)["lang"] == "fa"
    text = f"{'ریرول‌های ذخیره' if fa else 'Earned rerolls'}: {left}"
    button = "🎲 ریرول (تکنیک و آمار عوض می‌شود)" if fa else "🎲 Reroll (replaces technique and stats)"
    rows = [[(button, f"r:{used}")]] if left > 0 else []
    return text, base.kb(*rows, [("👤", "me")])

@router.message(Command("reroll"), F.chat.type == "private")
async def reroll_cmd(m: Message):
    if base.game.player(m.from_user.id):
        text, markup = reroll_view(m.from_user.id)
        await m.answer(text, reply_markup=markup)

@router.callback_query(F.data.startswith("r:"))
async def reroll_do(c: CallbackQuery):
    uid = c.from_user.id
    if not base.game.player(uid):
        return await c.answer("/start")
    try:
        base.game.earned_reroll(uid, int(c.data[2:]))
    except GameError:
        return await c.answer("❌", show_alert=True)
    await app.edit(c, base.profile(base.game.player(uid)))

@router.message(Command("player", "ban", "unban"), F.chat.type == "private")
async def admin_player(m: Message, command: CommandObject):
    if m.from_user.id not in app.ADMINS:
        return
    g = base.game
    try:
        uid = int(command.args or "")
    except ValueError:
        return await m.answer(f"/{command.command} USER_ID")
    if command.command != "player":
        g.set_ban(m.from_user.id, uid, command.command == "ban")
    p = g.player(uid)
    info = f"{p['name']} | 🪙 {p['coins']} | برد {p['wins']}" if p else "?"
    await m.answer(f"{uid}: {info}{' ⛔' if g.is_banned(uid) else ''}")

def install():
    plain_view, plain_profile = app.view, base.profile

    def view(uid, page):
        text, markup = plain_view(uid, page)
        if page in ("inv", "shop"):
            *rows, back = markup.inline_keyboard
            shown, i, total = paginate(rows, pages.get((uid, page), 0))
            if total > 1:
                shown += base.kb([("◀️", f"p:{page}:{i - 1}"), (f"{i + 1}/{total}", "p:noop:0"),
                                  ("▶️", f"p:{page}:{i + 1}")]).inline_keyboard
            markup.inline_keyboard = shown + [back]
        return text, markup

    def profile(p):
        text, markup = plain_profile(p)
        if p["heaven"]:
            text += "\n⛓ " + ("محدودیت آسمانی" if p["lang"] == "fa" else "Heavenly Restriction")
        return text, markup

    app.view, base.profile = view, profile
    app.router.message.outer_middleware(block_banned)
    app.router.callback_query.outer_middleware(block_banned)
    app.router.include_router(router)
    app.Game2 = Game7
