"""The only file that talks to Telegram."""
import asyncio
import html
import logging
import os
import time

from aiogram import Bot, Dispatcher, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter
from aiogram.types import BotCommand, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from . import catalog, notify, panel, router as logic, screens_admin
from .rpg import Game9
from .ui import Ctx, make_cb, style

log = logging.getLogger("jjk")
router = Router()
game: Game9 = None
_log_queue, _log_task, _last = [], None, {}
_notify_task = None


def ids(*names):
    return {int(x) for n in names for x in os.getenv(n, "").split(",") if x.strip().isdigit()}


def markup(out, owner):
    rows = []
    for row in out.rows or []:
        line = []
        for label, code, arg, public in row:
            kw = {"style": style(code)} if style(code) else {}
            line.append(InlineKeyboardButton(text=label, callback_data=make_cb(code, arg, 0 if public else owner), **kw))
        if line:
            rows.append(line)
    return InlineKeyboardMarkup(inline_keyboard=rows) if rows else None


async def deliver(bot, chat_id, text):
    try:
        await bot.send_message(chat_id, text, parse_mode="HTML")
    except TelegramRetryAfter as e:
        await asyncio.sleep(e.retry_after)
        await deliver(bot, chat_id, text)
    except Exception as e:  # blocked bot, left group, ...
        log.info("could not send to %s: %s", chat_id, e)


async def send_all(bot, messages):
    for chat_id, text in messages:
        await deliver(bot, chat_id, text)
        await asyncio.sleep(0.06)


async def send_update_notice(bot):
    ver, sent = notify.code_version(), 0
    while batch := notify.pending(game, ver):
        for uid, lang in batch:
            button = InlineKeyboardButton(text=notify.BUTTON[lang], callback_data=make_cb("home", "", uid), style="success")
            keyboard = InlineKeyboardMarkup(inline_keyboard=[[button]])
            for _ in range(3):
                try:
                    await bot.send_message(uid, notify.TEXT[lang], reply_markup=keyboard, parse_mode="HTML")
                    sent += 1
                    break
                except TelegramRetryAfter as e:
                    await asyncio.sleep(e.retry_after + 1)
                except Exception as e:  # blocked the bot, deleted account, ...
                    log.info("update notice to %s failed: %s", uid, e)
                    break
            notify.mark(game, uid, ver)
            await asyncio.sleep(0.07)  # about 14 messages a second, under Telegram's limit
    log.info("update notice %s: %s sent", ver, sent)


def start_update_notice(bot):
    """One sender at a time; the reference keeps the task alive."""
    global _notify_task
    if _notify_task is None or _notify_task.done():
        _notify_task = asyncio.create_task(send_update_notice(bot))


async def flush_log(bot):
    while _log_queue:
        await asyncio.sleep(4)
        batch = []
        while _log_queue and sum(map(len, batch)) + len(_log_queue[0]) < 3500:
            batch.append(_log_queue.pop(0))
        chat = panel.log_channel(game)
        if chat and batch:
            await deliver(bot, chat, "\n".join(batch))


def activity(bot, user, what):
    global _log_task
    panel.touch(game, user.id)
    game.touch(user.id, user.username)
    if panel.log_channel(game) and len(_log_queue) < 2000:
        _log_queue.append(html.escape(f"👤 {user.first_name[:32]} ({user.id}) {what[:120]}"))
        if _log_task is None or _log_task.done():
            _log_task = asyncio.create_task(flush_log(bot))


def context(user, chat, message=None):
    reply = None
    other = getattr(getattr(message, "reply_to_message", None), "from_user", None)
    if other and not other.is_bot:
        reply = (other.id, other.first_name)
    return Ctx(game, user.id, user.first_name, chat.id, chat.type == "private", reply, chat.title or "", user.username)


@router.message(F.forward_origin, F.chat.type == "private")
async def set_log_channel(m: Message):
    origin = m.forward_origin
    if screens_admin.level(game, m.from_user.id) < 80 or origin.type != "channel":
        return
    try:
        await m.bot.send_message(origin.chat.id, "✅ این کانال برای لاگ تنظیم شد")
    except Exception:
        return await m.answer("اول ربات را در کانال ادمین کن")
    panel.set_log_channel(game, m.from_user.id, origin.chat.id)
    await m.answer("✅ کانال لاگ تنظیم شد")


@router.message(F.text)
async def on_message(m: Message):
    if not m.from_user or m.from_user.is_bot:
        return
    ctx = context(m.from_user, m.chat, m)
    if m.text.startswith("/") and "@" in m.text.split()[0]:  # /x@other_bot is not ours
        if m.text.split()[0].split("@")[1].lower() != (await m.bot.me()).username.lower():
            return
    if m.text.strip().lower() in ("/id", "آیدی"):
        return await m.reply(f"<code>{m.from_user.id}</code>", parse_mode="HTML")
    out = logic.on_text(ctx, m.text)
    if out is None:
        return
    activity(m.bot, m.from_user, m.text)
    if out.dice:
        try:
            wheel = await m.answer_dice(emoji="🎰")
            await asyncio.sleep(2.5)
            await wheel.delete()
        except TelegramBadRequest:
            pass
    if out.text:
        await m.reply(out.text, reply_markup=markup(out, m.from_user.id), parse_mode="HTML")
    if getattr(out, "notify", False):
        start_update_notice(m.bot)
    if out.send:
        asyncio.create_task(send_all(m.bot, out.send))


@router.callback_query()
async def on_callback(c: CallbackQuery):
    if not c.message:
        return await c.answer()
    now = time.monotonic()
    if now - _last.get(c.from_user.id, 0) < 0.3:
        return await c.answer("⏳")
    _last[c.from_user.id] = now
    ctx = context(c.from_user, c.message.chat)
    out = logic.on_button(ctx, c.data)
    activity(c.bot, c.from_user, f"🔘 {(c.data or '').rsplit(':', 2)[0]}")
    if out.text:
        keyboard = markup(out, c.from_user.id)
        try:
            if out.new:
                await c.message.answer(out.text, reply_markup=keyboard, parse_mode="HTML")
            else:
                await c.message.edit_text(out.text, reply_markup=keyboard, parse_mode="HTML")
        except TelegramBadRequest:
            pass  # unchanged or too old to edit
    await c.answer(out.alert, show_alert=bool(out.alert))
    if getattr(out, "notify", False):
        start_update_notice(c.bot)
    if out.send:
        asyncio.create_task(send_all(c.bot, out.send))


async def main():
    global game
    logging.basicConfig(level=logging.INFO)
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise SystemExit("BOT_TOKEN is not set")
    data_dir = os.getenv("RAILWAY_VOLUME_MOUNT_PATH", ".")
    game = Game9(os.getenv("DB_PATH") or os.path.join(data_dir, "jjk.db"))
    panel.setup(game)
    notify.setup(game)
    screens_admin.OWNERS.update(ids("OWNER_ID", "ADMIN_IDS"))
    log.info("content: %s", catalog.summary())
    bot = Bot(token)
    await bot.set_my_commands([BotCommand(command=c, description=d) for c, d in (
        ("panel", "پنل اصلی"), ("explore", "گشت"), ("battle", "نبرد"), ("profile", "پروفایل"), ("bag", "کوله"),
        ("market", "بازار"), ("dungeon", "دانجن"), ("daily", "جایزه روزانه"), ("help", "راهنما"))])
    dp = Dispatcher()
    dp.include_router(router)
    if os.getenv("NOTIFY_UPDATES", "1") != "0":
        start_update_notice(bot)
    await dp.start_polling(bot)
