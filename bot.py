import logging
import os
from datetime import datetime
import google.genai
import requests 
from groq import Groq 
import openai 
from telegram import (
    InlineKeyboardButton, InlineKeyboardMarkup, Update, 
    ReplyKeyboardMarkup, KeyboardButton, 
    ReplyKeyboardRemove
)
from telegram.ext import (
    ApplicationBuilder, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes
)

# ⭐️ .ENV FAYLINI YUKLASH UCHUN QO'SHILDI
from dotenv import load_dotenv
load_dotenv() 

# Kiritilgan API kalitlarini xavfsizlik maqsadida Environment Variables dan olishga o'tkazildi
# ⚠️ Eslatma: Ushbu kalitlarni ishga tushirishdan oldin Environment Variables sifatida o'rnating!

# ---------------- API KALITLARI (XAVFSIZLIK UCHUN YASHIRILGAN) ----------------
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY") 
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN") 
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY")

# 🔐 ADMIN sozlamalari
ADMIN_ID = 858726164
ADMIN_CODE = "1234509876"

# Log faylga yozishni o'chirishni ta'minlaydi
os.environ["GOOGLE_GENAI_SILENCE_LOGS"] = "1"
logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[
        logging.FileHandler("bot_log.txt", encoding="utf-8"),
        logging.StreamHandler()
    ]
)

user_data = {}
BOT_START_TIME = datetime.now()
admin_waiting_code = set() 

# ---------------- AI Funksiyalari ----------------

# 🔹 1. OpenAI (GPT) funksiyasi - Asinxron mijoz ishlatilmoqda (OK)
async def handle_text_openai(update, context: ContextTypes.DEFAULT_TYPE, user_text: str):
    try:
        # Asinxron mijozni ishga tushirish
        client = openai.AsyncOpenAI(api_key=OPENAI_API_KEY)
        
        # Asinxron chaqiruv
        response = await client.chat.completions.create( 
            model="gpt-4o-mini", 
            messages=[
                {"role": "system", "content": "Siz foydalanuvchiga yordam beradigan do‘stona AI botsiz."},
                {"role": "user", "content": user_text}
            ],
            temperature=0.7,
            max_tokens=512
        )
        return response.choices[0].message.content
    except Exception as e:
        # 401 xatosi API kalitining xato ekanligini anglatadi.
        logging.error(f"OpenAI xatosi: {e}")
        return f"❌ OpenAI bilan xatolik yuz berdi: {e}"

# 🔹 2. Groq (Llama) funksiyasi
groq_client = Groq(api_key=GROQ_API_KEY)
async def handle_text_groq(update, context, user_text: str):
    try:
        chat_completion = groq_client.chat.completions.create(
            messages=[
                {"role": "system", "content": "Siz foydalanuvchiga foydali, aniq va qisqa javob beradigan AI yordamchisiz."},
                {"role": "user", "content": user_text}
            ],
            model="llama-3.1-8b-instant",
            temperature=0.7,
            max_tokens=512,
        )
        return chat_completion.choices[0].message.content
    except Exception as e:
        return f"❌ Groq bilan xatolik yuz berdi: {e}"


# ---------------- /start (YAKUNIY TALAB BO'YICHA YANGILANDI) ----------------
async def start_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    if user_id not in user_data:
        user_data[user_id] = {"active_ai": None, "last_text": "", "lang": "uz", "history": [], "stat": 0}

    context.bot_data[user_id] = {"name": update.message.from_user.full_name}

    # 1. REPLY KEYBOARD
    reply_keyboard_buttons = [
        [KeyboardButton("OpenAI"), KeyboardButton("Gemini AI"), KeyboardButton("Groq AI")],
    ]
    
    reply_markup = ReplyKeyboardMarkup(
        reply_keyboard_buttons, 
        resize_keyboard=True, 
        one_time_keyboard=False
    )
    
    # 2. INLINE KEYBOARD
    inline_keyboard_buttons = [
        [InlineKeyboardButton("Yangi Suhbat 🔄", callback_data="clear_data_chat"),
         InlineKeyboardButton("Til O'zgartirish 🌍", callback_data="change_lang_info"),
         InlineKeyboardButton("Yordam ❓", callback_data="help_menu")],
        [InlineKeyboardButton("Info 💡", callback_data="info"),
         InlineKeyboardButton("Stat 📊", callback_data="stat"),
         InlineKeyboardButton("History 📜", callback_data="history")],
        [InlineKeyboardButton("Last Reply 📌", callback_data="last"),
         InlineKeyboardButton("Uptime ⏱", callback_data="uptime"),
         InlineKeyboardButton("🧑‍💻 Admin panel", callback_data="admin_panel")]
    ]
    inline_markup = InlineKeyboardMarkup(inline_keyboard_buttons)

    # 3. Xabar yuborish
    await update.message.reply_text(
        "🤖 Iltimos, suhbatni boshlash uchun AI tanlang:",
        reply_markup=reply_markup
    )
    
    await update.message.reply_text(
        "🛠 **Qo'shimcha Boshqaruv va Ma'lumotlar Menyusi**\nKerakli tugmani tanlang:",
        reply_markup=inline_markup,
        parse_mode="Markdown"
    )
    
    logging.info(f"{user_id} -> /start bosildi")


