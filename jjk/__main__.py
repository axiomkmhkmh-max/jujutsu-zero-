"""Stable entry point: python -m jjk"""
import asyncio
from aiogram import F, Router
from aiogram.types import CallbackQuery
from . import app, run, bot as base
from .core import GameError
from .market import RECIPES
from . import pack1, war, ui4
from .warcore import Game6
from .stage2 import ITEMS

T = {"fa": dict(home="💠 بازار و رویداد", ev="🎪 رویداد", mk="🛒 بازار", sell="📤 عرضه", cr="⚒ ساخت", claim="🎁 دریافت",
                wins="برد", damage="آسیب به باس", done="دریافت شد", coins="سکه کافی نیست",
                materials="مواد کافی نیست", progress="هدف هنوز کامل نشده"),
     "en": dict(home="💠 Market & events", ev="🎪 Event", mk="🛒 Market", sell="📤 List item", cr="⚒ Craft",
                claim="🎁 Claim", wins="Wins", damage="Boss damage", done="Claimed", coins="Not enough coins",
                materials="Not enough materials", progress="Goal not reached yet")}
router = Router()
plain_view = app.view

def view(uid, page):
    text, markup = plain_view(uid, page)
    if page == "menu":
        t = T[base.game.player(uid)["lang"]]
        markup.inline_keyboard.insert(-1, base.kb([(t["home"], "e:home")]).inline_keyboard[0])
    return text, markup

def screen(uid, page):
    g, p = base.game, base.game.player(uid)
    t, fa = T[p["lang"]], p["lang"] == "fa"
    text, rows = f"{p['coins']} 🪙", []
    if page == "ev":
        ev, progress, claimed, _ = g.event(uid)
        text = f"<b>{ev[fa]}</b>\n{t[ev[2]]}: {progress}/{ev[3]} | {ev[4]} 🪙"
        rows = [[(t["done"] if claimed else t["claim"], "e:claim")]]
    elif page == "mk":
        rows = [[(f"{'↩️ ' if m['seller'] == uid else ''}{ITEMS[m['item']][fa]} - {m['price']} 🪙", f"e:take:{m['id']}")]
                for m in g.listings()]
        rows.append([(t["sell"], "e:sell")])
    elif page == "sell":
        rows = [[(f"{ITEMS[k][fa]} - {ITEMS[k][3] * pc // 100}", f"e:list:{k}:{pc}:{r['qty']}") for pc in (100, 150)]
                for k, r in g.owned(uid).items()]
    elif page == "cr":
        rows = [[(f"{ITEMS[out][fa]} = {n}× {ITEMS[i][fa]} + {c} 🪙", f"e:make:{out}:{g._qty(uid, i)}")]
                for out, (i, n, c) in RECIPES.items()]
    else:
        rows = [[(t["ev"], "e:ev"), (t["mk"], "e:mk")], [(t["cr"], "e:cr")]]
    back = "m:menu" if page == "home" else "e:home"
    return text, base.kb(*rows, [("🔙", back)])

@router.callback_query(F.data.startswith("e:"))
async def economy(c: CallbackQuery):
    g, uid = base.game, c.from_user.id
    p = g.player(uid)
    if not p:
        return await c.answer("/start")
    _, page, *args = c.data.split(":")
    try:
        if page == "claim":
            g.claim(uid); page = "ev"
        elif page == "take":
            g.take_listing(uid, int(args[0])); page = "mk"
        elif page == "list":
            g.list_item(uid, args[0], int(args[1]), int(args[2])); page = "mk"
        elif page == "make":
            g.craft(uid, args[0], int(args[1])); page = "cr"
        content = screen(uid, page)
    except GameError as e:
        return await c.answer(T[p["lang"]].get(str(e)) or base.TXT[p["lang"]][str(e)], show_alert=True)
    await app.edit(c, content)

app.view = view
app.router.include_router(router)
app.router.include_router(war.router)
app.Game2 = Game6
ui4.install()
asyncio.run(app.main())
