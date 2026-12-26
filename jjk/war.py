"""Weekly clan war: boss damage and duel wins score points for your clan."""
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from .warcore import PRIZE, Game6
from .stage2 import CLANS
from . import bot as base

router = Router()

def report(uid):
    g, p = base.game, base.game.player(uid)
    fa = p["lang"] == "fa"
    lines = [f"{CLANS[r['clan']][fa]}: {r['total']}" for r in g.standings(g.week())]
    title = "⚔️ جنگ خاندان‌ها (این هفته)" if fa else "⚔️ Clan war (this week)"
    button = f"🎁 {'پاداش هفته قبل' if fa else 'Last week prize'} ({PRIZE})"
    return "\n".join([title] + (lines or ["-"])), base.kb([(button, "w:claim")], [("👤", "me")])

@router.message(Command("war"))
async def war(m: Message):
    if m.chat.type != "private" or not base.game.player(m.from_user.id):
        return
    text, markup = report(m.from_user.id)
    await m.answer(text, reply_markup=markup)

@router.callback_query(lambda c: c.data == "w:claim")
async def claim(c: CallbackQuery):
    if not base.game.player(c.from_user.id):
        return await c.answer("/start")
    ok = base.game.claim_war(c.from_user.id)
    await c.answer("✅" if ok else "❌", show_alert=True)
