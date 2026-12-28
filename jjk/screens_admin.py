"""Admin panel, laid out like SENKA's: hub -> category -> action.
Every action checks the level again when pressed and when the typed answer arrives."""
import time

from . import notify, panel
from .core import GameError
from .rpg import SETTINGS
from .stage2 import DUNGEONS, ITEMS
from .ui import INPUTS, Out, action, btn, chunk, esc, head, input_handler, nav, paged

LEVELS = {"support": 20, "moderator": 40, "admin": 60, "super": 80, "owner": 100}
ROLE_FA = {20: "پشتیبان", 40: "ناظر", 60: "ادمین", 80: "مدیر ارشد", 100: "مالک"}
OWNERS = set()  # filled from ADMIN_IDS / OWNER_ID at start
BOOT = time.time()


def level(game, uid):
    if uid in OWNERS:
        return 100
    row = game.db.execute("SELECT level FROM admins WHERE user_id=?", (uid,)).fetchone()
    return row["level"] if row else 0


def admin(code, need):
    """An action that only admins of at least this level can run."""
    def deco(fn):
        def guarded(ctx, arg):
            if level(ctx.game, ctx.uid) < need:
                return Out(alert="⛔ دسترسی نداری")
            return fn(ctx, arg)
        action(code)(guarded)
        return guarded
    return deco


def alog(ctx, text):
    ctx.game.db.execute("INSERT INTO audit(admin,action) VALUES(?,?)", (ctx.uid, text))


def back(ctx, code="adm"):
    return nav(ctx, (code,))


def ask(ctx, kind, prompt, data=None, to="adm"):
    ctx.game.set_pending(ctx.uid, kind, data)
    return Out(prompt + "\n(۳ دقیقه فرصت داری؛ «لغو» برای انصراف)", [back(ctx, to)])


@admin("adm", 20)
def hub(ctx, arg):
    g, lvl = ctx.game, level(ctx.game, ctx.uid)
    total, confirmed, active = panel.stats(g)
    cats = [("👤 کاربران", "adu", 20), ("🛡 مدیریت", "admo", 40), ("🎁 اقتصاد", "ade", 60), ("🌍 دنیا و باس", "adw", 20),
            ("📣 همگانی", "adc", 60), ("🔗 گروه‌ها", "adgl", 60), ("⚙️ تنظیمات زنده", "ads", 80), ("📜 لاگ مدیریت", "adl", 20),
            ("👑 ادمین‌ها", "ada", 100), ("🩺 سلامت سیستم", "adh", 20)]
    rows = chunk([btn(label, code) for label, code, need in cats if lvl >= need])
    if lvl >= 60:
        rows.append([btn("🔧 تعمیرات: روشن ✅" if g.cfg("maintenance") else "🔧 تعمیرات: خاموش", "adt")])
        rows.append([btn("🎁 هدیه و کدها", "adg")])
    rows.append(nav(ctx))
    text = (head(ctx, "پنل ادمین", "Admin") + f"<i>{ROLE_FA.get(lvl, lvl)} ({lvl})</i>\n\n"
            f"👥 بازیکنان: {total} | تأییدشده: {confirmed}\n📈 فعال ۲۴ ساعت: {active}")
    return Out(text, rows)


# ---- users ---------------------------------------------------------------------------
def find_user(game, text):
    text = (text or "").strip()
    if text.lstrip("-").isdigit():
        return int(text)
    name = text.lstrip("@")
    row = game.db.execute("SELECT user_id FROM rpg WHERE username=? COLLATE NOCASE", (name,)).fetchone() or \
        game.db.execute("SELECT p.user_id FROM players p LEFT JOIN extras x USING(user_id) WHERE p.name=? OR x.nick=?",
                        (name, name)).fetchone()
    return row["user_id"] if row else None


def user_card(ctx, uid):
    g = ctx.game
    p = g.player(uid)
    if not p:
        return Out("کاربر پیدا نشد.", [back(ctx, "adu")])
    r = g.row(uid)
    text = (f"<code>{uid}</code> @{esc(r['username'] or '-')}\n<b>{esc(p['name'])}</b> | سطح {p['level']} | 💴 {p['coins']}\n"
            f"برد {p['wins']} | ⚠️ {r['warns']}" + (" | 🚫 مسدود" if g.is_banned(uid) else ""))
    lvl = level(g, ctx.uid)
    rows = []
    if lvl >= 40:
        rows.append([btn("✅ رفع مسدودی" if g.is_banned(uid) else "⛔️ مسدود", "adban", uid), btn("⚠️ اخطار", "adwarn", uid)])
    if lvl >= 60:
        rows.append([btn("💴 +کوگان", "adin", f"coins.{uid}"), btn("💴 −کوگان", "adin", f"take.{uid}")])
        rows.append([btn("⭐ +تجربه", "adin", f"xp.{uid}"), btn("📦 +آیتم", "adin", f"item.{uid}")])
    if lvl >= 80:
        rows.append([btn("⚠️ ریست شخصیت", "adr", uid)])
    return Out(text, rows + [back(ctx, "adu")])


