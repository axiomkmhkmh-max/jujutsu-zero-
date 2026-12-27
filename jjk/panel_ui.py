"""Admin panel buttons and the player activity log channel."""
import asyncio, html, logging
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from . import app, panel, bot as base

router = Router()
queue = []
sender = None
ready_for = None  # the game object whose tables exist

def game():
    global ready_for
    if ready_for is not base.game:
        panel.setup(base.game)
        ready_for = base.game
    return base.game

async def flush(bot, delay=4):
    """Send queued lines in batches, so Telegram's channel rate limit is not hit."""
    while queue:
        await asyncio.sleep(delay)
        batch = []
        while queue and sum(map(len, batch)) + len(queue[0]) < 3500:
            batch.append(queue.pop(0))
        chat = panel.log_channel(game())
        if chat and batch:
            try:
                await bot.send_message(chat, "\n".join(batch))
            except Exception:
                logging.exception("could not write to the log channel")

def describe(event):
    """Readable text for a button press or a message."""
    data = getattr(event, "data", None)
    if data:
        markup = getattr(event.message, "reply_markup", None)
        for row in markup.inline_keyboard if markup else []:
            for button in row:
                if button.callback_data == data:
                    return f"🔘 {button.text}  [{data}]"
        return f"🔘 [{data}]"
    return f"💬 {(getattr(event, 'text', None) or '(media)')[:200]}"

async def log_actions(handler, event, data):
    global sender
    user, chat = event.from_user, getattr(event, "chat", None) or event.message.chat
    if chat.type != "private":
        return await handler(event, data)
    panel.touch(game(), user.id)
    if panel.log_channel(game()) and len(queue) < 2000:
        queue.append(f"👤 {user.first_name[:32]} ({user.id}) {describe(event)}")
        if sender is None or sender.done():
            sender = asyncio.create_task(flush(data["bot"]))
    return await handler(event, data)

def home():
    total, confirmed, active = panel.stats(game())
    chat = panel.log_channel(game())
    text = (f"🛠 پنل ادمین\nبازیکنان: {total} | تأییدشده: {confirmed}\nفعال در ۲۴ ساعت: {active}\n"
            f"کانال لاگ: {chat or 'تنظیم نشده (یک پیام از کانال را برایم فوروارد کنید)'}")
    return text, base.kb([("👥 بازیکنان", "pa:players"), ("📦 آیتم‌ها", "pa:items")],
                         [("📨 تست لاگ", "pa:test"), ("🔄 تازه‌سازی", "pa:home")])

def player_view(uid):
    g = game()
    p = g.player(uid)
    if not p:
        return "بازیکن پیدا نشد", base.kb([("👥 بازیکنان", "pa:players")])
    banned = g.is_banned(uid)
    text = f"{html.escape(p['name'])} ({uid})\nسکه: {p['coins']} | برد: {p['wins']}\n{'⛔ مسدود' if banned else 'آزاد'}"
    ban = ("🟢 رفع مسدودی", f"pa:unban:{uid}") if banned else ("🔴 مسدود کردن", f"pa:ban:{uid}")
    return text, base.kb([("🟢 سکه +100", f"pa:give:{uid}:100"), ("🟢 سکه +1000", f"pa:give:{uid}:1000")],
                         [ban, ("🔴 ریست شخصیت", f"pa:reset:{uid}")], [("👥 بازیکنان", "pa:players")])

@router.message(Command("id"), F.chat.type == "private")
async def my_id(m: Message):
    await m.answer(f"آیدی شما: {m.from_user.id}")

@router.message(Command("panel"), F.chat.type == "private")
async def open_panel(m: Message):
    if m.from_user.id in app.ADMINS:
        text, markup = home()
        await m.answer(text, reply_markup=markup)

@router.message(F.forward_origin, F.chat.type == "private")
async def forwarded(m: Message):
    origin = m.forward_origin
    if m.from_user.id not in app.ADMINS or origin.type != "channel":
        return
    try:
        await m.bot.send_message(origin.chat.id, "✅ این کانال برای لاگ تنظیم شد")
    except Exception:
        return await m.answer("اول ربات را در کانال ادمین کنید (با اجازه ارسال پیام)")
    panel.set_log_channel(game(), m.from_user.id, origin.chat.id)
    await m.answer("✅ کانال لاگ تنظیم شد")

@router.callback_query(F.data.startswith("pa:"))
async def buttons(c: CallbackQuery):
    admin = c.from_user.id
    if admin not in app.ADMINS:
        return await c.answer("⛔")
    _, action, *args = c.data.split(":")
    g = game()
    if action == "home":
        content = home()
    elif action == "players":
        rows = [[(f"{name} ({uid})", f"pa:u:{uid}")] for uid, name in panel.recent(g)]
        content = "آخرین بازیکنان فعال:", base.kb(*rows, [("🔙", "pa:home")])
    elif action == "items":
        content = app.admin_view()
    elif action == "test":
        chat = panel.log_channel(g)
        if not chat:
            return await c.answer("کانال لاگ تنظیم نشده", show_alert=True)
        try:
            await c.bot.send_message(chat, "📨 تست لاگ")
        except Exception:
            return await c.answer("❌ ارسال نشد؛ دسترسی ربات در کانال را بررسی کنید", show_alert=True)
        return await c.answer("✅")
    else:
        uid = int(args[0])
        if action == "give" and g.player(uid):
            g.grant(admin, uid, int(args[1]))
        elif action in ("ban", "unban"):
            g.set_ban(admin, uid, action == "ban")
        elif action == "reset":
            return await app.edit(c, (f"شخصیت {uid} برای همیشه پاک شود؟",
                                      base.kb([("🔴 بله، پاک کن", f"pa:wipe:{uid}"), ("خیر", f"pa:u:{uid}")])))
        elif action == "wipe":
            panel.reset(g, admin, uid)
        content = player_view(uid)
    await app.edit(c, content)

def install():
    app.router.message.outer_middleware(log_actions)
    app.router.callback_query.outer_middleware(log_actions)
    app.router.include_router(router)
