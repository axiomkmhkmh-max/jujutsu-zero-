import asyncio, html, os
from aiogram import Bot, Dispatcher, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardButton as B, InlineKeyboardMarkup, Message
from .combat import DOMAIN_COST
from .core import ENEMIES, TECHNIQUES, Game, GameError

TXT = {
 "fa": dict(tech="تکنیک", stats="جان {hp} | انرژی {ce} | حمله {atk} | دفاع {df}", reroll="🎲 ریرول ({n})", ok="✅ تأیید",
   fight="⚔️ مبارزه", lang="🌐 English", attack="👊 حمله", guard="🛡 دفاع", retreat="🏃 فرار", xp="تجربه {xp} | برد {wins}",
   warn="⚠️ دشمن ضربه سنگین آماده می‌کند!", won="🏆 پیروز شدی", lost="💀 شکست خوردی", fled="فرار کردی",
   flash="⚡ Black Flash!", hit="ضربه: {d} | آسیب: {t}", stale="این دکمه قدیمی است", cooldown="تکنیک هنوز آماده نیست",
   energy="انرژی کافی نیست", unconfirmed="اول شخصیت را تأیید کن",
   used="در هر مبارزه فقط یک بار", bleed="خون‌ریزی", burn="سوختگی", domain="دامنه", expand="گسترش دامنه"),
 "en": dict(tech="Technique", stats="HP {hp} | CE {ce} | ATK {atk} | DEF {df}", reroll="🎲 Reroll ({n})", ok="✅ Confirm",
   fight="⚔️ Fight", lang="🌐 فارسی", attack="👊 Attack", guard="🛡 Guard", retreat="🏃 Retreat", xp="XP {xp} | Wins {wins}",
   warn="⚠️ The enemy is winding up a heavy hit!", won="🏆 Victory", lost="💀 Defeat", fled="You retreated",
   flash="⚡ Black Flash!", hit="Dealt: {d} | Taken: {t}", stale="This button is out of date",
   cooldown="Technique is on cooldown", energy="Not enough energy", unconfirmed="Confirm your character first",
   used="Only once per battle", bleed="Bleed", burn="Burn", domain="Domain", expand="Domain Expansion"),
}
game: Game
dp = Dispatcher()

def style(text, data):
    """Telegram button colour: success=green, danger=red, primary=blue."""
    if text.startswith("🔴") or data.startswith(("m:sell:", "e:list:", "o:boss")) or data.endswith((":attack", ":retreat")):
        return "danger"
    if text.startswith("🟢") or data in ("ok", "fight") or data.startswith(("m:buy:", "m:eq:", "e:claim", "e:make:", "w:claim", "r:")):
        return "success"
    return "primary"

def kb(*rows):
    return InlineKeyboardMarkup(inline_keyboard=[[B(text=t, callback_data=d, style=style(t, d)) for t, d in r] for r in rows])

def profile(p):
    s = TXT[p["lang"]]
    name = TECHNIQUES[p["technique"]][p["lang"] == "fa"]
    text = f"<b>JUJUTSU: ZERO</b>\n<b>{html.escape(p['name'])}</b>\n{s['tech']}: {name}\n{s['stats'].format(**dict(p))}\n{s['xp'].format(**dict(p))}"
    if p["confirmed"]:
        rows = [[(s["fight"], "fight")]]
    else:
        rows = [[(s["ok"], "ok")]]
        if p["rerolls"]:
            rows[0].append((s["reroll"].format(n=p["rerolls"]), f"rr:{p['rolls']}"))
    return text, kb(*rows, [(s["lang"], "lang")])

def battle_view(p, b, note=""):
    s = TXT[p["lang"]]
    enemy = ENEMIES[b["enemy"]][p["lang"] == "fa"]
    text = f"<b>{enemy}</b>: {b['ehp']}\nHP {b['hp']} | CE {b['ce']}\n{note}"
    if b["status"] != "active":
        return f"{text}\n{s[b['status']]}", kb([(s["fight"], "fight"), ("👤", "me")])
    if b["turn"] % 3 == 0:
        text += f"\n{s['warn']}"
    key = f"a:{b['id']}:{b['turn']}:"
    tech = TECHNIQUES[p["technique"]]
    label = f"✨ {tech[p['lang'] == 'fa']} ({tech[4]})" + (f" ⏳{b['cd']}" if b["cd"] else "")
    x = game.effects(b["id"])
    active = [f"{s[k]}: {x[k]}" for k in ("bleed", "burn", "domain") if x[k]]
    if active:
        text += "\n" + " | ".join(active)
    rows = [[(s["attack"], key + "attack"), (label, key + "tech")],
            [(s["guard"], key + "guard"), (s["retreat"], key + "retreat")]]
    if not x["used"]:
        rows.append([(f"🌌 {s['expand']} ({DOMAIN_COST})", key + "domain")])
    return text, kb(*rows)

@dp.message(CommandStart(), F.chat.type == "private")
async def start(m: Message):
    text, markup = profile(game.register(m.from_user.id, m.from_user.first_name))
    await m.answer(text, reply_markup=markup, parse_mode="HTML")

@dp.callback_query()
async def on_button(c: CallbackQuery):
    uid = c.from_user.id
    p = game.player(uid)
    if not p:
        return await c.answer("/start")
    kind, *args = c.data.split(":")
    try:
        if kind == "a":
            b, d, t, flash = game.act(uid, int(args[0]), int(args[1]), args[2])
            s = TXT[p["lang"]]
            note = s["hit"].format(d=d, t=t) + (f"\n{s['flash']}" if flash else "")
            view = battle_view(game.player(uid), b, note)
        elif kind == "fight":
            view = battle_view(p, game.battle(uid))
        else:
            if kind == "rr":
                game.reroll(uid, int(args[0]))
            elif kind == "ok":
                game.confirm(uid)
            elif kind == "lang":
                game.toggle_lang(uid)
            view = profile(game.player(uid))
    except GameError as e:
        return await c.answer(TXT[p["lang"]][str(e)], show_alert=True)
    try:
        await c.message.edit_text(view[0], reply_markup=view[1], parse_mode="HTML")
    except TelegramBadRequest:
        pass  # unchanged or too old to edit
    await c.answer()

async def main():
    global game
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise SystemExit("BOT_TOKEN is not set")
    data_dir = os.getenv("RAILWAY_VOLUME_MOUNT_PATH", ".")  # set by Railway when a volume is attached
    game = Game(os.getenv("DB_PATH") or os.path.join(data_dir, "jjk.db"))
    await dp.start_polling(Bot(token))

if __name__ == "__main__":
    asyncio.run(main())
