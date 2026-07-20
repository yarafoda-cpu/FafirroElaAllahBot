# -*- coding: utf-8 -*-
"""
بوت تنظيم الأدوار - أكاديمية ففروا إلى الله

/start_session (من غير أي كتابة زيادة)
البوت يسأل: اسم الحلقة، ثم الميعاد.
لو اسم الحلقة "ختمة"، يسأل كمان عن المستوى (أعلى / متوسط)
قبل ما يسأل عن الميعاد، وتطلع رسالة بأزرار حضور/اعتذار
بدل أزرار القراءة العادية.

بعد مرور SESSION_HOURS ساعة، الأزرار بتتقفل تلقائيًا لوحدها.
"""

import os
import threading
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, ContextTypes, CallbackQueryHandler,
    MessageHandler, filters
)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "حطي_التوكن_بتاعك_هنا")

# ============ سيرفر صغير عشان UptimeRobot يفضل يبعتله "نبضة" ============
# ده بيخلي Render فاكر إن الخدمة شغالة ومحتاجش تنام

keepalive_app = Flask(__name__)


@keepalive_app.route("/")
def home():
    return "البوت شغال"


def run_keepalive():
    port = int(os.environ.get("PORT", 10000))
    keepalive_app.run(host="0.0.0.0", port=port)

# عدد الساعات قبل ما الأزرار تتقفل لوحدها تلقائيًا بعد بدء الحلقة
SESSION_HOURS = 0.5

KAFFARA = "سُبْحَانَكَ اللَّهُمَّ وَبِحَمْدِكَ، أَشْهَدُ أَنْ لَا إِلَٰهَ إِلَّا أَنْتَ، أَسْتَغْفِرُكَ وَأَتُوبُ إِلَيْكَ."

ALLOWED_LEVELS = ("أعلى", "متوسط")


# ============ حلقة القراءة العادية ============

def build_reading_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("احذف اسمي ❌", callback_data="reg_del"),
            InlineKeyboardButton("سجل اسمي ✍️", callback_data="reg_read"),
        ],
        [
            InlineKeyboardButton("قرأت ✅", callback_data="reg_done"),
            InlineKeyboardButton("مستمعة 🎧", callback_data="reg_listen"),
        ],
        [
            InlineKeyboardButton("معتذرة", callback_data="reg_excuse"),
        ],
    ])


def build_reading_message(session, closed=False):
    episode = session.get("episode", "")
    time = session.get("time", "")
    readers = session.get("readers", {})
    done_ids = session.get("done_ids", set())
    listeners = session.get("listeners", {})
    excused = session.get("excused", {})

    def fmt_readers():
        if not readers:
            return "لا توجد مسجلات للقراءة"
        lines = []
        for uid, name in readers.items():
            mark = " ✅" if uid in done_ids else ""
            lines.append(f"- {name}{mark}")
        return "\n".join(lines)

    def fmt(names_dict, empty_text):
        if not names_dict:
            return empty_text
        return "\n".join(f"- {name}" for name in names_dict.values())

    text = f"""°° مُنظّم الأدوار °°
🎙 الحلقة: {episode}
🕐 الميعاد: {time}

┈┈┈┈┈┈┈┈┈┈
📌 المسجلات للقراءة:
{fmt_readers()}

🎧 المستمعات:
{fmt(listeners, 'لا توجد مستمعات')}

❌ المعتذرات:
{fmt(excused, 'لا توجد معتذرات')}
┈┈┈┈┈┈┈┈┈┈

{KAFFARA}"""

    if closed:
        text += "\n\n🔒 انتهى وقت التسجيل لهذه الحلقة."

    return text


# ============ حلقة الختمة ============

def build_correction_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("أحضر إن شاء الله", callback_data="corr_attend"),
        ],
        [
            InlineKeyboardButton("اعتذر لظروف طارئة", callback_data="corr_excuse"),
        ],
        [
            InlineKeyboardButton("أتعهد بالقراءة", callback_data="corr_pledge"),
        ],
    ])