# ---------------- Callback tugmalar (Inline menyu) ----------------
async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    if user_id not in user_data:
        user_data[user_id] = {"active_ai": None, "last_text": "", "lang": "uz", "history": [], "stat": 0}

    data = query.data

    if data == "clear_data_chat":
        if "gemini_chat" in user_data.get(user_id, {}):
            del user_data[user_id]["gemini_chat"]
            
        user_data[user_id] = {"active_ai": None, "last_text": "", "lang": user_data.get(user_id, {}).get("lang", "uz"), "history": [], "stat": 0}
        await query.edit_message_text(
            "✅ Yangi suhbat boshlandi! Avvalgi suhbat xotirasi tozalandi. Iltimos, AI tanlang."
        )
        logging.info(f"{user_id} -> Yangi Suhbat (Inline) orqali tozaladi")
        return
        
    elif data == "change_lang_info":
        await query.edit_message_text("Tilni o'zgartirish uchun `/lang en` kabi formatda til kodini yuboring.")
        return
        
    elif data == "help_menu":
        help_text = "🤖 Bot yordam:\n- AI tanlash: Yozish maydoni ustidagi tugmalar bilan.\n- /lang <til_kodi> — Tilni o‘rnatish.\n- /admin — Admin paneliga kirish (adminlar uchun).\n- Matn yuborish — Tanlangan AI bilan suhbat."
        await query.edit_message_text(help_text)
        return

    elif data == "info":
        info = user_data.get(user_id, {})
        last_text = info.get("last_text", "Hech narsa yuborilmadi")
        active_ai = info.get("active_ai", "AI tanlanmagan")
        lang = info.get("lang", "uz")
        stat = info.get("stat", 0)
        
        await query.edit_message_text(
            f"💡 Sizning ma'lumotlaringiz:\n"
            f"AI: {active_ai.upper() if active_ai else 'Tanlanmagan'}\n"
            f"Til: {lang}\n"
            f"Yuborilgan so'rovlar soni: {stat}\n"
            f"Oxirgi matn: {last_text}"
        )

    elif data == "history":
        history = user_data[user_id].get("history", [])
        if not history:
            await query.edit_message_text("📜 Tarix mavjud emas.")
        else:
            hist_text = "📜 Oxirgi suhbatlar:\n"
            for i, item in enumerate(history[-10:], 1):
                user_msg = item.get("text", "Noma'lum matn")[:20] + "..." if len(item.get("text", "")) > 20 else item.get("text", "Noma'lum matn")
                ai_reply = item.get("reply", "Noma'lum javob")[:20] + "..." if len(item.get("reply", "")) > 20 else item.get("reply", "Noma'lum javob")
                timestamp = item.get("timestamp")
                time_str = timestamp.strftime("%H:%M") if timestamp else "N/A"
                hist_text += f"{i}. [{time_str}] Siz: {user_msg}\n   AI: {ai_reply}\n\n"
            
            await query.edit_message_text(hist_text)

    elif data == "stat":
        stat_data = user_data.get(user_id, {})
        stat = stat_data.get("stat", 0)
        total_users = len(user_data)
        name = context.bot_data.get(user_id, {}).get("name", "Noma'lum")
        await query.edit_message_text(
            f"📊 **Statistika**\n\n"
            f"👤 Ism: {name}\n"
            f"🆔 ID: `{user_id}`\n"
            f"💬 Yuborgan matnlar soni: {stat}\n"
            f"🌍 Umumiy foydalanuvchilar: {total_users}",
            parse_mode="Markdown"
        )

    elif data == "last":
        history = user_data[user_id].get("history", [])
        if not history:
            await query.edit_message_text("📭 Siz hali hech narsa yubormadingiz.")
        else:
            last_item = history[-1]
            user_msg = last_item.get("text", "Noma'lum matn")
            ai_reply = last_item.get("reply", "Noma'lum javob")
            timestamp = last_item.get("timestamp")
            time_str = timestamp.strftime("%Y-%m-%d %H:%M:%S") if timestamp else "Noma'lum vaqt"
            await query.edit_message_text(
                f"📌 Oxirgi suhbat ({time_str}):\nSiz: {user_msg}\nAI: {ai_reply}"
            )

    elif data == "uptime":
        now = datetime.now()
        delta = now - BOT_START_TIME
        days = delta.days
        hours, remainder = divmod(delta.seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        await query.edit_message_text(
            f"⏱ Bot ishga tushganiga:\n{days} kun, {hours} soat, {minutes} daqiqa, {seconds} soniya bo‘ldi."
        )

    elif data == "admin_panel":
        admin_waiting_code.add(user_id)
        await query.edit_message_text("🔐 Admin kodini yozishingiz kutilmoqda...")
        await context.bot.send_message(
            chat_id=user_id, 
            text="🔐 Iltimos, admin kodini kiriting:"
        )


# ---------------- /lang va /help va /stat ----------------
async def set_lang(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    args = context.args
    if not args:
        await update.message.reply_text("❌ Format: /lang <til_kodi> (masalan: /lang en)")
        return
    lang_code = args[0]
    if user_id not in user_data:
        user_data[user_id] = {"active_ai": None, "last_text": "", "lang": lang_code, "history": [], "stat": 0}
    else:
        user_data[user_id]["lang"] = lang_code
    await update.message.reply_text(f"✅ Sizning tilingiz {lang_code} ga o'rnatildi.")

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = """
🤖 Bot yordam:
- AI tanlash: Yozish maydoni ustidagi **katta tugmalar** bilan amalga oshiriladi.
- Qo'shimcha buyruqlar: /start ni bosgandan so'ng chiqqan **kichik tugmalar** (Inline) orqali kirish mumkin.
- /lang <til_kodi> — Tilni o‘rnatish (masalan: /lang en)
- /admin — Admin paneliga kirish (adminlar uchun)
- Matn yuborish — Tanlangan AI bilan suhbat
"""
    await update.message.reply_text(help_text)

async def stat_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id

    if user_id not in user_data:
        await update.message.reply_text("❌ Siz hali hech narsa yubormadingiz.")
        return

    stat = user_data[user_id].get("stat", 0)
    total_users = len(user_data)
    name = context.bot_data.get(user_id, {}).get("name", "Noma'lum")

    await update.message.reply_text(
        f"📊 <b>Statistika</b>\n\n"
        f"👤 Ism: {name}\n"
        f"🆔 ID: <code>{user_id}</code>\n"
        f"💬 Yuborgan matnlar soni: {stat}\n"
        f"🌍 Umumiy foydalanuvchilar: {total_users}",
        parse_mode="HTML"
    )
    
# ---------------- /admin ----------------
async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    
    # Faqat admin kodini kutish holatiga qo'shish
    admin_waiting_code.add(user_id) 
    
    # Foydalanuvchiga xabar yuborish
    await update.message.reply_text("🔐 Admin kodini yozishingiz kutilmoqda...")
    await context.bot.send_message(
        chat_id=user_id, 
        text="🔐 Iltimos, admin kodini kiriting:"
    )
    logging.info(f"{user_id} -> /admin buyrug'ini ishga tushirdi. Kod kutilmoqda.")


# ---------------- Matn qabul qilish ----------------
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    text = update.message.text.strip()

    context.bot_data[user_id] = {"name": update.message.from_user.full_name}

    # 💡 1. AI TANLASHNI TEKSHIRISH
    ai_choice_map = {"OpenAI": "openai", "Gemini AI": "gemini", "Groq AI": "groq"}
    
    if text in ai_choice_map:
        ai_key = ai_choice_map[text]
        
        if "gemini_chat" in user_data.get(user_id, {}):
            del user_data[user_id]["gemini_chat"]
            
        # Til sozlamasini saqlab qolish
        current_lang = user_data.get(user_id, {}).get("lang", "uz")
        user_data[user_id] = {"active_ai": ai_key, "last_text": "", "lang": current_lang, "history": [], "stat": 0}
        
        await update.message.reply_text(f"✅ Siz **{text}** bilan suhbat boshladingiz. Endi matn yuboring.", parse_mode="Markdown")
        logging.info(f"{user_id} -> {text} tanladi")
        return 

    # 🔐 2. Admin kodi kiritilyaptimi?
    if user_id in admin_waiting_code:
        if text == ADMIN_CODE and user_id == ADMIN_ID:
            admin_waiting_code.remove(user_id)
            total_users = len(user_data)
            uptime = datetime.now() - BOT_START_TIME
            hours, remainder = divmod(uptime.seconds, 3600)
            minutes, seconds = divmod(remainder, 60)
            ranking = sorted(user_data.items(), key=lambda x: x[1].get("stat", 0), reverse=True)
            details = "🏆 *Foydalanuvchilar reytingi*\n\n"
            
            for idx, (uid, info) in enumerate(ranking[:5], 1):
                name = context.bot_data.get(uid, {}).get("name", "Noma'lum")
                matn_soni = info.get("stat", 0)
                details += f"{idx}. 👤 {name} (ID: `{uid}`) | Matnlar: {matn_soni}\n"

            await update.message.reply_text(
                f"✅ Xush kelibsiz, admin!\n\n"
                f"👥 Umumiy foydalanuvchilar: {total_users}\n"
                f"🕒 Ish vaqti: {uptime.days} k, {hours} s, {minutes} m.\n\n"
                f"{details}",
                parse_mode="Markdown"
            )
        else:
            admin_waiting_code.remove(user_id)
            await update.message.reply_text("🚫 Sizda bu bo‘limga kirish huquqi yo‘q.")
        return

    # 3. Oddiy matn
    if user_id not in user_data or user_data[user_id]["active_ai"] is None:
        await update.message.reply_text("❌ Iltimos, avval /start dan AI tanlang!")
        return

    ai_choice = user_data[user_id]["active_ai"]
    user_lang = user_data[user_id].get("lang", "uz")
    reply_text = "Xatolik yuz berdi."
    
    await update.message.chat.send_action(action="typing")

    logging.info(f"{user_id} -> '{text}' [{ai_choice}]")

    if ai_choice == "openai":
        reply_text = await handle_text_openai(update, context, text) 

    elif ai_choice == "gemini":
        try:
            client = google.genai.Client(api_key=GEMINI_API_KEY)
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[text],
                config={"temperature": 0.7, "max_output_tokens": 512}
            )
            
            # Javobning barcha qismlari mavjudligini tekshirish
            if (response.candidates and 
                response.candidates[0].content and
                response.candidates[0].content.parts and 
                response.candidates[0].content.parts[0].text):
                
                reply_text = response.candidates[0].content.parts[0].text
            else:
                reply_text = "🤖 Gemini AI javob bera olmadi yoki xavfsizlik filtriga tushdi."
                
        except Exception as e:
            reply_text = f"❌ Gemini AI bilan xatolik yuz berdi: {e}"

    elif ai_choice == "groq":
        reply_text = await handle_text_groq(update, context, text)

    # Natijani foydalanuvchiga yuborish
    await update.message.reply_text(f"({user_lang.upper()}) {reply_text}")

    # Tarixni saqlash
    user_data[user_id]["last_text"] = text
    user_data[user_id]["history"].append({
        "text": text,
        "reply": reply_text,
        "timestamp": datetime.now()
    })
    user_data[user_id]["stat"] = user_data[user_id].get("stat", 0) + 1
    if len(user_data[user_id]["history"]) > 10:
        user_data[user_id]["history"].pop(0)

# ---------------- Main Funksiyasi ----------------
def main():
    print("🟢 Bot ishga tushmoqda...")
    
    if not TELEGRAM_TOKEN:
        print("❌ TELEGRAM_TOKEN o'rnatilmagan! Iltimos, kalitni Environment Variables yoki kodda o'rnating.")
        return

    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    
    # Command Handlerlar
    app.add_handler(CommandHandler("start", start_menu))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("lang", set_lang))
    app.add_handler(CommandHandler("stat", stat_command))
    # Yangi /admin buyrug'i qo'shildi
    app.add_handler(CommandHandler("admin", admin_command)) 
    
    # Callback Query Handler (Inline tugmalar)
    app.add_handler(CallbackQueryHandler(button_callback))
    
    # Asosiy matn handler
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    
    print("🤖 OpenAI + Gemini + Groq + Admin Panel Bot ishga tushdi...")
    app.run_polling()


if __name__ == "__main__":
    main()