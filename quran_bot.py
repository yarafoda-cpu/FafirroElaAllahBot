# -*- coding: utf-8 -*-
"""
بوت تنظيم الأدوار - أكاديمية ففروا إلى الله
عند إرسال /start يسأل البوت عن اسم الحلقة ثم التاريخ، ويطلع الفورمات جاهز.
"""

import os
from telegram import Update
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    ContextTypes, ConversationHandler, filters
)

# التوكن بيتقرأ من إعدادات Render (Environment Variable) باسم BOT_TOKEN
# لو بتشغلي الكود على جهازك بس، تقدري تحطي التوكن مباشرة بدل السطر ده:
# BOT_TOKEN = "التوكن بتاعك هنا"
BOT_TOKEN = os.environ.get("BOT_TOKEN", "ضعي_التوكن_هنا")

EPISODE, DATE = range(2)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("اكتبي اسم الحلقة:")
    return EPISODE


async def get_episode(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["episode"] = update.message.text
    await update.message.reply_text(
        "اكتبي اليوم والتاريخ (مثال: الأحد، 19 يوليو 2026):"
    )
    return DATE


async def get_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["date"] = update.message.text
    episode = context.user_data["episode"]
    date = context.user_data["date"]

    message = f"""°° مُنظّم الأدوار °°
📅 {date}
🎙 الحلقة: {episode}

┈┈┈┈┈┈┈┈┈┈
📌 المسجلات للقراءة:
لا توجد مسجلات للقراءة

🎧 المستمعات:
لا توجد مستمعات

❌ المعتذرات:
لا توجد معتذرات
┈┈┈┈┈┈┈┈┈┈

اللَّهم اجبر خواطرنا جبرا يليق بعظمتك، واكتب لنا الخير حيث كان، وحقق لنا ما نتمنى، وبلغنا فرحة لا تسعها الدنيا."""

    await update.message.reply_text(message)
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("تم الإلغاء.")
    return ConversationHandler.END


def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            EPISODE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_episode)],
            DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_date)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    app.add_handler(conv_handler)
    print("البوت شغال... اضغطي Ctrl+C للإيقاف")
    app.run_polling()


if __name__ == "__main__":
    main()
