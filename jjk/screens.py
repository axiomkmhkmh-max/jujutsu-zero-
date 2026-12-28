"""Every player panel. Each action returns an Out; bot.py turns it into Telegram messages."""
from . import catalog
from .catalog import RARITY, RARITY_OF, SORCERER_KEYS, TEACHES, CURSE_KEYS
from .combat import EFFECT
from .moves import DOMAIN_COST, TIERS as MOVE_TIERS, moveset, unlocked
from .core import ENEMIES, TECHNIQUES, GameError
from .gacha import RELICS, SPIRITS, TECH_ODDS, TIERS
from .market import EVENTS, RECIPES
from .online import BOSS_HP, PRIZE
from .rpg import FORGE_FEE, LISTING_PERCENTS, QUESTS
from .stage2 import CLANS, DUNGEONS, ITEMS
from .ui import Out, action, btn, chunk, esc, head, nav, paged

ERRORS = {
    "stale": ("این دکمه قدیمی شده", "This button is out of date"), "coins": ("کوگان کافی نیست", "Not enough Kogane"),
    "unconfirmed": ("اول شخصیتت را تأیید کن (/start)", "Confirm your character first (/start)"),
    "busy": ("اول مبارزه فعلی را تمام کن (نبرد)", "Finish your current battle first"),
    "cooldown": ("تکنیک هنوز آماده نیست", "Technique is on cooldown"), "energy": ("انرژی نفرینی کافی نیست", "Not enough CE"),
    "energy_out": ("انرژی گشت تمام شده؛ صبر کن یا غذا بخور", "Out of stamina; wait or eat something"),
    "used": ("در هر مبارزه فقط یک بار", "Only once per battle"), "level": ("سطحت برای اینجا کافی نیست", "Your level is too low"),
    "materials": ("مواد کافی نیست", "Not enough materials"), "known": ("این تکنیک را بلدی", "You already know it"),
    "claimed": ("امروز گرفته‌ای", "Already claimed today"), "progress": ("هنوز کامل نشده", "Not finished yet"),
    "wait": ("هنوز زمان انتظار تمام نشده", "Still on cooldown"), "alone": ("حریفی پیدا نشد", "No opponent yet"),
    "nodrop": ("غنیمتی روی زمین نیست", "Nothing to take"), "foe": ("حریف هنوز شخصیت ندارد", "Your opponent has no character yet"),
    "code": ("کد نامعتبر یا استفاده‌شده", "Invalid or used code"), "name": ("نام باید ۲ تا ۲۴ نویسه باشد", "Name needs 2-24 characters"),
}
SLOT_NAMES = {"weapon": ("⚔️ سلاح", "⚔️ Weapons"), "armor": ("🛡 زره", "🛡 Armor"), "charm": ("📿 طلسم", "📿 Charms"),
              "food": ("🍙 خوراکی", "🍙 Food"), "material": ("🧿 مواد نفرینی", "🧿 Materials"), "scroll": ("📜 طومار", "📜 Scrolls")}
STAT_NAMES = {"atk": ("حمله", "ATK"), "df": ("دفاع", "DEF"), "hp": ("جان", "HP"), "ce": ("انرژی", "CE"),
              "energy": ("انرژی گشت", "stamina"), "xp": ("تجربه", "XP"), "tech": ("آموزش تکنیک", "teaches")}


def error(ctx, e):
    pair = ERRORS.get(str(e), ERRORS["stale"])
    return Out(alert=ctx.t(*pair))


def iname(ctx, key):
    return f"{RARITY[RARITY_OF[key]][2]} {ctx.n(ITEMS[key])}"


def bonus_text(ctx, key):
    if ITEMS[key][2] == "scroll":
        return ctx.n(TECHNIQUES[TEACHES[key]])
    return "، ".join(f"+{v} {ctx.t(*STAT_NAMES[s])}" for s, v in ITEMS[key][4].items())


# ---- registration and home ---------------------------------------------------------------
def awakening(ctx):
    p = ctx.p
    tech = p["technique"]
    lines = [head(ctx, "آیین بیداری", "Awakening"), f"<b>{esc(p['name'])}</b>",
             f"🩸 {ctx.t('تکنیک', 'Technique')}: <b>{ctx.n(TECHNIQUES[tech])}</b>"
             + (f" ({TIERS[TECH_ODDS[tech][0]][2]} {TECH_ODDS[tech][1]}%)" if tech in TECH_ODDS else "")]
    for icon, title, table, key in (("👁", ctx.t("نفرین همراه", "Cursed spirit"), SPIRITS, p["spirit"]),
                                    ("🗡", ctx.t("ابزار نفرینی", "Relic"), RELICS, p["relic"])):
        if key:
            lines.append(f"{icon} {title}: <b>{ctx.n(table[key])}</b> {TIERS[key][2]}")
    clan = CLANS[p["clan"]]
    lines.append(f"🏯 {ctx.t('خاندان', 'Clan')}: {ctx.n(clan)}")
    if p["heaven"]:
        lines.append("⛓ <b>" + ctx.t("محدودیت آسمانی", "Heavenly Restriction") + "</b>")
    lines.append(f"\n❤️ {p['hp']} | 🌀 {p['ce']} | ⚔️ {p['atk']} | 🛡 {p['df']}")
    rows = [[btn(ctx.t("✅ تأیید", "✅ Confirm"), "ok")]]
    if p["rerolls"]:
        rows[0].append(btn(ctx.t(f"🎲 ریرول ({p['rerolls']})", f"🎲 Reroll ({p['rerolls']})"), "rr", p["rolls"]))
    rows.append([btn(ctx.t("📊 درصدها", "📊 Odds"), "odds"), btn("🌐 فارسی / English", "lang")])
    return Out("\n".join(lines), rows)


def start(ctx):
    p = ctx.game.register(ctx.uid, ctx.name)
    if p["confirmed"]:
        return home(ctx)
    out = awakening(ctx)
    out.dice = True
    return out


@action("ok")
def confirm(ctx, arg):
    ctx.game.confirm(ctx.uid)
    return home(ctx)