@admin("adu", 20)
def users(ctx, page):
    rows = [[btn(f"{name} ({uid})", "adv", uid)] for uid, name in panel.recent(ctx.game)]
    rows.append([btn("🔎 جستجو", "adin", "find.0")])
    return Out(head(ctx, "کاربران", "Users") + "آخرین بازیکنان فعال. در گروه می‌توانی روی پیام بازیکن ریپلای کنی و بنویسی «کاربر».",
               rows + [back(ctx)])


@admin("adv", 20)
def view_user(ctx, uid):
    return user_card(ctx, int(uid))


@admin("adban", 40)
def ban(ctx, uid):
    uid = int(uid)
    if level(ctx.game, uid) >= level(ctx.game, ctx.uid):
        return Out(alert="این کاربر هم‌سطح یا بالاتر از توست")
    ctx.game.set_ban(ctx.uid, uid, not ctx.game.is_banned(uid))
    return user_card(ctx, uid)


@admin("adwarn", 40)
def warn(ctx, uid):
    uid = int(uid)
    ctx.game.row(uid)
    ctx.game.db.execute("UPDATE rpg SET warns=warns+1 WHERE user_id=?", (uid,))
    alog(ctx, f"warn {uid}")
    out = user_card(ctx, uid)
    out.send = [(uid, "⚠️ از طرف مدیریت یک اخطار گرفتی.")]
    return out


@admin("adr", 80)
def reset_ask(ctx, uid):
    return Out(f"شخصیت {uid} برای همیشه پاک شود؟", [[btn("⚠️ بله، پاک کن", "adrr", uid), btn("خیر", "adv", uid)]])


@admin("adrr", 80)
def reset(ctx, uid):
    panel.reset(ctx.game, ctx.uid, int(uid))
    for table in ("rpg", "companions", "learned", "quests"):
        ctx.game.db.execute(f"DELETE FROM {table} WHERE user_id=?", (int(uid),))
    return Out("✅ پاک شد", [back(ctx, "adu")])


PROMPTS = {"find": (20, "نام، @یوزرنیم یا آیدی عددی را بفرست:"), "coins": (60, "چند کوگان اضافه شود؟"),
           "take": (60, "چند کوگان کم شود؟"), "xp": (60, "چقدر تجربه؟"), "item": (60, "کلید یا نام آیتم (و اختیاری تعداد):"),
           "bcast": (60, "متن پیام همگانی را بفرست:"), "set": (80, "مقدار جدید (عدد) را بفرست:"),
           "code": (60, "بفرست: کوگان تعداد_استفاده [کلید_آیتم]\nمثلاً: 1000 50"), "addadmin": (100, "بفرست: آیدی نقش (support/moderator/admin/super)"),
           "rmadmin": (100, "آیدی ادمین را بفرست:")}


@admin("adin", 20)
def prompt(ctx, arg):
    kind, data = arg.split(".", 1)
    need, text = PROMPTS[kind]
    if level(ctx.game, ctx.uid) < need:
        return Out(alert="⛔ دسترسی نداری")
    return ask(ctx, kind, text, data)


def find_item(text):
    if text in ITEMS:
        return text
    return next((k for k, v in ITEMS.items() if text in (v[0], v[1])), None)


