import asyncio
import base64
import datetime as dt
import json
import logging
import os
import re
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

import aiohttp
from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    WebAppInfo,
)
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("7star-bot")


def clean_url(raw: str, fallback: str = "") -> str:
    """Extract a clean https:// URL even if pasted as a Markdown link [url](url)."""
    s = str(raw or "").strip().strip('"').strip("'")
    m = re.search(r"(https?://[^\s\)\]\>\"']+)", s)
    return (m.group(1) if m else fallback).rstrip("/")


BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip().strip('"').strip("'").replace("\n", "").replace("\r", "")
SUPABASE_URL = clean_url(os.getenv("SUPABASE_URL", ""))
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "").strip().strip('"').strip("'").replace("\n", "").replace("\r", "")
WEBAPP_URL = clean_url(os.getenv("WEBAPP_URL", "https://7staratelierr.uz"), "https://7staratelierr.uz")
CARD_NUMBER = os.getenv("CARD_NUMBER", "5614 6821 2355 0933").strip()
CARD_HOLDER = os.getenv("CARD_HOLDER", "Muhammadaziz Abdullayev").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip().strip('"').strip("'").replace("\n", "").replace("\r", "")
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "Abdullayevv29").strip().lstrip("@")
REMINDER_HOURS = float(os.getenv("REMINDER_HOURS", "3"))

ADMIN_IDS: List[int] = []
for raw_id in os.getenv("ADMIN_IDS", "1184007742,7428475274").replace(";", ",").split(","):
    raw_id = raw_id.strip()
    if raw_id.isdigit():
        ADMIN_IDS.append(int(raw_id))

DB_PATH = os.getenv("DB_PATH", "7star_bot.db")

GEMINI_MODELS = (
    "gemini-3.5-flash-lite",
    "gemini-3.7-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.0-flash",
)

STAGES = {
    1: {
        "emoji": "📦",
        "uz": ("Qabul qilindi", "Buyurtmangiz qabul qilindi va saralash markaziga uzatildi.", "1-kun"),
        "ru": ("Принят", "Ваш заказ принят и передан в сортировочный центр.", "1-й день"),
        "en": ("Received", "Your order has been received and sent to sorting.", "Day 1"),
    },
    2: {
        "emoji": "📸",
        "uz": ("Xalqaro ombor (QC)", "Kiyimingiz sifat va o‘lcham nazoratidan o‘tdi.", "2–3-kun"),
        "ru": ("Международный склад (QC)", "Ваш товар прошёл проверку качества и размера.", "2–3 день"),
        "en": ("International Hub (QC)", "Quality and size inspection completed.", "Day 2–3"),
    },
    3: {
        "emoji": "✈️",
        "uz": ("Avia-Reysda", "Buyurtmangiz Guanchjou → Toshkent reysida yo‘lda!", "4–5-kun"),
        "ru": ("Авиарейс в пути", "Ваш заказ летит рейсом Гуанчжоу → Ташкент!", "4–5 день"),
        "en": ("In Flight", "Your order is on the flight (Guangzhou → Tashkent)!", "Day 4–5"),
    },
    4: {
        "emoji": "🏢",
        "uz": ("Toshkent omborida", "Yukingiz Toshkentdagi 7STAR markaziga yetib keldi.", "6–7-kun"),
        "ru": ("На складе в Ташкенте", "Ваш заказ прибыл в центр 7STAR в Ташкенте.", "6–7 день"),
        "en": ("In Tashkent Hub", "Your order has arrived at the 7STAR Tashkent hub.", "Day 6–7"),
    },
    5: {
        "emoji": "🎉",
        "uz": ("Yetkazib berildi", "Xaridingiz uchun tashakkur! 7STAR Atelier bilan ekanligingizdan mamnunmiz.", "7–8-kun"),
        "ru": ("Доставлен", "Спасибо за покупку! Рады видеть вас в 7STAR Atelier.", "7–8 день"),
        "en": ("Delivered", "Thank you for shopping with 7STAR Atelier!", "Day 7–8"),
    },
}