@action("rr")
def reroll(ctx, arg):
    ctx.game.reroll(ctx.uid, int(arg))
    return awakening(ctx)


@action("odds")
def odds(ctx, arg):
    lines = [f"{t[2]} {ctx.n(t)}: {t[3]}%" for t in TIERS.values()] + [""]
    lines += [f"{TIERS[tier][2]} {ctx.n(TECHNIQUES[k])}: {pc}%" for k, (tier, pc) in TECH_ODDS.items()]
    lines.append("⛓ " + ctx.t("محدودیت آسمانی", "Heavenly Restriction") + ": 5%")
    return Out("\n".join(lines), [nav(ctx, ("home",))])


@action("lang")
def lang(ctx, arg):
    ctx.game.toggle_lang(ctx.uid)
    ctx._fa = None
    return home(ctx)


def bar(value, top, width=10):
    filled = 0 if top <= 0 else max(0, min(width, round(width * value / top)))
    return "▰" * filled + "▱" * (width - filled)


@action("home")
def home(ctx, arg=""):
    p = ctx.p
    if not p["confirmed"]:
        return awakening(ctx)
    energy, _ = ctx.game.energy(ctx.uid)
    xp, level, t = p["xp"], p["level"], ctx.t
    low, high = 100 * (level - 1) ** 2, 100 * level ** 2
    banner = "⛩ ━━━━━━━━━━━━━━ ⛩"
    text = (f"{banner}\n{head(ctx, 'خانه', 'Home')}"
            f"👤 <b>{esc(p['name'])}</b> | {ctx.n(CLANS[p['clan']])}\n"
            f"✨ {t('تکنیک', 'Technique')}: <b>{ctx.n(TECHNIQUES[p['technique']])}</b>\n\n"
            f"⭐ {t('سطح', 'Level')} <b>{level}</b>  {bar(xp - low, high - low)}\n"
            f"{t('تجربه', 'XP')}: {xp}/{high}\n\n"
            f"❤️ {t('جان', 'HP')} {p['hp']}   🌀 {t('انرژی نفرینی', 'CE')} {p['ce']}\n"
            f"⚔️ {t('حمله', 'ATK')} {p['atk']}   🛡 {t('دفاع', 'DEF')} {p['df']}\n"
            f"⚡ {t('انرژی گشت', 'Stamina')}: {energy}/{ctx.game.cfg('energy_max')}\n"
            f"💴 {p['coins']} {t('کوگان', 'Kogane')}")
    if level < 6:
        text += "\n\n" + t("💡 از «گشت» شروع کن تا سطحت بالا بره.", "💡 Start with Explore to level up.")
    text += f"\n{banner}"
    rows = [[btn(t("🧭 گشت", "🧭 Explore"), "exp"), btn(t("⚔️ نبرد", "⚔️ Battle"), "bt")],
            [btn(t("🏯 دانجن", "🏯 Dungeons"), "dgn"), btn(t("🎴 احضار", "🎴 Summon"), "gch")],
            [btn(t("👤 پرونده", "👤 Profile"), "prof"), btn(t("🎒 کوله", "🎒 Bag"), "bag")],
            [btn(t("📜 مأموریت‌ها", "📜 Quests"), "qst"), btn(t("🛒 بازار", "🛒 Market"), "mkt")],
            [btn(t("✨ تکنیک‌ها", "✨ Techniques"), "tech"), btn(t("⚒ آهنگری", "⚒ Forge"), "frg")],
            [btn(t("🎁 پاداش روزانه", "🎁 Daily"), "dly"), btn(t("🏆 رتبه‌ها", "🏆 Ranking"), "rnk")],
            [btn(t("➕ بیشتر", "➕ More"), "more")]]
    return Out(text, rows)


GROUPS = {
    "adv": ((("🏯 دانجن", "🏯 Dungeons"), "dgn"), (("👹 باس جهانی", "👹 World boss"), "boss"),
            (("🎪 رویداد", "🎪 Event"), "evt"), (("⚔️ جنگ خاندان", "⚔️ Clan war"), "war")),
    "grow": ((("🎴 احضار", "🎴 Summon"), "gch"), (("🧑‍🤝‍🧑 همراهان", "🧑‍🤝‍🧑 Companions"), "pty"),
             (("✨ تکنیک‌ها", "✨ Techniques"), "tech"), (("⚒ آهنگری", "⚒ Forge"), "frg")),
    "soc": ((("🏆 رتبه‌ها", "🏆 Ranking"), "rnk"), (("🤺 دوئل", "🤺 Duel"), "duel"),
            (("🛒 بازار", "🛒 Market"), "mkt")),
    "info": ((("📚 دانشنامه", "📚 Codex"), "cdx"), (("❓ راهنما", "❓ Help"), "hlp"), (("⚙️ تنظیمات", "⚙️ Settings"), "set")),
}
GROUP_TITLES = {"adv": ("🗺 ماجراجویی", "🗺 Adventure"), "grow": ("💪 رشد", "💪 Growth"),
                "soc": ("👥 اجتماعی", "👥 Social"), "info": ("📚 دانش و تنظیمات", "📚 Info & settings")}


@action("more")
def more(ctx, arg):
    rows = chunk([btn(ctx.t(*v), "mg", k) for k, v in GROUP_TITLES.items()])
    lines = [f"<b>{ctx.t(*GROUP_TITLES[k])}</b>\n" + " • ".join(ctx.t(*label).split(" ", 1)[1] for label, _ in GROUPS[k])
             for k in GROUP_TITLES]
    return Out(head(ctx, "بیشتر", "More") + "\n\n".join(lines), rows + [nav(ctx)])


@action("mg")
def menu_group(ctx, arg):
    rows = chunk([btn(ctx.t(*label), code) for label, code in GROUPS[arg]])
    return Out(head(ctx, *GROUP_TITLES[arg]) + ctx.t("یکی را انتخاب کن:", "Pick one:"), rows + [nav(ctx, ("more",))])