def answer(ctx, kind, data, text):
    """Handle the admin's typed reply."""
    g, lvl = ctx.game, level(ctx.game, ctx.uid)
    if lvl < PROMPTS[kind][0]:
        return Out("⛔ دسترسی نداری")
    words = text.split()
    try:
        if kind == "find":
            uid = find_user(g, text)
            return user_card(ctx, uid) if uid else Out("پیدا نشد.", [back(ctx, "adu")])
        if kind in ("coins", "take", "xp", "item"):
            uid = int(data)
            if not g.player(uid):
                raise ValueError
            if kind == "item":
                count = int(words.pop()) if len(words) > 1 and words[-1].isdigit() else 1
                key = find_item(" ".join(words))
                if not key or not 0 < count <= 100:
                    raise ValueError
                g.give(uid, key, count)
            else:
                amount = int(text)
                if not 0 < amount <= 10_000_000:
                    raise ValueError
                if kind == "coins":
                    g._coins(uid, amount)
                elif kind == "take":
                    g._coins(uid, -min(amount, g.player(uid)["coins"]))
                else:
                    g.db.execute("UPDATE players SET xp=xp+? WHERE user_id=?", (amount, uid))
            alog(ctx, f"{kind} {uid} {text}")
            return user_card(ctx, uid)
        if kind == "set":
            value = int(text)
            if data not in SETTINGS or value < 0:
                raise ValueError
            g.db.execute("INSERT OR REPLACE INTO live VALUES(?,?)", (data, value))
            alog(ctx, f"set {data}={value}")
            return settings(ctx, "0")
        if kind == "bcast":
            g.set_pending(ctx.uid, "bcast_ready", text)
            return Out(f"پیش‌نمایش:\n\n{esc(text)}", [[btn("✅ ارسال به همه", "adcs", "players"), btn("👥 فقط گروه‌ها", "adcs", "groups")],
                                                      back(ctx, "adc")])
        if kind == "code":
            coins, uses = int(words[0]), int(words[1])
            item = find_item(" ".join(words[2:])) if words[2:] else None
            if coins < 0 or uses < 1 or (words[2:] and not item):
                raise ValueError
            code = g.new_code(coins, item, uses)
            alog(ctx, f"code {code} {coins} {uses} {item}")
            return Out(f"✅ کد ساخته شد:\n<code>{code}</code>\nبازیکن بنویسد: کد {code}", [back(ctx, "adg")])
        if kind == "addadmin":
            uid, role = int(words[0]), words[1] if len(words) > 1 else "admin"
            if role not in LEVELS or role == "owner":
                raise ValueError
            g.db.execute("INSERT OR REPLACE INTO admins VALUES(?,?)", (uid, LEVELS[role]))
            alog(ctx, f"addadmin {uid} {role}")
            return admins(ctx, "")
        if kind == "rmadmin":
            g.db.execute("DELETE FROM admins WHERE user_id=?", (int(text),))
            alog(ctx, f"rmadmin {text}")
            return admins(ctx, "")
    except (ValueError, IndexError, GameError):
        return Out("❌ ورودی درست نیست.", [back(ctx)])
    return Out("❌", [back(ctx)])


# ---- categories ------------------------------------------------------------------------
@admin("admo", 40)
def moderation(ctx, arg):
    rows = [[btn(f"🚫 {r['user_id']}", "adv", r["user_id"])] for r in ctx.game.db.execute("SELECT * FROM banned LIMIT 50")]
    rows.append([btn("🔎 پیدا کردن بازیکن", "adin", "find.0")])
    return Out(head(ctx, "مدیریت", "Moderation") + "لیست مسدودها:", paged(rows, 0, "admo") + [back(ctx)])


@admin("ade", 60)
def economy(ctx, arg):
    g = ctx.game
    coins = g.db.execute("SELECT COALESCE(SUM(coins),0) FROM extras").fetchone()[0]
    listed = g.db.execute("SELECT COUNT(*) FROM market WHERE status='open'").fetchone()[0]
    rows = [[btn("👤 دادن/گرفتن از بازیکن", "adu")], [btn("📦 روشن/خاموش آیتم‌ها", "adi", "0")]]
    return Out(head(ctx, "اقتصاد", "Economy") + f"💴 کل کوگان‌ها: {coins}\n🛒 آگهی باز: {listed}\n📦 آیتم‌ها: {len(ITEMS)}", rows + [back(ctx)])


@admin("adi", 60)
def items(ctx, page):
    off = ctx.game.disabled()
    rows = [[btn(f"{'⛔️' if k in off else '✅'} {v[1]}", "adit", f"{k}.{page or 0}")] for k, v in ITEMS.items()]
    return Out(head(ctx, "آیتم‌ها", "Items") + "برای خاموش/روشن کردن بزن:", paged(rows, page, "adi") + [back(ctx, "ade")])


@admin("adit", 60)
def toggle(ctx, arg):
    key, page = arg.split(".")
    ctx.game.toggle_item(ctx.uid, key)
    return items(ctx, page)


@admin("adw", 20)
def world(ctx, arg):
    g = ctx.game
    b = g.boss()
    text = head(ctx, "دنیا و باس", "World") + f"👹 باس #{b['id']}: {b['hp']} HP\n🏯 دانجن: {len(DUNGEONS)}"
    rows = [[btn("♻️ باس جدید", "adwb")]] if level(g, ctx.uid) >= 60 else []
    return Out(text, rows + [back(ctx)])


@admin("adwb", 60)
def new_boss(ctx, arg):
    ctx.game.db.execute("UPDATE boss SET hp=0 WHERE hp>0")
    alog(ctx, "new boss")
    return world(ctx, "")


@admin("adc", 60)
def broadcast(ctx, arg):
    return Out(head(ctx, "همگانی", "Broadcast") + "پیام به همه بازیکنان یا همه گروه‌ها.",
               [[btn("✍️ نوشتن پیام", "adin", "bcast.0")], [btn("🔄 ارسال دوباره پیام آپدیت", "adun")], back(ctx)])