TXT = {
    "uz": {
        "choose_lang": "🏛️ <b>7STAR ATELIER</b> botiga xush kelibsiz!\nTilni tanlang:",
        "menu_shop": "🛍 7STAR Do‘konni ochish",
        "menu_orders": "📦 Mening buyurtmalarim",
        "menu_pay": "💳 To‘lov va chek yuborish",
        "menu_ai": "🤖 AI Stilist & Yordamchi",
        "menu_phone": "📱 Raqamni ulash",
        "menu_lang": "🌐 Til",
        "menu_admin": "🛡 Admin Panel",
        "menu_ready": "Asosiy menyu tayyor. Kerakli bo‘limni tanlang:",
        "share_phone_prompt": (
            "📱 Buyurtmalaringizni topish uchun telefon raqamingizni ulang.\n\n"
            "• Agar saytda <b>shu Telegram raqamingiz</b> bilan zakaz bergan bo‘lsangiz — pastdagi tugmani bosing.\n"
            "• Agar saytda <b>boshqa raqam</b> kiritgan bo‘lsangiz — shunchaki shu chatga raqamingizni yozib yuboring (masalan: <code>+998901234567</code>)."
        ),
        "btn_send_contact": "📲 Telegram raqamimni yuborish",
        "btn_manual_phone": "✍️ Boshqa raqam kiritish",
        "btn_back": "⬅️ Menyu",
        "type_phone": "✍️ Saytda buyurtma bergan telefon raqamingizni yozing (masalan: <code>+998901234567</code>):",
        "phone_saved": "✅ Raqamingiz saqlandi: <b>{phone}</b>",
        "bad_phone": "⚠️ Iltimos, to‘g‘ri telefon raqam kiriting (kamida 9 ta raqam).",
        "no_orders": (
            "📦 <b>{phone}</b> raqami bo‘yicha hozircha buyurtma topilmadi.\n\n"
            "• Saytda boshqa raqam kiritgan bo‘lsangiz — o‘sha raqamni shu chatga yozing.\n"
            "• Yoki buyurtma kodingizni (masalan: <code>7S-1234</code>) yuboring."
        ),
        "pay_btn": "💳 To‘lov qilish ({amount} so‘m)",
        "pay_pick_order": "💳 Qaysi buyurtmangiz uchun to‘lov qilmoqchisiz? Tanlang:",
        "pay_plan_prompt": (
            "💳 <b>#{code}</b> buyurtma uchun to‘lov turini tanlang:\n\n"
            "• <b>100% To‘liq:</b> {full} so‘m\n"
            "• <b>50% Avans:</b> {half} so‘m (qolgan 50% yetib kelganda)"
        ),
        "plan_full_btn": "💯 100% To‘liq ({amount} so‘m)",
        "plan_half_btn": "🌓 50% Avans ({amount} so‘m)",
        "pay_instructions": (
            "💳 <b>TO‘LOV MA’LUMOTLARI — #{code}</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "Reja: <b>{plan}</b>\n"
            "To‘lov summasi: <b>{amount} so‘m</b>\n"
            "Karta: <code>{card}</code>\n"
            "Qabul qiluvchi: <b>{holder}</b>\n\n"
            "📸 To‘lov qilgach, <b>chek rasmini</b> hozir shu chatga yuboring — u avtomatik <b>#{code}</b> buyurtmangizga biriktiriladi!"
        ),
        "pay_info": (
            "💳 <b>7STAR ATELIER — TO‘LOV MA’LUMOTLARI</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "Karta: <code>{card}</code>\n"
            "Qabul qiluvchi: <b>{holder}</b>\n\n"
            "📸 Chek yuborishdan oldin «📦 Mening buyurtmalarim» dan tegishli buyurtmani tanlang yoki to‘g‘ridan-to‘g‘ri chek rasmini tashlang.\n"
            "💬 Savollar: @{admin}"
        ),
        "pick_order_for_receipt": "📸 Chek qabul qilindi! Bu chek <b>qaysi buyurtmangiz</b> uchun ekanligini tanlang:",
        "receipt_received": "✅ Chek qabul qilindi (<b>#{code}</b>)! Admin tekshirib tez orada tasdiqlaydi.",
        "ai_prompt": (
            "🤖 <b>7STAR AI Stilist & Yordamchi</b>\n"
            "Istalgan savolingizni yozing:\n"
            "• <i>«Yukim qayerda?»</i>\n"
            "• <i>«To‘yga qora Old Money obraz tanlab ber»</i>\n"
            "• <i>«180 sm, 78 kg — qaysi razmer mos keladi?»</i>"
        ),
        "ai_no_key": "⚠️ AI yordamchi hozircha sozlanmagan. Savollaringiz bo‘yicha @{admin} ga yozishingiz mumkin.",
        "order_linked": "✅ Buyurtma <b>#{code}</b> sizning Telegram profilingizga ulandi!",
        "new_order_customer": "🎉 <b>7STAR ATELIER — YANGI BUYURTMANGIZ QABUL QILINDI!</b>",
        "status_updated": "🏛️ <b>7STAR ATELIER — BUYURTMA HOLATI YANGILANDI</b>",
        "approved_msg": "✅ To‘lovingiz tasdiqlandi! Buyurtma <b>#{code}</b> qabul qilindi va Avia-Kargo jarayoniga qo‘shildi.",
        "rejected_msg": "❌ Buyurtma <b>#{code}</b> bo‘yicha to‘lov/buyurtma rad etildi. Tafsilotlar uchun @{admin} ga murojaat qiling.",
        "reminder_msg": "⏳ Hurmatli {name}, <b>#{code}</b> buyurtmangiz band qilingan. To‘lov chekini shu chatga yuborsangiz, buyurtmangizni darhol reysga qo‘shamiz!",
        "total_lbl": "Jami",
        "date_lbl": "Sana",
        "addr_lbl": "Manzil",
        "progress_lbl": "Yo‘l xaritasi",
        "stage_lbl": "Joriy bosqich",
        "questions_lbl": "Savollar",
    },
    "ru": {
        "choose_lang": "🏛️ Добро пожаловать в <b>7STAR ATELIER</b>!\nВыберите язык:",
        "menu_shop": "🛍 Открыть магазин 7STAR",
        "menu_orders": "📦 Мои заказы",
        "menu_pay": "💳 Оплата и отправка чека",
        "menu_ai": "🤖 AI Стилист и Помощник",
        "menu_phone": "📱 Привязать номер",
        "menu_lang": "🌐 Язык",
        "menu_admin": "🛡 Админ Панель",
        "menu_ready": "Главное меню готово. Выберите раздел:",
        "share_phone_prompt": (
            "📱 Привяжите номер телефона, чтобы видеть свои заказы.\n\n"
            "• Если заказывали с <b>номера Telegram</b> — нажмите кнопку ниже.\n"
            "• Если указывали <b>другой номер</b> — просто напишите его прямо в этот чат."
        ),
        "btn_send_contact": "📲 Отправить номер Telegram",
        "btn_manual_phone": "✍️ Ввести другой номер",
        "btn_back": "⬅️ Меню",
        "type_phone": "✍️ Введите номер, с которого оформляли заказ (например: <code>+998901234567</code>):",
        "phone_saved": "✅ Номер сохранён: <b>{phone}</b>",
        "bad_phone": "⚠️ Введите корректный номер телефона (минимум 9 цифр).",
        "no_orders": (
            "📦 По номеру <b>{phone}</b> пока заказов не найдено.\n\n"
            "• Если указывали другой номер на сайте — напишите его сюда.\n"
            "• Или отправьте код заказа (например: <code>7S-1234</code>)."
        ),
        "pay_btn": "💳 Оплатить ({amount} сум)",
        "pay_pick_order": "💳 За какой заказ вы хотите оплатить? Выберите:",
        "pay_plan_prompt": (
            "💳 Выберите вариант оплаты для заказа <b>#{code}</b>:\n\n"
            "• <b>100% Полностью:</b> {full} сум\n"
            "• <b>50% Аванс:</b> {half} сум (остаток при получении)"
        ),
        "plan_full_btn": "💯 100% Полностью ({amount} сум)",
        "plan_half_btn": "🌓 50% Аванс ({amount} сум)",
        "pay_instructions": (
            "💳 <b>РЕКВИЗИТЫ ОПЛАТЫ — #{code}</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "Вариант: <b>{plan}</b>\n"
            "Сумма к оплате: <b>{amount} сум</b>\n"
            "Карта: <code>{card}</code>\n"
            "Получатель: <b>{holder}</b>\n\n"
            "📸 После оплаты отправьте <b>фото чека</b> прямо в этот чат — оно автоматически прикрепится к <b>#{code}</b>!"
        ),
        "pay_info": (
            "💳 <b>7STAR ATELIER — РЕКВИЗИТЫ ОПЛАТЫ</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "Карта: <code>{card}</code>\n"
            "Получатель: <b>{holder}</b>\n\n"
            "📸 Выберите заказ в «📦 Мои заказы» или отправьте фото чека сюда.\n"
            "💬 Вопросы: @{admin}"
        ),
        "pick_order_for_receipt": "📸 Чек получен! Выберите, к <b>какому заказу</b> относится этот чек:",
        "receipt_received": "✅ Чек получен (<b>#{code}</b>)! Админ проверит и скоро подтвердит.",
        "ai_prompt": (
            "🤖 <b>7STAR AI Стилист и Помощник</b>\n"
            "Задайте любой вопрос:\n"
            "• <i>«Где мой заказ?»</i>\n"
            "• <i>«Подбери образ в стиле Old Money»</i>\n"
            "• <i>«Рост 180, вес 78 — какой размер взять?»</i>"
        ),
        "ai_no_key": "⚠️ AI-помощник пока не настроен. По вопросам пишите @{admin}.",
        "order_linked": "✅ Заказ <b>#{code}</b> привязан к вашему Telegram!",
        "new_order_customer": "🎉 <b>7STAR ATELIER — ВАШ НОВЫЙ ЗАКАЗ ПРИНЯТ!</b>",
        "status_updated": "🏛️ <b>7STAR ATELIER — СТАТУС ЗАКАЗА ОБНОВЛЁН</b>",
        "approved_msg": "✅ Оплата подтверждена! Заказ <b>#{code}</b> принят в работу.",
        "rejected_msg": "❌ Заказ/чек <b>#{code}</b> отклонён. Для уточнения напишите @{admin}.",
        "reminder_msg": "⏳ Уважаемый(ая) {name}, ваш заказ <b>#{code}</b> зарезервирован. Отправьте чек об оплате в этот чат!",
        "total_lbl": "Итого",
        "date_lbl": "Дата",
        "addr_lbl": "Адрес",
        "progress_lbl": "Прогресс",
        "stage_lbl": "Текущий этап",
        "questions_lbl": "Вопросы",
    },
    "en": {
        "choose_lang": "🏛️ Welcome to <b>7STAR ATELIER</b>!\nChoose your language:",
        "menu_shop": "🛍 Open 7STAR Store",
        "menu_orders": "📦 My Orders",
        "menu_pay": "💳 Payment & Send Receipt",
        "menu_ai": "🤖 AI Stylist & Assistant",
        "menu_phone": "📱 Link Phone",
        "menu_lang": "🌐 Language",
        "menu_admin": "🛡 Admin Panel",
        "menu_ready": "Main menu ready. Choose an option:",
        "share_phone_prompt": (
            "📱 Link your phone number to track your orders.\n\n"
            "• If you ordered with your <b>Telegram number</b> — tap the button below.\n"
            "• If you used a <b>different number</b> — simply type it into this chat."
        ),
        "btn_send_contact": "📲 Share Telegram number",
        "btn_manual_phone": "✍️ Enter another number",
        "btn_back": "⬅️ Menu",
        "type_phone": "✍️ Type the phone number you used on the website (e.g. <code>+998901234567</code>):",
        "phone_saved": "✅ Phone saved: <b>{phone}</b>",
        "bad_phone": "⚠️ Please enter a valid phone number (at least 9 digits).",
        "no_orders": (
            "📦 No orders found for <b>{phone}</b> yet.\n\n"
            "• If you used another phone on the website, type it here.\n"
            "• Or send your order code (e.g. <code>7S-1234</code>)."
        ),
        "pay_btn": "💳 Pay now ({amount} UZS)",
        "pay_pick_order": "💳 Which order would you like to pay for?",
        "pay_plan_prompt": (
            "💳 Choose payment option for order <b>#{code}</b>:\n\n"
            "• <b>100% Full:</b> {full} UZS\n"
            "• <b>50% Deposit:</b> {half} UZS (balance on delivery)"
        ),
        "plan_full_btn": "💯 100% Full ({amount} UZS)",
        "plan_half_btn": "🌓 50% Deposit ({amount} UZS)",
        "pay_instructions": (
            "💳 <b>PAYMENT DETAILS — #{code}</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "Plan: <b>{plan}</b>\n"
            "Amount due: <b>{amount} UZS</b>\n"
            "Card: <code>{card}</code>\n"
            "Holder: <b>{holder}</b>\n\n"
            "📸 Send your <b>receipt photo</b> right here — it will attach automatically to <b>#{code}</b>!"
        ),
        "pay_info": (
            "💳 <b>7STAR ATELIER — PAYMENT DETAILS</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "Card: <code>{card}</code>\n"
            "Holder: <b>{holder}</b>\n\n"
            "📸 Open «📦 My Orders» to pay for a specific order, or send your receipt photo here.\n"
            "💬 Support: @{admin}"
        ),
        "pick_order_for_receipt": "📸 Receipt received! Choose which <b>order</b> this receipt belongs to:",
        "receipt_received": "✅ Receipt received (<b>#{code}</b>)! Admin will verify it shortly.",
        "ai_prompt": (
            "🤖 <b>7STAR AI Stylist & Assistant</b>\n"
            "Ask anything:\n"
            "• <i>«Where is my order?»</i>\n"
            "• <i>«Build an Old Money outfit for a wedding»</i>\n"
            "• <i>«180 cm, 78 kg — which size fits me?»</i>"
        ),
        "ai_no_key": "⚠️ AI assistant is not configured yet. Please contact @{admin}.",
        "order_linked": "✅ Order <b>#{code}</b> is now linked to your Telegram!",
        "new_order_customer": "🎉 <b>7STAR ATELIER — YOUR NEW ORDER IS CONFIRMED!</b>",
        "status_updated": "🏛️ <b>7STAR ATELIER — ORDER STATUS UPDATED</b>",
        "approved_msg": "✅ Payment confirmed! Order <b>#{code}</b> is now approved and in processing.",
        "rejected_msg": "❌ Payment/order <b>#{code}</b> was rejected. Please contact @{admin} for details.",
        "reminder_msg": "⏳ Dear {name}, your order <b>#{code}</b> is reserved. Send your payment receipt photo here!",
        "total_lbl": "Total",
        "date_lbl": "Date",
        "addr_lbl": "Address",
        "progress_lbl": "Progress",
        "stage_lbl": "Current stage",
        "questions_lbl": "Questions",
    },
}