# ---- profile ------------------------------------------------------------------------------
@action("prof")
def profile(ctx, arg):
    p, g = ctx.p, ctx.game
    worn = [k for k, r in g.owned(ctx.uid).items() if r["equipped"] and k in ITEMS]
    comp = p["companion"]
    text = (head(ctx, "پروفایل", "Profile") + f"<b>{esc(p['name'])}</b> | {ctx.t('سطح', 'Lv')} {p['level']}\n"
            f"✨ {ctx.n(TECHNIQUES[p['technique']])}\n🏯 {ctx.n(CLANS[p['clan']])}\n"
            f"❤️ {p['hp']} | 🌀 {p['ce']} | ⚔️ {p['atk']} | 🛡 {p['df']}\n"
            f"🏅 {ctx.t('برد', 'Wins')} {p['wins']} | PvP {g.rating(ctx.uid)['rating']} | 💴 {p['coins']}\n"
            f"🧑‍🤝‍🧑 {ctx.n(SORCERER_KEYS[comp]) if comp in SORCERER_KEYS else '—'}\n"
            + ("\n".join(f"{iname(ctx, k)}" for k in worn) or ctx.t("چیزی نپوشیده‌ای", "Nothing equipped")))
    rows = [[btn(ctx.t("🎒 کوله", "🎒 Bag"), "bag"), btn(ctx.t("✨ تکنیک‌ها", "✨ Techniques"), "tech")],
            [btn(ctx.t("🧑‍🤝‍🧑 همراهان", "🧑‍🤝‍🧑 Companions"), "pty")], nav(ctx)]
    return Out(text, rows)


# ---- bag and items ----------------------------------------------------------------------
@action("bag")
def bag(ctx, arg):
    counts = {s: sum(r["qty"] for _, r in ctx.game.bag(ctx.uid, s)) for s in SLOT_NAMES}
    rows = chunk([btn(f"{ctx.t(*v)} ({counts[s]})", "bg", f"{s}.0") for s, v in SLOT_NAMES.items()])
    return Out(head(ctx, "کوله", "Bag"), rows + [nav(ctx)])


@action("bg")
def bag_list(ctx, arg):
    slot, page = arg.split(".")
    rows = [[btn(f"{'✅ ' if r['equipped'] else ''}{iname(ctx, k)} ×{r['qty']}", "iv", k)] for k, r in ctx.game.bag(ctx.uid, slot)]
    text = head(ctx, *SLOT_NAMES[slot]) + ("" if rows else ctx.t("خالی است", "Empty"))
    return Out(text, paged(rows, page, "bg", f"{slot}.") + [nav(ctx, ("bag",))])


@action("iv")
def item_view(ctx, key):
    g, p = ctx.game, ctx.p
    qty, slot = g._qty(ctx.uid, key), ITEMS[key][2]
    if not qty:
        return bag(ctx, "")
    r = RARITY[RARITY_OF[key]]
    text = (f"<b>{iname(ctx, key)}</b>\n{ctx.n(r)} | {ctx.t(*SLOT_NAMES[slot])}\n{bonus_text(ctx, key)}\n"
            f"{ctx.t('تعداد', 'Owned')}: {qty} | {ctx.t('ارزش', 'Value')}: {ITEMS[key][3]} 💴")
    rows = []
    if slot in ("weapon", "armor", "charm"):
        worn = g.owned(ctx.uid)[key]["equipped"]
        rows.append([btn(ctx.t("❌ درآوردن", "❌ Unequip"), "ueq", key) if worn else btn(ctx.t("✅ پوشیدن", "✅ Equip"), "eq", key)])
    else:
        rows.append([btn(ctx.t("▶️ استفاده", "▶️ Use"), "use", key)])
    rows.append([btn(ctx.t(f"💰 فروش {ITEMS[key][3] // 2}", f"💰 Sell {ITEMS[key][3] // 2}"), "sell", f"{key}.{qty}"),
                 btn(ctx.t("📤 آگهی در بازار", "📤 List"), "ml", key)])
    rows.append([btn(ctx.t("🔨 حراج ۲۴ ساعته", "🔨 Auction 24h"), "ao", f"{key}.{qty}")])
    if slot != "scroll" and RARITY_OF[key] < 4 and qty >= 3:
        rows.append([btn(ctx.t(f"⚒ ترکیب ۳تایی ({FORGE_FEE[RARITY_OF[key]]})", f"⚒ Merge 3 ({FORGE_FEE[RARITY_OF[key]]})"), "fg", f"{key}.{qty}")])
    return Out(text, rows + [nav(ctx, ("bg", f"{slot}.0"))])


@action("eq")
def equip(ctx, key):
    ctx.game.equip(ctx.uid, key)
    return item_view(ctx, key)


@action("ueq")
def unequip(ctx, key):
    ctx.game.unequip(ctx.uid, key)
    return item_view(ctx, key)


@action("use")
def use(ctx, key):
    kind, value = ctx.game.use(ctx.uid, key)
    out = item_view(ctx, key)
    out.alert = (ctx.t("یاد گرفتی: ", "Learned: ") + ctx.n(TECHNIQUES[value]) if kind == "tech"
                 else f"+{value} {ctx.t(*STAT_NAMES[kind])}")
    return out


@action("sell")
def sell(ctx, arg):
    key, qty = arg.split(".")
    ctx.game.sell(ctx.uid, key, int(qty))
    out = item_view(ctx, key)
    out.alert = f"+{ITEMS[key][3] // 2} 💴"
    return out


@action("fg")
def merge(ctx, arg):
    key, qty = arg.split(".")
    made = ctx.game.forge(ctx.uid, key, int(qty))
    out = item_view(ctx, made)
    out.alert = ctx.t("ساخته شد!", "Forged!")
    return out


@action("frg")
def forge_menu(ctx, arg):
    rows = [[btn(f"{ctx.n(ITEMS[o])} = {n}× {ctx.n(ITEMS[i])} + {c} 💴", "mk1", f"{o}.{ctx.game._qty(ctx.uid, i)}")]
            for o, (i, n, c) in RECIPES.items()]
    text = head(ctx, "آهنگری", "Forge") + ctx.t("سه نسخه از یک آیتم را از داخل کوله ترکیب کن تا آیتمی یک رده بالاتر بگیری. دستورهای ویژه:",
                                               "Merge three copies of an item from your bag for one of the next rarity. Recipes:")
    return Out(text, rows + [nav(ctx, ("mg", "grow"))])


