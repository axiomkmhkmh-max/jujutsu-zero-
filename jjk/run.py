"""Entry point: everything in main.py plus the online features."""
import asyncio, html
from aiogram import F, Router
from aiogram.types import CallbackQuery
from . import app, main, content, bot as base
from .core import GameError
from .online import BOSS_HP, Game4
from .stage2 import CLANS

T = {"fa": dict(online="🌍 آنلاین", boss="👹 حمله به باس", duel="⚔️ دوئل", top="🏆 رتبه‌بندی", hp="جان باس",
                wait="هنوز زمان انتظار تمام نشده", alone="حریفی وجود ندارد", won="بردی", lost="باختی",
                dmg="آسیب شما", dead="باس شکست خورد و پاداش پخش شد"),
     "en": dict(online="🌍 Online", boss="👹 Hit boss", duel="⚔️ Duel", top="🏆 Rankings", hp="Boss HP",
                wait="Still on cooldown", alone="No opponent yet", won="You won", lost="You lost",
                dmg="Your damage", dead="The boss fell and rewards were paid")}
router = Router()
plain_view = app.view

def view(uid, page):
    text, markup = plain_view(uid, page)
    if page == "menu":
        t = T[base.game.player(uid)["lang"]]
        markup.inline_keyboard.insert(-1, base.kb([(t["online"], "o:home")]).inline_keyboard[0])
    return text, markup

@router.callback_query(F.data.startswith("o:"))
async def online(c: CallbackQuery):
    g, uid, action = base.game, c.from_user.id, c.data[2:]
    p = g.player(uid)
    if not p:
        return await c.answer("/start")
    t, fa, note = T[p["lang"]], p["lang"] == "fa", ""
    try:
        if action == "boss":
            damage, dead = g.strike(uid)
            note = f"{t['dmg']}: {damage}" + (f"\n{t['dead']}" if dead else "")
        elif action == "duel":
            won, foe = g.duel(uid)
            note = f"{t['won' if won else 'lost']}: {html.escape(foe)}"
        elif action == "top":
            lines = [f"{i}. {html.escape(n)} - {r}" for i, (n, r) in enumerate(g.top(), 1)]
            lines += [f"{CLANS[x['clan']][fa]}: {x['total']}" for x in g.clan_top()]
            note = "\n".join(lines) or "-"
    except GameError as e:
        return await c.answer(t.get(str(e)) or base.TXT[p["lang"]][str(e)], show_alert=True)
    text = f"{t['hp']}: {g.boss()['hp']}/{BOSS_HP}\n{note}"
    await app.edit(c, (text, base.kb([(t["boss"], "o:boss"), (t["duel"], "o:duel")],
                                     [(t["top"], "o:top")], [(base.TXT[p["lang"]]["fight"], "fight"), ("👤", "me")])))

app.view = view
app.router.include_router(router)
app.Game2 = Game4

if __name__ == "__main__":
    asyncio.run(app.main())