def fmt_money(val: Any) -> str:
    try:
        return f"{int(float(val or 0)):,}".replace(",", " ")
    except Exception:
        return "0"


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                chat_id INTEGER PRIMARY KEY,
                lang TEXT DEFAULT 'uz',
                phone TEXT DEFAULT '',
                username TEXT DEFAULT '',
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS order_links (
                chat_id INTEGER,
                order_code TEXT,
                PRIMARY KEY (chat_id, order_code)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notified_orders (
                order_id TEXT PRIMARY KEY,
                last_stage INTEGER DEFAULT 0,
                last_status TEXT DEFAULT '',
                reminder_sent INTEGER DEFAULT 0
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pending_receipts (
                chat_id INTEGER PRIMARY KEY,
                photo_file_id TEXT,
                order_id TEXT DEFAULT '',
                plan_label TEXT DEFAULT '',
                expected_amount INTEGER DEFAULT 0
            )
            """
        )
        conn.commit()


def digits_only(val: str) -> str:
    return re.sub(r"\D", "", str(val or ""))


def extract_phone_from_text(text: str) -> Optional[str]:
    """Detect standalone phone numbers even if user did not click 'Enter another number'."""
    t = text.strip()
    if len(t) > 22:
        return None
    if re.search(r"[A-Za-z]", t):
        return None
    d = digits_only(t)
    if 9 <= len(d) <= 13:
        return "+" + d if t.startswith("+") else ("+998" + d if len(d) == 9 else "+" + d)
    return None


def phone_match(p1: str, p2: str) -> bool:
    d1, d2 = digits_only(p1), digits_only(p2)
    if len(d1) < 7 or len(d2) < 7:
        return False
    return d1[-9:] == d2[-9:]


def get_user(chat_id: int) -> Dict[str, Any]:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT chat_id, lang, phone, username FROM users WHERE chat_id=?", (chat_id,)).fetchone()
        links = conn.execute("SELECT order_code FROM order_links WHERE chat_id=?", (chat_id,)).fetchall()
    if not row:
        return {"chat_id": chat_id, "lang": "uz", "phone": "", "username": "", "codes": []}
    return {
        "chat_id": row[0],
        "lang": row[1] if row[1] in TXT else "uz",
        "phone": row[2] or "",
        "username": row[3] or "",
        "codes": [x[0] for x in links],
    }


def upsert_user(chat_id: int, lang: Optional[str] = None, phone: Optional[str] = None, username: Optional[str] = None) -> None:
    cur = get_user(chat_id)
    new_lang = lang if lang in TXT else cur["lang"]
    new_phone = phone if phone is not None else cur["phone"]
    new_uname = username if username is not None else cur["username"]
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO users (chat_id, lang, phone, username, updated_at)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(chat_id) DO UPDATE SET
                lang=excluded.lang,
                phone=excluded.phone,
                username=excluded.username,
                updated_at=CURRENT_TIMESTAMP
            """,
            (chat_id, new_lang, new_phone, new_uname),
        )
        conn.commit()


def link_order_code(chat_id: int, code: str) -> None:
    clean = re.sub(r"[^A-Za-z0-9]", "", code).upper()
    if not clean:
        return
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("INSERT OR IGNORE INTO order_links (chat_id, order_code) VALUES (?, ?)", (chat_id, clean))
        conn.commit()


def set_pending_payment(chat_id: int, order_id: str, plan_label: str, expected_amount: int, photo_file_id: str = "") -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO pending_receipts (chat_id, photo_file_id, order_id, plan_label, expected_amount)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(chat_id) DO UPDATE SET
                photo_file_id=CASE WHEN excluded.photo_file_id != '' THEN excluded.photo_file_id ELSE pending_receipts.photo_file_id END,
                order_id=excluded.order_id,
                plan_label=excluded.plan_label,
                expected_amount=excluded.expected_amount
            """,
            (chat_id, photo_file_id, str(order_id), plan_label, int(expected_amount)),
        )
        conn.commit()


def get_pending_payment(chat_id: int) -> Optional[Dict[str, Any]]:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT photo_file_id, order_id, plan_label, expected_amount FROM pending_receipts WHERE chat_id=?",
            (chat_id,),
        ).fetchone()
    if not row:
        return None
    return {
        "photo_file_id": row[0] or "",
        "order_id": row[1] or "",
        "plan_label": row[2] or "",
        "expected_amount": int(row[3] or 0),
    }


def clear_pending_payment(chat_id: int) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM pending_receipts WHERE chat_id=?", (chat_id,))
        conn.commit()


def get_all_users() -> List[Dict[str, Any]]:
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute("SELECT chat_id, lang, phone, username FROM users").fetchall()
    return [
        {"chat_id": r[0], "lang": r[1] if r[1] in TXT else "uz", "phone": r[2] or "", "username": r[3] or ""}
        for r in rows
    ]


def get_users_for_order(ord_obj: Dict[str, Any]) -> List[Dict[str, Any]]:
    matched: Dict[int, Dict[str, Any]] = {}
    cid_raw = str(ord_obj.get("customerChatId") or "").strip()
    if cid_raw.isdigit():
        u = get_user(int(cid_raw))
        matched[u["chat_id"]] = u
    ord_code = re.sub(r"[^A-Za-z0-9]", "", str(ord_obj.get("orderCode") or "")).upper()
    ord_phone = str(ord_obj.get("phone") or "")
    ord_tg = str(ord_obj.get("telegram") or "").lstrip("@").strip().lower()

    with sqlite3.connect(DB_PATH) as conn:
        if ord_code:
            for (cid,) in conn.execute("SELECT chat_id FROM order_links WHERE order_code=?", (ord_code,)).fetchall():
                matched[cid] = get_user(cid)
    for u in get_all_users():
        if u["phone"] and ord_phone and phone_match(u["phone"], ord_phone):
            matched[u["chat_id"]] = u
        if u["username"] and ord_tg and u["username"].lower() == ord_tg:
            matched[u["chat_id"]] = u
    return list(matched.values())


def get_notified_state(order_id: str) -> Tuple[int, str, int]:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT last_stage, last_status, reminder_sent FROM notified_orders WHERE order_id=?",
            (str(order_id),),
        ).fetchone()
    if not row:
        return (0, "", 0)
    return (int(row[0] or 0), str(row[1] or ""), int(row[2] or 0))


def set_notified_state(order_id: str, stage: int, status: str, reminder_sent: int) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO notified_orders (order_id, last_stage, last_status, reminder_sent)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(order_id) DO UPDATE SET
                last_stage=excluded.last_stage,
                last_status=excluded.last_status,
                reminder_sent=excluded.reminder_sent
            """,
            (str(order_id), int(stage), str(status), int(reminder_sent)),
        )
        conn.commit()


