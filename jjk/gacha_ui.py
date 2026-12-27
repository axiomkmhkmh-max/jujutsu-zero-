"""Summoning screen for registration."""
import asyncio
from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, Message
from . import app, bot as base
from .core import TECHNIQUES, GameError
from .gacha import RELICS, SPIRITS, TECH_ODDS, TIERS, Game8

router = Router()
DELAY = 2.5  # seconds the wheel spins before it is removed

def card(p):
    fa = p["lang"] == "fa"
    def line(icon, title, name, tier):
        t = TIERS[tier]
        return f"{icon} {title}: <b>{name}</b>\n     {t[2]} {t[fa]}"
    tech_tier, percent = TECH_ODDS[p["technique"]]
    lines = [line("🩸", "تکنیک" if fa else "Technique", TECHNIQUES[p["technique"]][fa], tech_tier) + f" • {percent}%"]
    for icon, title, table, key in (("👁", "نفرین همراه" if fa else "Cursed spirit", SPIRITS, p["spirit"]),
                                    ("🗡", "ابزار نفرینی" if fa else "Cursed relic", RELICS, p["relic"])):
        if key:
            lines.append(line(icon, title, table[key][fa], key) + f" • {TIERS[key][3]}%")
    head = "⛩ <b>آیین بیداری</b>" if fa else "⛩ <b>Awakening ritual</b>"
    return "\n\n".join([head] + lines)

def screen(p):
    text, markup = base.profile(p)
    odds = "📊 درصدها و رده‌ها" if p["lang"] == "fa" else "📊 Odds and tiers"
    markup.inline_keyboard.append(base.kb([(odds, "g:odds")]).inline_keyboard[0])
    return text, markup

async def spin(message):
    """Telegram animates the slot-machine dice itself; wait for it, then remove it."""
    wheel = await message.answer_dice(emoji="🎰")
    await asyncio.sleep(DELAY)
    try:
        await wheel.delete()
    except TelegramBadRequest:
        pass

@router.message(CommandStart(), F.chat.type == "private")
async def start(m: Message):
    p = base.game.register(m.from_user.id, m.from_user.first_name)
    if p["confirmed"]:
        return await base.start(m)
    await spin(m)
    text, markup = screen(p)
    await m.answer(text, reply_markup=markup, parse_mode="HTML")

@router.callback_query(F.data.startswith("rr:"))
async def reroll(c: CallbackQuery):
    uid = c.from_user.id
    p = base.game.player(uid)
    if not p:
        return await c.answer("/start")
    try:
        base.game.reroll(uid, int(c.data[3:]))
    except GameError as e:
        return await c.answer(base.TXT[p["lang"]][str(e)], show_alert=True)
    await c.answer()
    await c.message.edit_text("⛩ ...")  # hides the old buttons while the wheel spins
    await spin(c.message)
    text, markup = screen(base.game.player(uid))
    await c.message.edit_text(text, reply_markup=markup, parse_mode="HTML")

@router.callback_query(F.data == "g:odds")
async def odds(c: CallbackQuery):
    p = base.game.player(c.from_user.id)
    if not p:
        return await c.answer("/start")
    fa = p["lang"] == "fa"
    lines = [f"{t[2]} {t[fa]}: {t[3]}%" for t in TIERS.values()]
    lines += [""] + [f"{TIERS[tier][2]} {TECHNIQUES[k][fa]}: {pc}%" for k, (tier, pc) in TECH_ODDS.items()]
    lines.append(("⛓ محدودیت آسمانی: " if fa else "⛓ Heavenly Restriction: ") + "5%")
    await app.edit(c, ("\n".join(lines), base.kb([("👤", "me")])))

def install():
    plain = base.profile

    def profile(p):
        text, markup = plain(p)
        if p.get("spirit"):
            text += "\n\n" + card(p)
        return text, markup

    base.profile = profile
    app.router.include_router(router)
    app.Game2 = Game8