def build_correction_message(session, closed=False):
    level = session.get("level", "")
    time = session.get("time", "")
    attendees = session.get("attendees", {})
    excused = session.get("excused", {})
    pledged = session.get("pledged", {})

    def fmt(names_dict, empty_text):
        if not names_dict:
            return empty_text
        return "\n".join(f"- {name}" for name in names_dict.values())

    text = f"""°° ختمة °°
📖 المستوى: {level}
🕐 الميعاد: {time}

┈┈┈┈┈┈┈┈┈┈
✅ الحاضرون إن شاء الله:
{fmt(attendees, 'لا يوجد')}

🌸 المعتذرون:
{fmt(excused, 'لا يوجد')}

🖋 المتعهدون بالقراءة:
{fmt(pledged, 'لا يوجد')}
┈┈┈┈┈┈┈┈┈┈

{KAFFARA}"""

    if closed:
        text += "\n\n🔒 انتهى وقت التسجيل لهذه الحلقة."

    return text


def build_message(session, closed=False):
    if session.get("mode") == "correction":
        return build_correction_message(session, closed=closed)
    return build_reading_message(session, closed=closed)


def build_keyboard(session):
    if session.get("mode") == "correction":
        return build_correction_keyboard()
    return build_reading_keyboard()


# ============ منطق مشترك: الإغلاق التلقائي ============

async def close_session_job(context: ContextTypes.DEFAULT_TYPE):
    job_data = context.job.data
    chat_id = job_data["chat_id"]
    message_id = job_data["message_id"]

    session = context.application.chat_data.setdefault(chat_id, {})

    if session.get("closed") or not session.get("active"):
        return

    session["closed"] = True

    text = build_message(session, closed=True)
    try:
        await context.bot.edit_message_text(
            chat_id=chat_id, message_id=message_id, text=text
        )
    except Exception:
        pass


def schedule_close(context, chat_id, message_id):
    job_name = f"close_session_{chat_id}"
    for old_job in context.job_queue.get_jobs_by_name(job_name):
        old_job.schedule_removal()

    context.job_queue.run_once(
        close_session_job,
        when=SESSION_HOURS * 3600,
        data={"chat_id": chat_id, "message_id": message_id},
        name=job_name,
    )


# ============ إرسال الرسالة النهائية بعد اكتمال الأسئلة ============

async def send_reading_session(update: Update, context: ContextTypes.DEFAULT_TYPE, episode, time):
    context.chat_data.clear()
    context.chat_data["mode"] = "reading"
    context.chat_data["episode"] = episode or "بدون اسم"
    context.chat_data["time"] = time
    context.chat_data["readers"] = {}
    context.chat_data["done_ids"] = set()
    context.chat_data["listeners"] = {}
    context.chat_data["excused"] = {}
    context.chat_data["closed"] = False
    context.chat_data["active"] = True

    chat_id = update.effective_chat.id
    text = build_message(context.chat_data)
    sent = await update.message.reply_text(text, reply_markup=build_keyboard(context.chat_data))
    schedule_close(context, chat_id, sent.message_id)


async def send_correction_session(update: Update, context: ContextTypes.DEFAULT_TYPE, level, time):
    context.chat_data.clear()
    context.chat_data["mode"] = "correction"
    context.chat_data["level"] = level
    context.chat_data["time"] = time
    context.chat_data["attendees"] = {}
    context.chat_data["excused"] = {}
    context.chat_data["pledged"] = {}
    context.chat_data["closed"] = False
    context.chat_data["active"] = True

    chat_id = update.effective_chat.id
    text = build_message(context.chat_data)
    sent = await update.message.reply_text(text, reply_markup=build_keyboard(context.chat_data))
    schedule_close(context, chat_id, sent.message_id)


# ============ أمر البدء - بيسأل خطوة خطوة ============