# ---------------- Supabase REST Helpers ----------------
def supa_headers() -> Dict[str, str]:
    return {
        "apikey": SUPABASE_ANON_KEY,
        "Authorization": f"Bearer {SUPABASE_ANON_KEY}",
        "Content-Type": "application/json",
    }


def normalize_order_row(row: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    cname = str(row.get("customer_name") or "")
    if cname == "__7STAR_CATALOG_SYNC__" or str(row.get("phone") or "") == "__CATALOG__":
        return None
    raw_items = row.get("items") or []
    meta: Dict[str, Any] = {}
    items: List[Dict[str, Any]] = []
    if isinstance(raw_items, list):
        for it in raw_items:
            if isinstance(it, dict) and it.get("_7star_meta"):
                meta = it["_7star_meta"]
            elif isinstance(it, dict):
                items.append(it)
    oid = row.get("id")
    code = meta.get("orderCode") or f"7S-{str(oid)[-4:]}"
    status = meta.get("status") or row.get("status") or "pending"
    stage = max(1, min(5, int(meta.get("cargoStage") or 1)))
    return {
        "id": oid,
        "orderCode": str(code),
        "name": cname or "Mijoz",
        "phone": str(row.get("phone") or ""),
        "address": str(row.get("address") or ""),
        "total": int(float(row.get("total_amount") or 0)),
        "items": items,
        "meta": meta,
        "status": str(status),
        "cargoStage": stage,
        "telegram": str(meta.get("telegram") or ""),
        "customerChatId": str(meta.get("customerChatId") or ""),
        "paymentPlan": str(meta.get("paymentPlan") or ""),
        "date": str(meta.get("date") or str(row.get("created_at") or "")[:16].replace("T", " ")),
        "created_at": str(row.get("created_at") or ""),
    }


async def fetch_orders() -> List[Dict[str, Any]]:
    if not SUPABASE_URL or not SUPABASE_ANON_KEY:
        log.warning("SUPABASE_URL or SUPABASE_ANON_KEY missing!")
        return []
    url = f"{SUPABASE_URL}/rest/v1/orders?select=*&order=created_at.desc&limit=100"
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12)) as sess:
            async with sess.get(url, headers=supa_headers()) as resp:
                if resp.status != 200:
                    log.warning("Supabase orders fetch HTTP %s: %s", resp.status, (await resp.text())[:200])
                    return []
                rows = await resp.json()
                out = []
                for r in rows:
                    n = normalize_order_row(r)
                    if n:
                        out.append(n)
                return out
    except Exception as exc:
        log.warning("Supabase orders fetch exception: %s", exc)
        return []


async def fetch_products_for_ai() -> List[Dict[str, Any]]:
    if not SUPABASE_URL or not SUPABASE_ANON_KEY:
        return []
    items_map: Dict[str, Dict[str, Any]] = {}
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as sess:
            # 1. Read from `products` table
            url_p = f"{SUPABASE_URL}/rest/v1/products?select=id,name,category,price,sku,material,stock&limit=100"
            async with sess.get(url_p, headers=supa_headers()) as resp:
                if resp.status == 200:
                    for r in await resp.json():
                        if r.get("sku") != "__7STAR_SYS_CFG__":
                            items_map[str(r.get("id"))] = r
            # 2. Also read cloud catalog snapshot inside `orders` (`__7STAR_CATALOG_SYNC__`)
            url_c = f"{SUPABASE_URL}/rest/v1/orders?select=items&customer_name=eq.__7STAR_CATALOG_SYNC__&order=created_at.desc&limit=1"
            async with sess.get(url_c, headers=supa_headers()) as resp:
                if resp.status == 200:
                    rows = await resp.json()
                    if rows and isinstance(rows[0].get("items"), list):
                        for entry in rows[0]["items"]:
                            if isinstance(entry, dict) and isinstance(entry.get("_7star_catalog_v3"), dict):
                                for cp in entry["_7star_catalog_v3"].get("customProducts") or []:
                                    if isinstance(cp, dict) and cp.get("id") is not None:
                                        items_map[str(cp["id"])] = {
                                            "id": cp.get("id"),
                                            "name": cp.get("name"),
                                            "category": cp.get("category"),
                                            "price": cp.get("price"),
                                            "sku": cp.get("sku"),
                                            "material": cp.get("material"),
                                            "stock": cp.get("stock"),
                                        }
    except Exception as exc:
        log.warning("fetch_products_for_ai exception: %s", exc)
    return list(items_map.values())


async def update_order_in_supabase(
    ord_obj: Dict[str, Any],
    new_status: Optional[str] = None,
    new_stage: Optional[int] = None,
    customer_chat_id: Optional[str] = None,
    payment_plan: Optional[str] = None,
) -> bool:
    if not SUPABASE_URL or not SUPABASE_ANON_KEY:
        return False
    meta = dict(ord_obj.get("meta") or {})
    if new_status:
        meta["status"] = new_status
        ord_obj["status"] = new_status
    if new_stage:
        meta["cargoStage"] = int(new_stage)
        ord_obj["cargoStage"] = int(new_stage)
    if customer_chat_id:
        meta["customerChatId"] = str(customer_chat_id)
        ord_obj["customerChatId"] = str(customer_chat_id)
    if payment_plan:
        meta["paymentPlan"] = payment_plan
        ord_obj["paymentPlan"] = payment_plan
    ord_obj["meta"] = meta
    packed = list(ord_obj.get("items") or []) + [{"_7star_meta": meta}]
    url = f"{SUPABASE_URL}/rest/v1/orders?id=eq.{ord_obj['id']}"
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12)) as sess:
            async with sess.patch(url, headers=supa_headers(), json={"items": packed}) as resp:
                return resp.status in (200, 204)
    except Exception as exc:
        log.warning("Supabase update order exception: %s", exc)
        return False


def get_order_photo_ref(ord_obj: Dict[str, Any]) -> Optional[str]:
    for it in ord_obj.get("items") or []:
        src = str(it.get("selectedImage") or "").strip()
        if src.startswith("tgfile:"):
            return src[7:]
        if src.startswith("http://") or src.startswith("https://"):
            return src
    return None