@action("mk1")
def craft(ctx, arg):
    out_key, qty = arg.split(".")
    ctx.game.craft(ctx.uid, out_key, int(qty))
    return item_view(ctx, out_key)


# ---- market ------------------------------------------------------------------------------
@action("mkt")
def market(ctx, arg):
    t = ctx.t
    rows = [[btn(t("🏪 فروشگاه", "🏪 Shop"), "shp"), btn(t("👥 بازار بازیکنان", "👥 Player market"), "mkb", 0)],
            [btn(t("🔨 حراج", "🔨 Auction"), "mka", 0), btn(t("📤 آگهی‌های من", "📤 My listings"), "mkm", 0)], nav(ctx)]
    return Out(head(ctx, "بازار", "Market") + t(f"💴 {ctx.p['coins']}\nبرای فروش، از کوله آیتم را باز کن.",
                                              f"💴 {ctx.p['coins']}\nTo sell, open an item in your bag."), rows)


@action("shp")
def shop(ctx, arg):
    rows = chunk([btn(ctx.t(*v), "sc", f"{s}.0") for s, v in SLOT_NAMES.items()])
    return Out(head(ctx, "فروشگاه", "Shop") + ctx.t("آیتم‌های افسانه‌ای و درجه ویژه فقط از گشت، دانجن و غنیمت می‌آیند.",
                                                  "Legendary and special-grade items only drop."), rows + [nav(ctx, ("mkt",))])


@action("sc")
def shop_list(ctx, arg):
    slot, page = arg.split(".")
    rows = [[btn(f"{iname(ctx, k)} — {ITEMS[k][3]}", "sv", k)] for k in sorted(ctx.game.shop(slot), key=lambda k: (ITEMS[k][3], k))]
    return Out(head(ctx, *SLOT_NAMES[slot]) + f"💴 {ctx.p['coins']}", paged(rows, page, "sc", f"{slot}.") + [nav(ctx, ("shp",))])


@action("sv")
def shop_view(ctx, key):
    qty = ctx.game._qty(ctx.uid, key)
    text = f"<b>{iname(ctx, key)}</b>\n{bonus_text(ctx, key)}\n💰 {ITEMS[key][3]} | 💴 {ctx.p['coins']} | {ctx.t('داری', 'Owned')}: {qty}"
    return Out(text, [[btn(ctx.t("✅ خرید", "✅ Buy"), "buy", f"{key}.{qty}")], nav(ctx, ("sc", f"{ITEMS[key][2]}.0"))])


@action("buy")
def buy(ctx, arg):
    key, qty = arg.split(".")
    ctx.game.buy(ctx.uid, key, int(qty))
    out = shop_view(ctx, key)
    out.alert = ctx.t("خریدی ✅", "Bought ✅")
    return out


@action("ml")
def list_menu(ctx, key):
    qty = ctx.game._qty(ctx.uid, key)
    rows = chunk([btn(f"{ITEMS[key][3] * pc // 100} 💴 ({pc}%)", "mkav", f"{key}.{pc}.{qty}") for pc in LISTING_PERCENTS])
    return Out(f"<b>{iname(ctx, key)}</b>\n{ctx.t('قیمت آگهی؟', 'Asking price?')} ({ctx.t('مالیات', 'tax')} {ctx.game.cfg('market_tax')}%)",
               rows + [nav(ctx, ("iv", key))])


@action("mkav")
def list_do(ctx, arg):
    key, percent, qty = arg.split(".")
    ctx.game.list_item(ctx.uid, key, int(percent), int(qty))
    return my_listings(ctx, 0)


@action("mkb")
def listings(ctx, page):
    rows = [[btn(f"{iname(ctx, m['item'])} — {m['price']}", "mkv", m["id"])] for m in ctx.game.listings()]
    text = head(ctx, "بازار بازیکنان", "Player market") + ("" if rows else ctx.t("آگهی‌ای نیست", "No listings"))
    return Out(text, paged(rows, page, "mkb") + [nav(ctx, ("mkt",))])


@action("mkv")
def listing_view(ctx, lid):
    m = ctx.game.db.execute("SELECT * FROM market WHERE id=? AND status='open'", (int(lid),)).fetchone()
    if not m:
        raise GameError("stale")
    mine = m["seller"] == ctx.uid
    text = f"<b>{iname(ctx, m['item'])}</b>\n{bonus_text(ctx, m['item'])}\n💰 {m['price']} 💴"
    act = btn(ctx.t("↩️ برداشتن آگهی", "↩️ Cancel"), "mkc", m["id"]) if mine else btn(ctx.t("✅ خرید", "✅ Buy"), "mkby", m["id"])
    return Out(text, [[act], nav(ctx, ("mkb", 0))])


@action("mkby")
@action("mkc")
def listing_take(ctx, lid):
    ctx.game.take_listing(ctx.uid, int(lid))
    out = listings(ctx, 0)
    out.alert = "✅"
    return out


@action("mkm")
def my_listings(ctx, page):
    rows = [[btn(f"{iname(ctx, m['item'])} — {m['price']}", "mkv", m["id"])] for m in ctx.game.listings(ctx.uid)]
    text = head(ctx, "آگهی‌های من", "My listings") + ("" if rows else ctx.t("آگهی نداری", "None"))
    return Out(text, paged(rows, page, "mkm") + [nav(ctx, ("mkt",))])


@action("mka")
def auctions(ctx, page):
    now = ctx.game.clock()
    rows = [[btn(f"{iname(ctx, a['item'])} — {a['bid']} ⏳{max(1, int((a['ends'] - now) // 3600))}h", "av", a["id"])]
            for a in ctx.game.auctions()]
    text = head(ctx, "حراج", "Auction") + ("" if rows else ctx.t("حراجی باز نیست", "No auctions"))
    return Out(text, paged(rows, page, "mka") + [nav(ctx, ("mkt",))])


