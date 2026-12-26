"""Entry point: app.py plus Domain and status effects."""
import asyncio
from . import app, bot as base
from .combat import DOMAIN_COST, Game3

base.TXT["fa"]["used"] = "در هر مبارزه فقط یک بار"
base.TXT["en"]["used"] = "Only once per battle"
plain_view = base.battle_view

def battle_view(p, b, note=""):
    text, markup = plain_view(p, b, note)
    if b["status"] != "active":
        return text, markup
    x, fa = base.game.effects(b["id"]), p["lang"] == "fa"
    names = {"bleed": ("Bleed", "خون‌ریزی"), "burn": ("Burn", "سوختگی"), "domain": ("Domain", "دامنه")}
    active = [f"{n[fa]}: {x[k]}" for k, n in names.items() if x[k]]
    if active:
        text += "\n" + " | ".join(active)
    if not x["used"]:
        label = f"🌌 {'گسترش دامنه' if fa else 'Domain Expansion'} ({DOMAIN_COST})"
        markup.inline_keyboard.append(base.kb([(label, f"a:{b['id']}:{b['turn']}:domain")]).inline_keyboard[0])
    return text, markup

base.battle_view = battle_view
app.Game2 = Game3

if __name__ == "__main__":
    asyncio.run(app.main())