def format_order_card(ord_obj: Dict[str, Any], lang: str = "uz", heading: Optional[str] = None) -> str:
    t = TXT.get(lang, TXT["uz"])
    st_num = max(1, min(5, int(ord_obj.get("cargoStage") or 1)))
    st = STAGES[st_num]
    st_title, st_desc, st_day = st[lang]
    emoji = "❌" if ord_obj.get("status") == "rejected" else st["emoji"]
    bar = "░" * 5 if ord_obj.get("status") == "rejected" else ("█" * st_num + "░" * (5 - st_num))
    pct = 0 if ord_obj.get("status") == "rejected" else st_num * 20

    lines = [
        heading or f"{emoji} <b>7STAR ATELIER — #{ord_obj['orderCode']}</b>",
        "━━━━━━━━━━━━━━━━━━━━",
        f"🧾 <b>#{ord_obj['orderCode']}</b> | 📅 {t['date_lbl']}: {ord_obj.get('date', '')}",
        f"📊 {t['progress_lbl']}: <code>[{bar}]</code> <b>{pct}%</b>",
        "",
    ]
    for idx, it in enumerate(ord_obj.get("items") or [], start=1):
        name = it.get("name", "7STAR")
        sz = str(it.get("selectedSize") or "").strip()
        col = it.get("selectedColor") or "Standard"
        pr = fmt_money(it.get("price") or 0)
        meta_parts = [col] + ([f"Size: {sz}"] if sz else [])
        lines.append(f"{idx}. <b>{name}</b> ({', '.join(meta_parts)}) — {pr} UZS")
    lines.extend([
        "",
        f"💰 <b>{t['total_lbl']}: {fmt_money(ord_obj.get('total'))} UZS</b>",
        f"📍 {t['addr_lbl']}: {ord_obj.get('address', '')}",
        "",
        f"{emoji} <b>{t['stage_lbl']} ({st_day}):</b> {st_title}",
        f"✨ {st_desc}",
        "",
        f"💬 {t['questions_lbl']}: @{ADMIN_USERNAME}",
    ])
    return "\n".join(lines)


def order_customer_keyboard(ord_obj: Dict[str, Any], lang: str) -> Optional[InlineKeyboardMarkup]:
    if ord_obj.get("status") in ("paid", "rejected"):
        return None
    label = TXT[lang]["pay_btn"].format(amount=fmt_money(ord_obj.get("total")))
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=label, callback_data=f"pay:ord:{ord_obj['id']}")]])


async def send_order_card(bot: Bot, chat_id: int, ord_obj: Dict[str, Any], lang: str, heading: Optional[str] = None, reply_markup: Any = None) -> None:
    caption = format_order_card(ord_obj, lang, heading=heading)
    photo_ref = get_order_photo_ref(ord_obj)
    if photo_ref and len(caption) <= 1020:
        try:
            await bot.send_photo(chat_id=chat_id, photo=photo_ref, caption=caption, reply_markup=reply_markup)
            return
        except Exception:
            pass
    await bot.send_message(chat_id=chat_id, text=caption, reply_markup=reply_markup)


async def call_gemini(parts: List[Dict[str, Any]], max_tokens: int = 450) -> Optional[str]:
    if not GEMINI_API_KEY:
        return None
    body = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"temperature": 0.5, "maxOutputTokens": max_tokens},
    }
    headers = {"Content-Type": "application/json", "x-goog-api-key": GEMINI_API_KEY}
    for model in GEMINI_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as sess:
                async with sess.post(url, headers=headers, json=body) as resp:
                    if resp.status != 200:
                        log.warning("Gemini %s HTTP %s: %s", model, resp.status, (await resp.text())[:200])
                        continue
                    data = await resp.json()
                    cands = data.get("candidates") or []
                    if cands:
                        out_parts = (cands[0].get("content") or {}).get("parts") or []
                        if out_parts and out_parts[0].get("text"):
                            return out_parts[0]["text"].strip()
        except Exception as exc:
            log.warning("Gemini %s exception: %s", model, exc)
    return None


async def ask_gemini(user_text: str, lang: str, user_orders: List[Dict[str, Any]], catalog: List[Dict[str, Any]]) -> str:
    ord_summary = [
        f"#{o['orderCode']} | {fmt_money(o['total'])} UZS | Status: {o['status']} | Stage {o['cargoStage']}/5 ({STAGES[o['cargoStage']][lang][0]}) | Date: {o['date']}"
        for o in user_orders[:5]
    ]
    cat_summary = [
        f"{p.get('name')} [{p.get('category')}] - {fmt_money(p.get('price'))} UZS ({p.get('material')}, stock: {p.get('stock')})"
        for p in catalog[:45]
    ]
    lang_name = {"uz": "Uzbek", "ru": "Russian", "en": "English"}.get(lang, "Uzbek")
    prompt = (
        f"You are the luxury AI Stylist and Order Assistant for 7STAR Atelier (Old Money style).\n"
        f"ALWAYS reply in {lang_name}. Keep answers warm, concise, and helpful.\n"
        f"Avia-Cargo delivery from Guangzhou to Tashkent takes 5-8 business days.\n"
        f"Customer's orders:\n" + ("\n".join(ord_summary) if ord_summary else "No orders linked yet.") + "\n\n"
        f"Live 7STAR catalog:\n" + ("\n".join(cat_summary) if cat_summary else "Catalog is empty right now.") + "\n\n"
        f"When recommending outfits, ONLY recommend real items from the live catalog above with exact names and UZS prices.\n"
        f"Customer message: {user_text}"
    )
    ans = await call_gemini([{"text": prompt}], max_tokens=450)
    return ans or TXT[lang]["ai_no_key"].format(admin=ADMIN_USERNAME)


async def ocr_receipt_amount(bot: Bot, photo_file_id: str, expected_amount: int) -> str:
    if not GEMINI_API_KEY:
        return ""
    try:
        f = await bot.get_file(photo_file_id)
        buf = await bot.download_file(f.file_path)
        raw = buf.read()
        b64 = base64.b64encode(raw).decode("ascii")
        prompt = (
            "Extract ONLY the transfer/payment amount (integer in UZS) and sender/date from this bank receipt image. "
            "Reply in 1 short line in Uzbek like: `Chek summasi: 570 000 so'm • 18:51`."
        )
        ans = await call_gemini([{"text": prompt}, {"inline_data": {"mime_type": "image/jpeg", "data": b64}}], max_tokens=100)
        if not ans:
            return ""
        nums = digits_only(ans)
        if expected_amount > 0 and nums:
            # Check if expected amount digits appear in OCR line
            exp_digits = str(int(expected_amount))
            match_tag = " (✅ Mos keldi)" if exp_digits in nums else " (⚠️ Summani tekshiring)"
            return f"🤖 AI OCR: {ans}{match_tag}"
        return f"🤖 AI OCR: {ans}"
    except Exception:
        return ""


# ---------------- Keyboards ----------------
def lang_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[
            InlineKeyboardButton(text="🇺🇿 O‘zbekcha", callback_data="lang:uz"),
            InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang:ru"),
            InlineKeyboardButton(text="🇬🇧 English", callback_data="lang:en"),
        ]]
    )


def main_menu_keyboard(lang: str, chat_id: int) -> ReplyKeyboardMarkup:
    t = TXT.get(lang, TXT["uz"])
    rows = [
        [KeyboardButton(text=t["menu_shop"], web_app=WebAppInfo(url=WEBAPP_URL))],
        [KeyboardButton(text=t["menu_orders"]), KeyboardButton(text=t["menu_pay"])],
        [KeyboardButton(text=t["menu_ai"]), KeyboardButton(text=t["menu_phone"])],
    ]
    if chat_id in ADMIN_IDS:
        rows.append([KeyboardButton(text=t["menu_admin"]), KeyboardButton(text=t["menu_lang"])])
    else:
        rows.append([KeyboardButton(text=t["menu_lang"])])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def phone_keyboard(lang: str) -> ReplyKeyboardMarkup:
    t = TXT.get(lang, TXT["uz"])
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=t["btn_send_contact"], request_contact=True)],
            [KeyboardButton(text=t["btn_manual_phone"])],
            [KeyboardButton(text=t["btn_back"])],
        ],
        resize_keyboard=True,
    )


def admin_order_keyboard(ord_obj: Dict[str, Any]) -> InlineKeyboardMarkup:
    oid = ord_obj["id"]
    st = max(1, min(5, int(ord_obj.get("cargoStage") or 1)))
    stage_row = [
        InlineKeyboardButton(
            text=(f"✅{s}" if s == st else f"{STAGES[s]['emoji']}{s}"),
            callback_data=f"adm:stage:{oid}:{s}",
        )
        for s in range(1, 6)
    ]
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ To‘lovni tasdiqlash", callback_data=f"adm:approve:{oid}"),
                InlineKeyboardButton(text="❌ Rad etish", callback_data=f"adm:reject:{oid}"),
            ],
            stage_row,
        ]
    )