@action("av")
def auction_view(ctx, aid):
    ctx.game.auction_settle()
    a = ctx.game.db.execute("SELECT * FROM auctions WHERE id=? AND status='open'", (int(aid),)).fetchone()
    if not a:
        raise GameError("stale")
    leader = ctx.t("پیشنهاد اول با توست", "Open") if not a["bidder"] else (ctx.t("تو جلویی ✅", "You lead ✅") if a["bidder"] == ctx.uid else "")
    offer = a["bid"] + max(10, a["bid"] // 10) if a["bidder"] else a["bid"]
    rows = [] if ctx.uid in (a["seller"], a["bidder"]) else [[btn(f"💰 {offer}", "bid", f"{a['id']}.{a['bid']}")]]
    return Out(f"<b>{iname(ctx, a['item'])}</b>\n{bonus_text(ctx, a['item'])}\n🔨 {a['bid']} 💴\n{leader}", rows + [nav(ctx, ("mka", 0))])


@action("ao")
def auction_open(ctx, arg):
    key, qty = arg.split(".")
    ctx.game.auction_open(ctx.uid, key, int(qty))
    return auctions(ctx, 0)


@action("bid")
def bid(ctx, arg):
    aid, seen = arg.split(".")
    ctx.game.bid(ctx.uid, int(aid), int(seen))
    return auction_view(ctx, aid)


# ---- battles ---------------------------------------------------------------------------
def battle_view(ctx, b, note=""):
    p, g = ctx.p, ctx.game
    enemy = ctx.n(ENEMIES[b["enemy"]])
    text = f"👹 <b>{enemy}</b>: ❤️ {b['ehp']}\n👤 <b>{esc(p['name'])}</b>: ❤️ {b['hp']} | 🌀 {b['ce']}\n{note}"
    if b["status"] != "active":
        result = {"won": ctx.t("🏆 پیروز شدی", "🏆 Victory"), "lost": ctx.t("💀 شکست خوردی", "💀 Defeat"),
                  "fled": ctx.t("🏃 فرار کردی", "🏃 You fled")}[b["status"]]
        again = btn(ctx.t("🧭 گشت", "🧭 Explore"), "exp")
        if b["enemy"].startswith("d_"):
            key = b["enemy"].split("_")[1]
            again = btn(ctx.t("🏯 ادامه دانجن", "🏯 Continue"), "dgs", key)
        return Out(f"{text}\n{result}", [[again, btn(ctx.t("⚔️ نبرد", "⚔️ Battle"), "bt")], nav(ctx)])
    if b["turn"] % 3 == 0:
        text += "\n" + ctx.t("⚠️ دشمن ضربه سنگین آماده می‌کند!", "⚠️ Heavy hit incoming!")
    x = g.effects(b["id"])
    names = {"bleed": ctx.t("خون‌ریزی", "Bleed"), "burn": ctx.t("سوختگی", "Burn"), "domain": ctx.t("قلمرو", "Domain")}
    active = [f"{names[k]}: {x[k]}" for k in names if x[k]]
    if active:
        text += "\n" + " | ".join(active)
    key = f"{b['id']}.{b['turn']}."
    moves, finisher = moveset(p["technique"], EFFECT[p["technique"]])
    rows = [[btn(ctx.t("👊 حمله", "👊 Attack"), "ba", key + "attack"), btn(ctx.t("🛡 دفاع", "🛡 Guard"), "ba", key + "guard")]]
    buttons = []
    for i, move in unlocked(p["technique"], p["level"], EFFECT[p["technique"]]):
        tier = move[2]
        wait = f" ⏳{b['cd']}" if b["cd"] and tier > 1 else ""
        buttons.append(btn(f"{ctx.n(move)} {MOVE_TIERS[tier][0]}{wait}", "ba", f"{key}m{i}"))
    rows += chunk(buttons)
    if not x["used"]:
        name = finisher[1] if ctx.fa else finisher[0]
        kind = ctx.t("قلمرو", "Domain") if finisher[2] else ctx.t("فن نهایی", "Finisher")
        rows.append([btn(f"🌌 {kind}: {name} {DOMAIN_COST}", "ba", key + "domain")])
    rows.append([btn(ctx.t("🏃 فرار", "🏃 Flee"), "run", key + "retreat")])
    text += "\n" + ctx.t("عدد کنار هر حرکت = انرژی نفرینی لازم", "Number on a move = cursed energy cost")
    return Out(text, rows)


@action("bt")
def fight(ctx, arg):
    return battle_view(ctx, ctx.game.battle(ctx.uid))


@action("ba")
@action("run")
def act(ctx, arg):
    battle_id, turn, move = arg.split(".")
    b, dealt, taken, flash = ctx.game.act(ctx.uid, int(battle_id), int(turn), move)
    note = ctx.t(f"ضربه: {dealt} | آسیب: {taken}", f"Dealt: {dealt} | Taken: {taken}")
    if flash:
        note += "\n⚡ " + ctx.t("برق سیاه!", "Black Flash!")
    return battle_view(ctx, b, note)


@action("exp")
def explore(ctx, arg):
    if ctx.game.active_battle(ctx.uid):
        return battle_view(ctx, ctx.game.active_battle(ctx.uid))
    r = ctx.game.explore(ctx.uid)
    if r["kind"] == "battle":
        return battle_view(ctx, ctx.game.active_battle(ctx.uid), ctx.t("یک نفرین ظاهر شد!", "A curse appears!"))
    if r["kind"] == "event":
        text = f"📍 <b>{ctx.n(EVENTS[r['event']])}</b>\n{ctx.t('ماجرا را حل کردی.', 'You handled it.')}\n+{r['coins']} 💴  +{r['xp']} ⭐"
    elif r["kind"] == "item":
        text = f"🎁 {ctx.t('چیزی پیدا کردی', 'You found')}:\n<b>{iname(ctx, r['item'])}</b>\n{bonus_text(ctx, r['item'])}"
    else:
        text = f"💴 +{r['coins']}  ⭐ +{r['xp']}"
    energy, _ = ctx.game.energy(ctx.uid)
    return Out(f"{text}\n\n⚡ {energy}", [[btn(ctx.t("🧭 دوباره", "🧭 Again"), "exp")], nav(ctx)])


# ---- dungeons ------------------------------------------------------------------------------
GRADES = [("درجه ۴", "Grade 4"), ("درجه ۳", "Grade 3"), ("درجه ۲", "Grade 2"), ("درجه ۱", "Grade 1"), ("درجه ویژه", "Special")]


@action("dgn")
def dungeons(ctx, arg):
    level = ctx.p["level"]
    rows = chunk([btn(f"{'🔓' if level >= 1 + 4 * i else '🔒'} {ctx.t(*v)} ({ctx.t('سطح', 'Lv')} {1 + 4 * i})", "dgd", f"{i}.0")
                  for i, v in enumerate(GRADES)])
    return Out(head(ctx, "دانجن‌ها", "Dungeons") + f"{len(DUNGEONS)} {ctx.t('دانجن', 'dungeons')}", rows + [nav(ctx)])


@action("dgd")
def dungeon_list(ctx, arg):
    grade, page = map(int, arg.split("."))
    rows = [[btn(ctx.n(v), "dgv", k)] for k, v in DUNGEONS.items() if ctx.game.dungeon_grade(k) == grade]
    return Out(head(ctx, *GRADES[grade]), paged(rows, page, "dgd", f"{grade}.") + [nav(ctx, ("dgn",))])


@action("dgv")
def dungeon_view(ctx, key):
    v = DUNGEONS[key]
    run = ctx.game.db.execute("SELECT floor FROM runs WHERE user_id=? AND dungeon=?", (ctx.uid, key)).fetchone()
    text = (f"🏯 <b>{ctx.n(v)}</b>\n{ctx.t('طبقه', 'Floors')}: {(run['floor'] if run else 0) + 1}/{len(v[2])}\n"
            f"{ctx.t('پاداش', 'Reward')}: {v[3]} 💴 + {iname(ctx, v[4])}")
    return Out(text, [[btn(ctx.t("⚔️ ورود", "⚔️ Enter"), "dgs", key)], nav(ctx, ("dgd", f"{ctx.game.dungeon_grade(key)}.0"))])


@action("dgs")
def dungeon_start(ctx, key):
    return battle_view(ctx, ctx.game.enter(ctx.uid, key))


# ---- summoning, companions, techniques ---------------------------------------------------
@action("gch")
def summon_menu(ctx, arg):
    cost = ctx.game.cfg("summon_cost")
    text = (head(ctx, "احضار", "Summon") + ctx.t(f"{len(SORCERER_KEYS)} جادوگر. هر احضار {cost} کوگان.\nتکراری: یک‌چهارم کوگان برمی‌گردد.",
                                              f"{len(SORCERER_KEYS)} sorcerers. {cost} Kogane each.") + f"\n💴 {ctx.p['coins']}")
    return Out(text, [[btn(ctx.t("🎴 احضار کن", "🎴 Summon"), "sum")], [btn(ctx.t("🧑‍🤝‍🧑 همراهان", "🧑‍🤝‍🧑 Companions"), "pty")], nav(ctx)])


@action("sum")
def summon(ctx, arg):
    key, new, refund = ctx.game.summon(ctx.uid)
    g = SORCERER_KEYS[key][2]
    text = f"🎴 {RARITY[g][2]} <b>{ctx.n(SORCERER_KEYS[key])}</b>\n{ctx.t(*GRADES[g])}\n" + (
        ctx.t("همراه جدید!", "New companion!") if new else ctx.t(f"تکراری؛ {refund} کوگان برگشت", f"Duplicate; {refund} Kogane back"))
    return Out(text, [[btn(ctx.t("✅ همراه من شو", "✅ Set active"), "pt", key), btn(ctx.t("🎴 دوباره", "🎴 Again"), "sum")], nav(ctx, ("gch",))])


@action("pty")
def companions(ctx, page):
    active = ctx.p["companion"]
    rows = [[btn(f"{'✅ ' if k == active else ''}{RARITY[SORCERER_KEYS[k][2]][2]} {ctx.n(SORCERER_KEYS[k])} ×{n}", "pt", k)]
            for k, n in ctx.game.companions(ctx.uid)]
    text = head(ctx, "همراهان", "Companions") + ("" if rows else ctx.t("هنوز کسی را احضار نکرده‌ای", "None yet"))
    return Out(text, paged(rows, page, "pty") + [nav(ctx, ("mg", "grow"))])


@action("pt")
def companion_set(ctx, key):
    ctx.game.set_companion(ctx.uid, key)
    return companions(ctx, 0)


def move_list(ctx, tech):
    """Readable list of a technique's moves with unlock levels."""
    moves, finisher = moveset(tech, EFFECT[tech])
    level = ctx.p["level"]
    marks = {"bleed": ("خون‌ریزی", "bleed"), "stun": ("گیج‌کننده", "stun"), "shield": ("سپر", "shield"),
             "heal": ("ترمیم", "heal")}
    lines = []
    for move in moves:
        tag = f" | {ctx.t(*marks[move[3]])}" if move[3] in marks else ""
        lock = "✅" if level >= move[4] else f"🔒 {ctx.t('سطح', 'Lv')} {move[4]}"
        lines.append(f"{lock} <b>{ctx.n(move)}</b>: {MOVE_TIERS[move[2]][0]} {ctx.t('انرژی', 'CE')}{tag}")
    kind = ctx.t("گسترش قلمرو", "Domain Expansion") if finisher[2] else ctx.t("فن نهایی", "Finisher")
    lines.append(f"🌌 {kind}: <b>{finisher[1] if ctx.fa else finisher[0]}</b>: {DOMAIN_COST} {ctx.t('انرژی', 'CE')}")
    return "\n".join(lines)


@action("tech")
def techniques(ctx, page):
    current = ctx.p["technique"]
    rows = [[btn(f"{ctx.n(TECHNIQUES[k])} ({TECHNIQUES[k][3]})", "ts", k)] for k in ctx.game.techniques(ctx.uid) if k != current]
    text = head(ctx, "تکنیک‌ها", "Techniques") + (f"{ctx.t('فعال', 'Active')}: <b>{ctx.n(TECHNIQUES[current])}</b>\n\n"
                                               + move_list(ctx, current) + "\n\n"
                                               + ctx.t("تکنیک جدید با «طومار» یاد گرفته می‌شود.", "Learn more with scrolls."))
    return Out(text, paged(rows, page, "tech") + [nav(ctx, ("prof",))])


@action("ts")
def technique_set(ctx, key):
    ctx.game.set_technique(ctx.uid, key)
    return techniques(ctx, 0)


# ---- daily, quests, events, ranking ------------------------------------------------------
@action("dly")
def daily(ctx, arg):
    coins, xp, streak = ctx.game.daily(ctx.uid)
    return Out(head(ctx, "جایزه روزانه", "Daily") + f"+{coins} 💴  +{xp} ⭐\n🔥 {streak}", [nav(ctx)])


@action("qst")
def quests(ctx, arg):
    lines, rows = [head(ctx, "مأموریت‌های امروز", "Today's quests")], []
    for q, progress, claimed in ctx.game.quest_list(ctx.uid):
        target, reward, fa, en = QUESTS[q]
        lines.append(f"{'✅' if claimed else '▫️'} {ctx.t(fa, en)}: {min(progress, target)}/{target} — {reward} 💴")
        if progress >= target and not claimed:
            rows.append([btn(f"🎁 {ctx.t(fa, en)}", "qc", q)])
    return Out("\n".join(lines), rows + [nav(ctx)])


@action("qc")
def quest_claim(ctx, q):
    ctx.game.claim_quest(ctx.uid, q)
    out = quests(ctx, "")
    out.alert = "✅"
    return out


@action("evt")
def event(ctx, arg):
    ev, progress, claimed, _ = ctx.game.event(ctx.uid)
    metric = ctx.t("برد", "Wins") if ev[2] == "wins" else ctx.t("آسیب به باس", "Boss damage")
    text = head(ctx, "رویداد امروز", "Today's event") + f"<b>{ctx.n(ev)}</b>\n{metric}: {progress}/{ev[3]}\n🎁 {ev[4]} 💴"
    rows = [] if claimed else [[btn(ctx.t("🎁 دریافت", "🎁 Claim"), "ec")]]
    return Out(text, rows + [nav(ctx, ("mg", "adv"))])


@action("ec")
def event_claim(ctx, arg):
    ctx.game.claim(ctx.uid)
    return event(ctx, "")


def boss_name(ctx, boss_id):
    pool = [k for k, g in CURSE_KEYS if g == 4]
    return ctx.n(ENEMIES[pool[boss_id % len(pool)]])


@action("boss")
def boss(ctx, note):
    b = ctx.game.boss()
    text = head(ctx, "باس جهانی", "World boss") + f"👹 <b>{boss_name(ctx, b['id'])}</b>\n❤️ {b['hp']}/{BOSS_HP}\n{note}"
    return Out(text, [[btn(ctx.t("⚔️ حمله", "⚔️ Strike"), "bh")], nav(ctx, ("mg", "adv"))])


@action("bh")
def boss_hit(ctx, arg):
    damage, dead = ctx.game.strike(ctx.uid)
    note = ctx.t(f"آسیب تو: {damage}", f"Your damage: {damage}")
    if dead:
        note += "\n" + ctx.t("🏆 باس شکست خورد و پاداش پخش شد", "🏆 Boss down, rewards paid")
    return boss(ctx, note)


@action("war")
def war(ctx, arg):
    g = ctx.game
    lines = [head(ctx, "جنگ خاندان‌ها", "Clan war")]
    lines += [f"{ctx.n(CLANS[r['clan']])}: {r['total']}" for r in g.standings(g.week())] or ["—"]
    return Out("\n".join(lines), [[btn(ctx.t(f"🎁 جایزه هفته قبل ({PRIZE})", f"🎁 Last week ({PRIZE})"), "wc")], nav(ctx, ("mg", "adv"))])


@action("wc")
def war_claim(ctx, arg):
    return Out(alert="✅" if ctx.game.claim_war(ctx.uid) else "❌")


RANKS = {"xp": ("⭐ سطح", "⭐ Level"), "wins": ("🏅 برد", "🏅 Wins"), "coins": ("💴 ثروت", "💴 Wealth"), "pvp": ("🤺 دوئل", "🤺 PvP")}


@action("rnk")
def ranking(ctx, kind):
    kind = kind or "xp"
    lines = [head(ctx, *RANKS[kind])]
    for i, (name, score) in enumerate(ctx.game.ranking(kind), 1):
        lines.append(f"{i}. {esc(name)} — {ctx.game.level_of(score) if kind == 'xp' else score}")
    rows = chunk([btn(ctx.t(*v), "rnk", k) for k, v in RANKS.items()])
    return Out("\n".join(lines), rows + [nav(ctx)])


@action("duel")
def duel_info(ctx, arg):
    text = head(ctx, "دوئل", "Duel") + ctx.t("در گروه روی پیام حریف ریپلای کن و بنویس «دوئل» (یا «دوئل 200» با شرط).",
                                           "In a group, reply to someone with «duel» (or «duel 200» to bet).")
    return Out(text, [[btn(ctx.t("🎲 حریف تصادفی", "🎲 Random opponent"), "rd")], nav(ctx, ("mg", "soc"))])


@action("rd")
def random_duel(ctx, arg):
    won, foe = ctx.game.duel(ctx.uid)
    return Out(f"{ctx.t('بردی 🏆', 'You won 🏆') if won else ctx.t('باختی 💀', 'You lost 💀')} — {esc(foe)}", [nav(ctx, ("duel",))])


def challenge(ctx, stake):
    foe_id, foe_name = ctx.reply
    duel_id = ctx.game.challenge(ctx.uid, foe_id, stake)
    text = f"🤺 <b>{esc(ctx.p['name'])}</b> ⟶ <b>{esc(foe_name)}</b>\n" + (f"💰 {stake}\n" if stake else "") + ctx.t("قبول می‌کنی؟", "Accept?")
    return Out(text, [[btn(ctx.t("✅ قبول", "✅ Accept"), "dua", duel_id, True), btn(ctx.t("❌ رد", "❌ Decline"), "dud", duel_id, True)]], new=True)


@action("dua")
@action("dud")
def duel_answer(ctx, duel_id, accept=True):
    result = ctx.game.answer_duel(ctx.uid, int(duel_id), accept)
    if result is None:
        return Out(ctx.t("دوئل رد شد.", "Duel declined."), [])
    names = {u: esc(ctx.game.player(u)["name"]) for u in (result["winner"], result["loser"])}
    lines = [f"• {names[u]}{' ✨ ' + ctx.n(TECHNIQUES[tech]) if tech else ''}: {dmg}" for u, tech, dmg in result["log"]]
    lines.append(f"\n🏆 {names[result['winner']]}" + (f" +{result['stake']} 💴" if result["stake"] else ""))
    return Out("\n".join(lines), [])


def drop_card(ctx, item):
    return Out(f"📦 {ctx.t('یک غنیمت افتاد!', 'A treasure dropped!')}\n<b>{iname(ctx, item)}</b>\n"
               + ctx.t("اولین نفری که «بردار» بزند صاحبش می‌شود.", "First to say «take» gets it."),
               [[btn(ctx.t("✋ بردار", "✋ Take"), "grab", "", True)]], new=True)


@action("grab")
def grab(ctx, arg):
    item = ctx.game.grab(ctx.chat_id, ctx.uid)
    return Out(f"✅ {esc(ctx.p['name'])}: {iname(ctx, item)}", [])


# ---- codex, settings, help ----------------------------------------------------------------
CODEX = {"curse": ("👹 نفرین‌ها", "👹 Curses"), "sorcerer": ("🧙 جادوگرها", "🧙 Sorcerers"),
         "technique": ("✨ جادوها", "✨ Techniques"), "item": ("🎒 آیتم‌ها", "🎒 Items")}


@action("cdx")
def codex(ctx, arg):
    s = catalog.summary()
    counts = {"curse": s["curses"], "sorcerer": s["sorcerers"], "technique": s["techniques"], "item": s["items"]}
    rows = chunk([btn(f"{ctx.t(*v)} ({counts[k]})", "cx", f"{k}.0") for k, v in CODEX.items()])
    return Out(head(ctx, "دانشنامه", "Codex") + f"🏯 {s['dungeons']} | 🎪 {s['events']}", rows + [nav(ctx)])


@action("cx")
def codex_list(ctx, arg):
    kind, page = arg.split(".")
    if kind == "curse":
        names = [f"{RARITY[g][2]} {ctx.n(ENEMIES[k])}" for k, g in CURSE_KEYS]
    elif kind == "sorcerer":
        names = [f"{RARITY[v[2]][2]} {ctx.n(v)}" for v in SORCERER_KEYS.values()]
    elif kind == "technique":
        names = [f"{RARITY[g][2]} {ctx.n(TECHNIQUES[k])}" for k, g in catalog.TECH_KEYS]
    else:
        names = [f"{iname(ctx, k)} — {bonus_text(ctx, k)}" for k in ITEMS]
    size, pages = 15, (len(names) + 14) // 15
    page = int(page) % pages
    text = head(ctx, *CODEX[kind]) + "\n".join(names[page * size:(page + 1) * size])
    rows = [[btn("⏪", "cx", f"{kind}.{(page - 10) % pages}"), btn("◀️", "cx", f"{kind}.{(page - 1) % pages}"),
             btn(f"{page + 1}/{pages}", "noop"), btn("▶️", "cx", f"{kind}.{(page + 1) % pages}"),
             btn("⏩", "cx", f"{kind}.{(page + 10) % pages}")], nav(ctx, ("cdx",))]
    return Out(text, rows)


@action("set")
def settings(ctx, arg):
    text = head(ctx, "تنظیمات", "Settings") + ctx.t("برای تغییر نام بنویس: «اسم نام‌جدید»", "To rename, send: name NewName")
    rows = [[btn("🌐 فارسی / English", "lang")]]
    left, used = ctx.game.tokens(ctx.uid)
    if left > 0:
        rows.append([btn(ctx.t(f"🎲 ریرول جایزه ({left}) — تکنیک عوض می‌شود", f"🎲 Earned reroll ({left})"), "er", used)])
    return Out(text, rows + [nav(ctx, ("mg", "info"))])


@action("er")
def earned_reroll(ctx, used):
    ctx.game.earned_reroll(ctx.uid, int(used))
    return awakening(ctx)


@action("hlp")
def help_screen(ctx, arg):
    text = head(ctx, "راهنما", "Help") + ctx.t(
        "همه‌چیز با دکمه یا کلمه کار می‌کند (در گروه و خصوصی):\n"
        "پنل • پروفایل • گشت • نبرد • دانجن • کوله • بازار • فروشگاه • حراج • احضار • مأموریت • روزانه • رتبه بندی • باس • رویداد • دانشنامه\n\n"
        "در گروه:\n• ریپلای + «دوئل» یا «دوئل 200»\n• ریپلای + «انتقال 100» (کوگان)\n• «بردار» برای غنیمت\n• «کد XXXX» برای کد هدیه\n\n"
        "هر پنل فقط برای کسی است که بازش کرده.",
        "Words: panel, profile, explore, battle, dungeon, bag, market, shop, auction, summon, quests, daily, ranking, boss, event, codex.\n"
        "Groups: reply «duel» / «transfer 100», «take» for drops, «code XXXX» for gift codes.")
    return Out(text, [nav(ctx, ("mg", "info"))])


@action("noop")
def noop(ctx, arg):
    return Out()