async def start_session(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.chat_data.clear()
    context.chat_data["awaiting"] = "episode_name"
    await update.message.reply_text("اكتبي اسم الحلقة:")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    awaiting = context.chat_data.get("awaiting")
    if not awaiting:
        return

    text_in = update.message.text.strip()

    if awaiting == "episode_name":
        if text_in == "ختمة":
            context.chat_data["awaiting"] = "level"
            await update.message.reply_text("انهي مستوى؟ (أعلى / متوسط)")
        else:
            context.chat_data["pending_episode"] = text_in
            context.chat_data["awaiting"] = "time"
            await update.message.reply_text("اكتبي الميعاد:")
        return

    if awaiting == "level":
        if text_in not in ALLOWED_LEVELS:
            await update.message.reply_text(
                "المستوى لازم يكون بالظبط: أعلى أو متوسط\nاكتبي واحدة منهم:"
            )
            return
        context.chat_data["pending_level"] = text_in
        context.chat_data["awaiting"] = "time"
        await update.message.reply_text("اكتبي الميعاد:")
        return

    if awaiting == "time":
        if "pending_level" in context.chat_data:
            level = context.chat_data["pending_level"]
            await send_correction_session(update, context, level, text_in)
        else:
            episode = context.chat_data.get("pending_episode", "")
            await send_reading_session(update, context, episode, text_in)
        return


async def stop_session(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    job_name = f"close_session_{chat_id}"

    for old_job in context.job_queue.get_jobs_by_name(job_name):
        old_job.schedule_removal()

    context.chat_data.clear()
    await update.message.reply_text("تم إنهاء الجلسة.")


# ============ الضغط على الأزرار ============

async def button_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query

    chat_data = context.chat_data
    if chat_data.get("closed"):
        await query.answer("انتهى وقت التسجيل لهذه الحلقة 🔒", show_alert=True)
        return

    user = query.from_user
    user_id = user.id
    name = user.full_name
    action = query.data

    if chat_data.get("mode") == "correction":
        chat_data.setdefault("attendees", {})
        chat_data.setdefault("excused", {})
        chat_data.setdefault("pledged", {})

        target = {
            "corr_attend": "attendees",
            "corr_excuse": "excused",
            "corr_pledge": "pledged",
        }.get(action)

        if target:
            already_there = user_id in chat_data[target]
            chat_data["attendees"].pop(user_id, None)
            chat_data["excused"].pop(user_id, None)
            chat_data["pledged"].pop(user_id, None)
            if not already_there:
                chat_data[target][user_id] = name

        await query.answer()

    else:
        chat_data.setdefault("readers", {})
        chat_data.setdefault("done_ids", set())
        chat_data.setdefault("listeners", {})
        chat_data.setdefault("excused", {})

        if action == "reg_del":
            chat_data["readers"].pop(user_id, None)
            chat_data["done_ids"].discard(user_id)
            chat_data["listeners"].pop(user_id, None)
            chat_data["excused"].pop(user_id, None)
            await query.answer()

        elif action == "reg_done":
            if user_id not in chat_data["readers"]:
                await query.answer("لازم تسجلي اسمك في القراءة الأول ✍️", show_alert=True)
                return
            if user_id in chat_data["done_ids"]:
                chat_data["done_ids"].discard(user_id)
            else:
                chat_data["done_ids"].add(user_id)
            await query.answer()

        else:
            target = {
                "reg_read": "readers",
                "reg_listen": "listeners",
                "reg_excuse": "excused",
            }.get(action)

            if target:
                already_there = user_id in chat_data[target]
                chat_data["readers"].pop(user_id, None)
                chat_data["done_ids"].discard(user_id)
                chat_data["listeners"].pop(user_id, None)
                chat_data["excused"].pop(user_id, None)
                if not already_there:
                    chat_data[target][user_id] = name
            await query.answer()

    new_text = build_message(chat_data)
    try:
        await query.edit_message_text(new_text, reply_markup=build_keyboard(chat_data))
    except Exception:
        pass


async def post_init(application):
    await application.bot.set_my_commands([
        ("start_session", "بدء حلقة (قراءة أو ختمة)"),
        ("stop_session", "إيقاف الحلقة الحالية"),
    ])


def main():
    # نشغل السيرفر الصغير في الخلفية عشان UptimeRobot يقدر يوصله
    threading.Thread(target=run_keepalive, daemon=True).start()

    app = ApplicationBuilder().token(BOT_TOKEN).post_init(post_init).build()

    app.add_handler(CommandHandler("start_session", start_session))
    app.add_handler(CommandHandler("stop_session", stop_session))
    app.add_handler(CallbackQueryHandler(button_click))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    print("البوت شغال... اضغطي Ctrl+C للإيقاف")
    app.run_polling()


if __name__ == "__main__":
    main()