# ---------------- Router & Handlers ----------------
class BotStates(StatesGroup):
    waiting_manual_phone = State()
    waiting_ai_question = State()


router = Router()


def user_orders_filter(orders: List[Dict[str, Any]], user: Dict[str, Any]) -> List[Dict[str, Any]]:
    res = []
    cid_str = str(user["chat_id"])
    codes = set(user.get("codes") or [])
    uname = str(user.get("username") or "").lower()
    for o in orders:
        oc = re.sub(r"[^A-Za-z0-9]", "", str(o.get("orderCode") or "")).upper()
        if str(o.get("customerChatId") or "") == cid_str:
            res.append(o)
        elif oc and oc in codes:
            res.append(o)
        elif user["phone"] and phone_match(user["phone"], o.get("phone", "")):
            res.append(o)
        elif uname and str(o.get("telegram") or "").lstrip("@").lower() == uname:
            res.append(o)
    return res


async def show_orders_for_user(bot: Bot, chat_id: int, u: Dict[str, Any]) -> None:
    all_orders = await fetch_orders()
    mine = user_orders_filter(all_orders, u)
    if not mine:
        await bot.send_message(
            chat_id,
            TXT[u["lang"]]["no_orders"].format(phone=u["phone"] or "—"),
            reply_markup=phone_keyboard(u["lang"]),
        )
        return
    for o in mine[:5]:
        await send_order_card(bot, chat_id, o, u["lang"], reply_markup=order_customer_keyboard(o, u["lang"]))


async def forward_receipt_to_admins(bot: Bot, message: Message, u: Dict[str, Any], photo_file_id: str, target: Optional[Dict[str, Any]], plan_label: str = "", expected_amount: int = 0) -> None:
    code_lbl = target["orderCode"] if target else "NOMA'LUM"
    await message.answer(TXT[u["lang"]]["receipt_received"].format(code=code_lbl), reply_markup=main_menu_keyboard(u["lang"], message.chat.id))

    exp_amt = expected_amount or (int(target["total"]) if target else 0)
    ocr_line = await ocr_receipt_amount(bot, photo_file_id, exp_amt)

    caption_lines = [
        "💳 <b>YANGI TO‘LOV CHEKI</b>",
        "━━━━━━━━━━━━━━━━━━━━",
        f"👤 Mijoz: <b>{message.from_user.full_name}</b> (@{message.from_user.username or '—'})",
        f"📱 Tel: <b>{target['phone'] if target else (u['phone'] or '—')}</b>",
        f"📦 Buyurtma: <b>#{code_lbl}</b>",
    ]
    if target:
        caption_lines.append(f"📅 Sana: {target['date']}")
        caption_lines.append(f"📍 Manzil: {target['address']}")
        caption_lines.append(f"💰 Buyurtma summasi: <b>{fmt_money(target['total'])} UZS</b>")
        if plan_label:
            caption_lines.append(f"💳 Reja: <b>{plan_label}</b> ({fmt_money(exp_amt)} UZS)")
        caption_lines.append("\n🧥 <b>Buyurtma tarkibi:</b>")
        for idx, it in enumerate(target.get("items") or [], start=1):
            sz = str(it.get("selectedSize") or "").strip()
            meta_s = f"{it.get('selectedColor', 'Standard')}" + (f", {sz}" if sz else "")
            caption_lines.append(f"{idx}. {it.get('name', '7STAR')} ({meta_s}) — {fmt_money(it.get('price'))} UZS")
    if ocr_line:
        caption_lines.append(f"\n{ocr_line}")

    caption = "\n".join(caption_lines)[:1020]
    kb = admin_order_keyboard(target) if target else None
    prod_photo = get_order_photo_ref(target) if target else None

    for adm_id in ADMIN_IDS:
        try:
            await bot.send_photo(chat_id=adm_id, photo=photo_file_id, caption=caption, reply_markup=kb)
            if prod_photo and target:
                try:
                    await bot.send_photo(chat_id=adm_id, photo=prod_photo, caption=f"🧥 #{code_lbl} — Buyurtma qilingan mahsulot rasmi")
                except Exception:
                    pass
        except Exception as exc:
            log.warning("Failed forwarding receipt to admin %s: %s", adm_id, exc)


@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject, state: FSMContext, bot: Bot) -> None:
    await state.clear()
    cid = message.chat.id
    uname = message.from_user.username or "" if message.from_user else ""
    upsert_user(cid, username=uname)

    args = (command.args or "").strip()
    if args.startswith("order_"):
        code_raw = args.replace("order_", "").strip()
        clean_code = re.sub(r"[^A-Za-z0-9]", "", code_raw).upper()
        if clean_code:
            link_order_code(cid, clean_code)
            u = get_user(cid)
            all_orders = await fetch_orders()
            for o in all_orders:
                if re.sub(r"[^A-Za-z0-9]", "", o["orderCode"]).upper() == clean_code:
                    await update_order_in_supabase(o, customer_chat_id=str(cid))
                    await send_order_card(
                        bot, cid, o, u["lang"],
                        heading=TXT[u["lang"]]["order_linked"].format(code=o["orderCode"]),
                        reply_markup=order_customer_keyboard(o, u["lang"]),
                    )
                    return
            await message.answer(TXT[u["lang"]]["order_linked"].format(code=code_raw), reply_markup=main_menu_keyboard(u["lang"], cid))
            return

    u = get_user(cid)
    await message.answer(TXT[u["lang"]]["choose_lang"], reply_markup=lang_keyboard())


@router.callback_query(F.data.startswith("lang:"))
async def cb_set_lang(cb: CallbackQuery) -> None:
    lang = cb.data.split(":", 1)[1]
    if lang not in TXT:
        lang = "uz"
    upsert_user(cb.message.chat.id, lang=lang, username=(cb.from_user.username or ""))
    await cb.message.answer(TXT[lang]["menu_ready"], reply_markup=main_menu_keyboard(lang, cb.message.chat.id))
    await cb.answer()


@router.message(F.text.in_([TXT[l]["btn_back"] for l in TXT]))
async def go_back(message: Message, state: FSMContext) -> None:
    await state.clear()
    u = get_user(message.chat.id)
    await message.answer(TXT[u["lang"]]["menu_ready"], reply_markup=main_menu_keyboard(u["lang"], message.chat.id))


@router.message(F.text.in_([TXT[l]["menu_lang"] for l in TXT]))
async def open_lang(message: Message) -> None:
    u = get_user(message.chat.id)
    await message.answer(TXT[u["lang"]]["choose_lang"], reply_markup=lang_keyboard())


@router.message(F.text.in_([TXT[l]["menu_phone"] for l in TXT]))
async def open_phone_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    u = get_user(message.chat.id)
    await message.answer(TXT[u["lang"]]["share_phone_prompt"], reply_markup=phone_keyboard(u["lang"]))


@router.message(F.contact)
async def handle_contact(message: Message, state: FSMContext, bot: Bot) -> None:
    await state.clear()
    phone = message.contact.phone_number if message.contact else ""
    upsert_user(message.chat.id, phone=phone, username=(message.from_user.username or ""))
    u = get_user(message.chat.id)
    await message.answer(TXT[u["lang"]]["phone_saved"].format(phone=phone), reply_markup=main_menu_keyboard(u["lang"], message.chat.id))
    await show_orders_for_user(bot, message.chat.id, u)


@router.message(F.text.in_([TXT[l]["btn_manual_phone"] for l in TXT]))
async def ask_manual_phone(message: Message, state: FSMContext) -> None:
    u = get_user(message.chat.id)
    await state.set_state(BotStates.waiting_manual_phone)
    await message.answer(TXT[u["lang"]]["type_phone"], reply_markup=phone_keyboard(u["lang"]))


@router.message(BotStates.waiting_manual_phone)
async def save_manual_phone(message: Message, state: FSMContext, bot: Bot) -> None:
    u = get_user(message.chat.id)
    txt = (message.text or "").strip()
    if len(digits_only(txt)) < 9:
        await message.answer(TXT[u["lang"]]["bad_phone"])
        return
    await state.clear()
    norm = extract_phone_from_text(txt) or txt
    upsert_user(message.chat.id, phone=norm, username=(message.from_user.username or ""))
    u = get_user(message.chat.id)
    await message.answer(TXT[u["lang"]]["phone_saved"].format(phone=norm), reply_markup=main_menu_keyboard(u["lang"], message.chat.id))
    await show_orders_for_user(bot, message.chat.id, u)