@admin("adun", 60)
def resend_notice(ctx, arg):
    notify.setup(ctx.game)
    notify.forget(ctx.game)
    alog(ctx, "resend update notice")
    out = Out("📣 پیام آپدیت دوباره برای همه فرستاده می‌شود.", [back(ctx, "adc")])
    out.notify = True
    return out


@admin("adcs", 60)
def broadcast_send(ctx, audience):
    pending = ctx.game.pop_pending(ctx.uid)
    if not pending or pending[0] != "bcast_ready":
        return Out(alert="منقضی شده")
    table = "groups" if audience == "groups" else "players"
    column = "chat_id" if audience == "groups" else "user_id"
    targets = [r[0] for r in ctx.game.db.execute(f"SELECT {column} FROM {table}")]
    alog(ctx, f"broadcast {audience} {len(targets)}")
    return Out(f"📣 در حال ارسال به {len(targets)} مقصد…", [back(ctx)], send=[(t, esc(pending[1])) for t in targets])


@admin("adgl", 60)
def groups(ctx, page):
    rows = [[btn(f"{'📦' if r['drops'] else '🔕'} {r['title'] or r['chat_id']}", "adgd", r["chat_id"])]
            for r in ctx.game.db.execute("SELECT * FROM groups ORDER BY title")]
    text = head(ctx, "گروه‌ها", "Groups") + f"{len(rows)} گروه. بزن تا غنیمت خودکار روشن/خاموش شود."
    return Out(text, paged(rows, page, "adgl") + [back(ctx)])


@admin("adgd", 60)
def group_drops(ctx, chat_id):
    ctx.game.db.execute("UPDATE groups SET drops=1-drops WHERE chat_id=?", (int(chat_id),))
    return groups(ctx, 0)


@admin("ads", 80)
def settings(ctx, page):
    rows = [[btn(f"{fa}: {ctx.game.cfg(k)}", "adin", f"set.{k}")] for k, (_, fa) in SETTINGS.items()]
    return Out(head(ctx, "تنظیمات زنده", "Live settings") + "بدون ری‌استارت اعمال می‌شود.", paged(rows, page, "ads") + [back(ctx)])


@admin("adl", 20)
def log(ctx, page):
    rows = ctx.game.db.execute("SELECT * FROM audit ORDER BY id DESC LIMIT 20").fetchall()
    lines = [f"• {r['at'][5:16]} <code>{r['admin']}</code> {esc(r['action'])[:80]}" for r in rows] or ["—"]
    chat = panel.log_channel(ctx.game)
    lines.append(f"\nکانال لاگ: {chat or 'تنظیم نشده (در خصوصی یک پیام از کانال فوروارد کن)'}")
    return Out(head(ctx, "لاگ مدیریت", "Admin log") + "\n".join(lines), [back(ctx)])


@admin("ada", 100)
def admins(ctx, arg):
    rows = ctx.game.db.execute("SELECT * FROM admins").fetchall()
    lines = [f"<code>{r['user_id']}</code> — {ROLE_FA.get(r['level'], r['level'])}" for r in rows]
    lines += [f"<code>{u}</code> — مالک" for u in OWNERS]
    return Out(head(ctx, "ادمین‌ها", "Admins") + "\n".join(lines),
               [[btn("➕ افزودن", "adin", "addadmin.0"), btn("➖ حذف", "adin", "rmadmin.0")], back(ctx)])


@admin("adh", 20)
def health(ctx, arg):
    up = int(time.time() - BOOT)
    size = ctx.game.db.execute("PRAGMA page_count").fetchone()[0] * ctx.game.db.execute("PRAGMA page_size").fetchone()[0]
    ok = ctx.game.db.execute("PRAGMA quick_check").fetchone()[0]
    return Out(head(ctx, "سلامت سیستم", "Health") + f"⏱ {up // 3600}h {up % 3600 // 60}m\n💾 {size // 1024} KB\nدیتابیس: {ok}", [back(ctx)])


@admin("adt", 60)
def maintenance(ctx, arg):
    value = 0 if ctx.game.cfg("maintenance") else 1
    ctx.game.db.execute("INSERT OR REPLACE INTO live VALUES('maintenance',?)", (value,))
    alog(ctx, f"maintenance {value}")
    return hub(ctx, "")


@admin("adg", 60)
def gifts(ctx, arg):
    rows = ctx.game.db.execute("SELECT * FROM codes WHERE uses>0 LIMIT 20").fetchall()
    lines = [f"<code>{r['code']}</code> 💴{r['coins']} ×{r['uses']}" for r in rows] or ["—"]
    return Out(head(ctx, "هدیه و کدها", "Gifts") + "\n".join(lines), [[btn("➕ ساخت کد", "adin", "code.0")], back(ctx)])