@router.message(F.text.in_([TXT[l]["menu_orders"] for l in TXT]))
async def show_my_orders(message: Message, state: FSMContext, bot: Bot) -> None:
    await state.clear()
    u = get_user(message.chat.id)
    await show_orders_for_user(bot, message.chat.id, u)


@router.message(F.text.in_([TXT[l]["menu_pay"] for l in TXT]))
async def show_payment_info(message: Message, state: FSMContext) -> None:
    await state.clear()
    u = get_user(message.chat.id)
    all_orders = await fetch_orders()
    unpaid = [o for o in user_orders_filter(all_orders, u) if o["status"] not in ("paid", "rejected")]
    if unpaid:
        rows = [
            [InlineKeyboardButton(text=f"💳 #{o['orderCode']} — {fmt_money(o['total'])} UZS", callback_data=f"pay:ord:{o['id']}")]
            for o in unpaid[:5]
        ]
        await message.answer(TXT[u["lang"]]["pay_pick_order"], reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
        return
    await message.answer(
        TXT[u["lang"]]["pay_info"].format(card=CARD_NUMBER, holder=CARD_HOLDER, admin=ADMIN_USERNAME),
        reply_markup=main_menu_keyboard(u["lang"], message.chat.id),
    )


@router.callback_query(F.data.startswith("pay:ord:"))
async def cb_pay_pick_order(cb: CallbackQuery) -> None:
    oid = cb.data.split(":", 2)[2]
    u = get_user(cb.message.chat.id)
    all_orders = await fetch_orders()
    target = next((o for o in all_orders if str(o["id"]) == str(oid)), None)
    if not target:
        await cb.answer("Buyurtma topilmadi", show_alert=True)
        return
    full_amt = int(target["total"])
    half_amt = (full_amt + 1) // 2
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=TXT[u["lang"]]["plan_full_btn"].format(amount=fmt_money(full_amt)), callback_data=f"pay:plan:{oid}:full")],
        [InlineKeyboardButton(text=TXT[u["lang"]]["plan_half_btn"].format(amount=fmt_money(half_amt)), callback_data=f"pay:plan:{oid}:half")],
    ])
    await cb.message.answer(
        TXT[u["lang"]]["pay_plan_prompt"].format(code=target["orderCode"], full=fmt_money(full_amt), half=fmt_money(half_amt)),
        reply_markup=kb,
    )
    await cb.answer()


@router.callback_query(F.data.startswith("pay:plan:"))
async def cb_pay_plan(cb: CallbackQuery) -> None:
    _, _, oid, plan = cb.data.split(":", 3)
    u = get_user(cb.message.chat.id)
    all_orders = await fetch_orders()
    target = next((o for o in all_orders if str(o["id"]) == str(oid)), None)
    if not target:
        await cb.answer("Buyurtma topilmadi", show_alert=True)
        return
    full_amt = int(target["total"])
    amt = (full_amt + 1) // 2 if plan == "half" else full_amt
    plan_lbl = "50% Avans" if plan == "half" else "100% To‘liq"
    set_pending_payment(cb.message.chat.id, str(target["id"]), plan_lbl, amt)
    await cb.message.answer(
        TXT[u["lang"]]["pay_instructions"].format(
            code=target["orderCode"], plan=plan_lbl, amount=fmt_money(amt), card=CARD_NUMBER, holder=CARD_HOLDER
        )
    )
    await cb.answer()


@router.message(F.text.in_([TXT[l]["menu_ai"] for l in TXT]))
async def open_ai_mode(message: Message, state: FSMContext) -> None:
    u = get_user(message.chat.id)
    await state.set_state(BotStates.waiting_ai_question)
    await message.answer(TXT[u["lang"]]["ai_prompt"], reply_markup=main_menu_keyboard(u["lang"], message.chat.id))


@router.message(F.photo)
async def handle_receipt_photo(message: Message, bot: Bot) -> None:
    cid = message.chat.id
    u = get_user(cid)
    photo_id = message.photo[-1].file_id
    all_orders = await fetch_orders()
    mine = [o for o in user_orders_filter(all_orders, u) if o["status"] not in ("paid", "rejected")]
    pending_ctx = get_pending_payment(cid)

    # 1. If user explicitly clicked Pay for an order before sending photo
    if pending_ctx and pending_ctx.get("order_id"):
        target = next((o for o in all_orders if str(o["id"]) == str(pending_ctx["order_id"])), None)
        if target:
            clear_pending_payment(cid)
            await forward_receipt_to_admins(bot, message, u, photo_id, target, pending_ctx["plan_label"], pending_ctx["expected_amount"])
            return

    # 2. If user has exactly 1 active order
    if len(mine) == 1:
        await forward_receipt_to_admins(bot, message, u, photo_id, mine[0])
        return

    # 3. If user has 2+ active orders -> ask which one!
    if len(mine) > 1:
        set_pending_payment(cid, "", "", 0, photo_file_id=photo_id)
        rows = [
            [InlineKeyboardButton(text=f"#{o['orderCode']} — {fmt_money(o['total'])} UZS", callback_data=f"rcpt:ord:{o['id']}")]
            for o in mine[:6]
        ]
        await message.answer(TXT[u["lang"]]["pick_order_for_receipt"], reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
        return

    # 4. No active order found at all
    await forward_receipt_to_admins(bot, message, u, photo_id, None)


@router.callback_query(F.data.startswith("rcpt:ord:"))
async def cb_receipt_pick_order(cb: CallbackQuery, bot: Bot) -> None:
    cid = cb.message.chat.id
    oid = cb.data.split(":", 2)[2]
    u = get_user(cid)
    pending_ctx = get_pending_payment(cid)
    if not pending_ctx or not pending_ctx.get("photo_file_id"):
        await cb.answer("Chek rasmi topilmadi, qayta yuboring.", show_alert=True)
        return
    all_orders = await fetch_orders()
    target = next((o for o in all_orders if str(o["id"]) == str(oid)), None)
    clear_pending_payment(cid)
    await forward_receipt_to_admins(bot, cb.message, u, pending_ctx["photo_file_id"], target)
    await cb.answer("✅ Biriktirildi!")


# ---------------- Admin Panel (ONLY ADMIN_IDS) ----------------
async def send_admin_panel(bot: Bot, chat_id: int) -> None:
    all_orders = await fetch_orders()
    pending = sum(1 for o in all_orders if o["status"] == "pending")
    paid = sum(1 for o in all_orders if o["status"] == "paid")
    revenue = sum(o["total"] for o in all_orders if o["status"] == "paid" or o["cargoStage"] >= 4)
    await bot.send_message(
        chat_id,
        f"🛡 <b>7STAR ADMIN PANEL</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📦 Jami buyurtmalar: <b>{len(all_orders)}</b>\n"
        f"🟡 Kutilayotgan: <b>{pending}</b>\n"
        f"🟢 Tasdiqlangan: <b>{paid}</b>\n"
        f"💰 Tasdiqlangan summa: <b>{fmt_money(revenue)} UZS</b>\n"
        f"🌐 Supabase: <code>{'Ulandi' if all_orders else 'Buyurtma yo‘q / tekshiring'}</code>",
    )
    if not all_orders:
        return
    for o in all_orders[:6]:
        items_txt = ", ".join(it.get("name", "7STAR") for it in (o.get("items") or [])) or "—"
        txt = (
            f"📦 <b>#{o['orderCode']}</b> — {o['name']} (<code>{o['phone']}</code>)\n"
            f"🧥 {items_txt}\n"
            f"💰 <b>{fmt_money(o['total'])} UZS</b> | Holat: <b>{o['status']}</b> | Bosqich: <b>{o['cargoStage']}/5</b>\n"
            f"📅 {o['date']} | 📍 {o['address']}"
        )
        photo_ref = get_order_photo_ref(o)
        kb = admin_order_keyboard(o)
        if photo_ref and len(txt) <= 1020:
            try:
                await bot.send_photo(chat_id, photo=photo_ref, caption=txt, reply_markup=kb)
                continue
            except Exception:
                pass
        await bot.send_message(chat_id, txt, reply_markup=kb)


@router.message(F.text.in_([TXT[l]["menu_admin"] for l in TXT]))
async def btn_admin_panel(message: Message, bot: Bot) -> None:
    if message.chat.id not in ADMIN_IDS:
        return
    await send_admin_panel(bot, message.chat.id)


@router.message(Command("stat"))
@router.message(Command("admin"))
async def cmd_admin(message: Message, bot: Bot) -> None:
    if message.chat.id not in ADMIN_IDS:
        return
    await send_admin_panel(bot, message.chat.id)


@router.callback_query(F.data.startswith("adm:"))
async def cb_admin_action(cb: CallbackQuery, bot: Bot) -> None:
    if cb.message.chat.id not in ADMIN_IDS:
        await cb.answer("Ruxsat yo‘q", show_alert=True)
        return
    parts = cb.data.split(":")
    action = parts[1]
    oid = parts[2]
    all_orders = await fetch_orders()
    target = next((o for o in all_orders if str(o["id"]) == str(oid)), None)
    if not target:
        await cb.answer("Buyurtma topilmadi", show_alert=True)
        return

    if action == "approve":
        new_stage = max(2, target["cargoStage"])
        await update_order_in_supabase(target, new_status="paid", new_stage=new_stage)
        set_notified_state(str(target["id"]), new_stage, "paid", 1)
        for u in get_users_for_order(target):
            try:
                await send_order_card(bot, u["chat_id"], target, u["lang"], heading=TXT[u["lang"]]["approved_msg"].format(code=target["orderCode"]))
            except Exception:
                pass
        await cb.answer("✅ Tasdiqlandi!")
        await cb.message.answer(f"✅ <b>#{target['orderCode']}</b> tasdiqlandi va mijozga xabar yuborildi.")

    elif action == "reject":
        await update_order_in_supabase(target, new_status="rejected")
        set_notified_state(str(target["id"]), target["cargoStage"], "rejected", 1)
        for u in get_users_for_order(target):
            try:
                await bot.send_message(u["chat_id"], TXT[u["lang"]]["rejected_msg"].format(code=target["orderCode"], admin=ADMIN_USERNAME))
            except Exception:
                pass
        await cb.answer("❌ Rad etildi")
        await cb.message.answer(f"❌ <b>#{target['orderCode']}</b> rad etildi.")

    elif action == "stage" and len(parts) >= 4:
        new_st = max(1, min(5, int(parts[3])))
        new_status = "paid" if new_st == 5 else target["status"]
        await update_order_in_supabase(target, new_status=new_status, new_stage=new_st)
        set_notified_state(str(target["id"]), new_st, new_status, 1)
        for u in get_users_for_order(target):
            try:
                await send_order_card(bot, u["chat_id"], target, u["lang"], heading=TXT[u["lang"]]["status_updated"], reply_markup=order_customer_keyboard(target, u["lang"]))
            except Exception:
                pass
        await cb.answer(f"{STAGES[new_st]['emoji']} Bosqich {new_st}/5!")
        await cb.message.answer(f"{STAGES[new_st]['emoji']} <b>#{target['orderCode']}</b> → <b>{new_st}/5 ({STAGES[new_st]['uz'][0]})</b> bosqichiga o‘tkazildi.")


# ---------------- Fallback Text: Auto-Detect Phone, Order Code, or Gemini AI ----------------
@router.message(F.text)
async def handle_text(message: Message, state: FSMContext, bot: Bot) -> None:
    text = (message.text or "").strip()
    cid = message.chat.id
    u = get_user(cid)

    # 1. Auto-detect phone number EVEN if user didn't click 'Enter another number'!
    detected_phone = extract_phone_from_text(text)
    if detected_phone:
        await state.clear()
        upsert_user(cid, phone=detected_phone, username=(message.from_user.username or ""))
        u = get_user(cid)
        await message.answer(TXT[u["lang"]]["phone_saved"].format(phone=detected_phone), reply_markup=main_menu_keyboard(u["lang"], cid))
        await show_orders_for_user(bot, cid, u)
        return

    # 2. Direct order code lookup (e.g. "7S-1234" or "7S1234")
    code_match = re.search(r"7S[-_\s]?(\d{3,6})", text.upper())
    if code_match:
        clean_code = "7S" + code_match.group(1)
        link_order_code(cid, clean_code)
        all_orders = await fetch_orders()
        for o in all_orders:
            if re.sub(r"[^A-Za-z0-9]", "", o["orderCode"]).upper() == clean_code:
                await update_order_in_supabase(o, customer_chat_id=str(cid))
                await send_order_card(
                    bot, cid, o, u["lang"],
                    heading=TXT[u["lang"]]["order_linked"].format(code=o["orderCode"]),
                    reply_markup=order_customer_keyboard(o, u["lang"]),
                )
                return

    # 3. Gemini AI Stylist & Order Assistant
    all_orders, catalog = await asyncio.gather(fetch_orders(), fetch_products_for_ai())
    mine = user_orders_filter(all_orders, u)
    reply = await ask_gemini(text, u["lang"], mine, catalog)
    await message.answer(reply, reply_markup=main_menu_keyboard(u["lang"], cid))


# ---------------- Background Stage Watcher & New-Order Customer Notification ----------------
async def order_watcher_loop(bot: Bot) -> None:
    await asyncio.sleep(4)
    first_boot = True
    while True:
        try:
            all_orders = await fetch_orders()
            now_utc = dt.datetime.now(dt.timezone.utc)
            for o in all_orders:
                oid = str(o["id"])
                last_stage, last_status, rem_sent = get_notified_state(oid)
                cur_stage = int(o.get("cargoStage") or 1)
                cur_status = str(o.get("status") or "pending")

                if last_stage == 0 and last_status == "":
                    set_notified_state(oid, cur_stage, cur_status, 0)
                    # If this is a genuinely new order arriving after boot, notify the linked customer with Pay button!
                    if not first_boot and cur_status not in ("rejected",):
                        for u in get_users_for_order(o):
                            try:
                                await send_order_card(
                                    bot, u["chat_id"], o, u["lang"],
                                    heading=TXT[u["lang"]]["new_order_customer"],
                                    reply_markup=order_customer_keyboard(o, u["lang"]),
                                )
                            except Exception:
                                pass
                    continue

                if cur_stage != last_stage or cur_status != last_status:
                    set_notified_state(oid, cur_stage, cur_status, rem_sent)
                    for u in get_users_for_order(o):
                        try:
                            if cur_status == "rejected":
                                await bot.send_message(u["chat_id"], TXT[u["lang"]]["rejected_msg"].format(code=o["orderCode"], admin=ADMIN_USERNAME))
                            else:
                                await send_order_card(
                                    bot, u["chat_id"], o, u["lang"],
                                    heading=TXT[u["lang"]]["status_updated"],
                                    reply_markup=order_customer_keyboard(o, u["lang"]),
                                )
                        except Exception:
                            pass

                elif rem_sent == 0 and cur_status in ("pending", "unpaid") and cur_stage == 1 and o.get("created_at"):
                    try:
                        created_dt = dt.datetime.fromisoformat(o["created_at"].replace("Z", "+00:00"))
                        age_hours = (now_utc - created_dt).total_seconds() / 3600.0
                        if age_hours >= REMINDER_HOURS:
                            set_notified_state(oid, cur_stage, cur_status, 1)
                            for u in get_users_for_order(o):
                                try:
                                    await bot.send_message(
                                        u["chat_id"],
                                        TXT[u["lang"]]["reminder_msg"].format(name=o["name"], code=o["orderCode"]),
                                        reply_markup=order_customer_keyboard(o, u["lang"]),
                                    )
                                except Exception:
                                    pass
                    except Exception:
                        pass
            first_boot = False
        except Exception as exc:
            log.warning("Watcher loop error: %s", exc)
        await asyncio.sleep(25)


async def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN environment variable is required!")
    log.info("Supabase URL configured: %s", SUPABASE_URL or "MISSING")
    init_db()
    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    await bot.delete_webhook(drop_pending_updates=False)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)
    asyncio.create_task(order_watcher_loop(bot))
    log.info("7STAR Atelier Telegram Bot v2 started!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
