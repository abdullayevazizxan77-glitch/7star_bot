import asyncio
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

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "").strip()
WEBAPP_URL = os.getenv("WEBAPP_URL", "https://7staratelierr.uz").strip()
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
        "menu_ready": "Asosiy menyu tayyor. Kerakli bo‘limni tanlang:",
        "share_phone_prompt": (
            "📱 Buyurtmalaringizni topish uchun telefon raqamingizni ulang.\n\n"
            "• Agar saytda <b>shu Telegram raqamingiz</b> bilan zakaz bergan bo‘lsangiz — pastdagi tugmani bosing.\n"
            "• Agar saytda <b>boshqa raqam</b> kiritgan bo‘lsangiz — «✍️ Boshqa raqam kiritish» tugmasini bosib o‘sha raqamni yozing."
        ),
        "btn_send_contact": "📲 Telegram raqamimni yuborish",
        "btn_manual_phone": "✍️ Boshqa raqam kiritish",
        "btn_back": "⬅️ Menyu",
        "type_phone": "✍️ Saytda buyurtma bergan telefon raqamingizni yozing (masalan: <code>+998901234567</code>):",
        "phone_saved": "✅ Raqamingiz saqlandi: <b>{phone}</b>\nEndi shu raqam bilan berilgan buyurtmalaringiz avtomatik chiqadi!",
        "bad_phone": "⚠️ Iltimos, to‘g‘ri telefon raqam kiriting (kamida 9 ta raqam).",
        "no_orders": (
            "📦 Hozircha ulangan buyurtmalaringiz topilmadi.\n\n"
            "• «📱 Raqamni ulash» tugmasi orqali saytda ishlatgan raqamingizni kiriting.\n"
            "• Yoki saytdagi buyurtma kodingizni (masalan: <code>7S-1234</code>) shu yerga yozib yuboring."
        ),
        "pay_info": (
            "💳 <b>7STAR ATELIER — TO‘LOV MA’LUMOTLARI</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "Karta: <code>{card}</code>\n"
            "Qabul qiluvchi: <b>{holder}</b>\n\n"
            "📸 To‘lov qilgach, <b>chek rasmini</b> to‘g‘ridan-to‘g‘ri shu chatga yuboring.\n"
            "Admin tekshirib tasdiqlashi bilan buyurtmangiz reysga qo‘shiladi!\n\n"
            "💬 Savollar: @{admin}"
        ),
        "receipt_received": "✅ Chek qabul qilindi (#{code})! Admin tekshirib tez orada tasdiqlaydi.",
        "ai_prompt": (
            "🤖 <b>7STAR AI Stilist & Yordamchi</b>\n"
            "Istalgan savolingizni yozing:\n"
            "• <i>«Yukim qayerda?»</i>\n"
            "• <i>«To‘yga qora Old Money obraz tanlab ber»</i>\n"
            "• <i>«180 sm, 78 kg — qaysi razmer mos keladi?»</i>"
        ),
        "ai_no_key": "⚠️ AI yordamchi hozircha sozlanmagan. Savollaringiz bo‘yicha @{admin} ga yozishingiz mumkin.",
        "order_linked": "✅ Buyurtma <b>#{code}</b> sizning Telegram profilingizga ulandi!",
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
        "menu_ready": "Главное меню готово. Выберите раздел:",
        "share_phone_prompt": (
            "📱 Привяжите номер телефона, чтобы видеть свои заказы.\n\n"
            "• Если заказывали с <b>номера Telegram</b> — нажмите кнопку ниже.\n"
            "• Если указывали <b>другой номер</b> — нажмите «✍️ Ввести другой номер»."
        ),
        "btn_send_contact": "📲 Отправить номер Telegram",
        "btn_manual_phone": "✍️ Ввести другой номер",
        "btn_back": "⬅️ Меню",
        "type_phone": "✍️ Введите номер, с которого оформляли заказ (например: <code>+998901234567</code>):",
        "phone_saved": "✅ Номер сохранён: <b>{phone}</b>\nТеперь заказы по этому номеру будут отображаться автоматически!",
        "bad_phone": "⚠️ Введите корректный номер телефона (минимум 9 цифр).",
        "no_orders": (
            "📦 Пока не найдено привязанных заказов.\n\n"
            "• Нажмите «📱 Привязать номер» и укажите номер с сайта.\n"
            "• Или отправьте код заказа (например: <code>7S-1234</code>)."
        ),
        "pay_info": (
            "💳 <b>7STAR ATELIER — РЕКВИЗИТЫ ОПЛАТЫ</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "Карта: <code>{card}</code>\n"
            "Получатель: <b>{holder}</b>\n\n"
            "📸 После оплаты отправьте <b>фото чека</b> прямо в этот чат.\n"
            "После подтверждения админом ваш заказ сразу отправится в рейс!\n\n"
            "💬 Вопросы: @{admin}"
        ),
        "receipt_received": "✅ Чек получен (#{code})! Админ проверит и скоро подтвердит.",
        "ai_prompt": (
            "🤖 <b>7STAR AI Стилист и Помощник</b>\n"
            "Задайте любой вопрос:\n"
            "• <i>«Где мой заказ?»</i>\n"
            "• <i>«Подбери образ в стиле Old Money»</i>\n"
            "• <i>«Рост 180, вес 78 — какой размер взять?»</i>"
        ),
        "ai_no_key": "⚠️ AI-помощник пока не настроен. По вопросам пишите @{admin}.",
        "order_linked": "✅ Заказ <b>#{code}</b> привязан к вашему Telegram!",
        "status_updated": "🏛️ <b>7STAR ATELIER — СТАТУС ЗАКАЗА ОБНОВЛЁН</b>",
        "approved_msg": "✅ Оплата подтверждена! Заказ <b>#{code}</b> принят в работу.",
        "rejected_msg": "❌ Заказ/чек <b>#{code}</b> отклонён. Для уточнения напишите @{admin}.",
        "reminder_msg": "⏳ Уважаемый(ая) {name}, ваш заказ <b>#{code}</b> зарезервирован. Отправьте чек об оплате в этот чат, чтобы мы отправили его в рейс!",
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
        "menu_ready": "Main menu ready. Choose an option:",
        "share_phone_prompt": (
            "📱 Link your phone number to track your orders.\n\n"
            "• If you ordered using your <b>Telegram phone</b> — tap the button below.\n"
            "• If you used a <b>different phone</b> — tap «✍️ Enter another number»."
        ),
        "btn_send_contact": "📲 Share Telegram number",
        "btn_manual_phone": "✍️ Enter another number",
        "btn_back": "⬅️ Menu",
        "type_phone": "✍️ Type the phone number you used on the website (e.g. <code>+998901234567</code>):",
        "phone_saved": "✅ Phone saved: <b>{phone}</b>\nYour matching orders will now appear automatically!",
        "bad_phone": "⚠️ Please enter a valid phone number (at least 9 digits).",
        "no_orders": (
            "📦 No linked orders found yet.\n\n"
            "• Tap «📱 Link Phone» and enter the number you used on the site.\n"
            "• Or send your order code (e.g. <code>7S-1234</code>)."
        ),
        "pay_info": (
            "💳 <b>7STAR ATELIER — PAYMENT DETAILS</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "Card: <code>{card}</code>\n"
            "Holder: <b>{holder}</b>\n\n"
            "📸 After paying, send the <b>receipt photo</b> right here in this chat.\n"
            "Once confirmed by admin, your order joins the next flight!\n\n"
            "💬 Support: @{admin}"
        ),
        "receipt_received": "✅ Receipt received (#{code})! Admin will verify it shortly.",
        "ai_prompt": (
            "🤖 <b>7STAR AI Stylist & Assistant</b>\n"
            "Ask anything:\n"
            "• <i>«Where is my order?»</i>\n"
            "• <i>«Build an Old Money outfit for a wedding»</i>\n"
            "• <i>«180 cm, 78 kg — which size fits me?»</i>"
        ),
        "ai_no_key": "⚠️ AI assistant is not configured yet. Please contact @{admin}.",
        "order_linked": "✅ Order <b>#{code}</b> is now linked to your Telegram!",
        "status_updated": "🏛️ <b>7STAR ATELIER — ORDER STATUS UPDATED</b>",
        "approved_msg": "✅ Payment confirmed! Order <b>#{code}</b> is now approved and in processing.",
        "rejected_msg": "❌ Payment/order <b>#{code}</b> was rejected. Please contact @{admin} for details.",
        "reminder_msg": "⏳ Dear {name}, your order <b>#{code}</b> is reserved. Send your payment receipt photo here to dispatch it on the next flight!",
        "total_lbl": "Total",
        "date_lbl": "Date",
        "addr_lbl": "Address",
        "progress_lbl": "Progress",
        "stage_lbl": "Current stage",
        "questions_lbl": "Questions",
    },
}


# ---------------- SQLite User & Notification Store ----------------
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
        conn.commit()


def digits_only(val: str) -> str:
    return re.sub(r"\D", "", str(val or ""))


def phone_match(p1: str, p2: str) -> bool:
    d1, d2 = digits_only(p1), digits_only(p2)
    if len(d1) < 7 or len(d2) < 7:
        return False
    return d1[-9:] == d2[-9:]


def get_user(chat_id: int) -> Dict[str, Any]:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT chat_id, lang, phone, username FROM users WHERE chat_id=?",
            (chat_id,),
        ).fetchone()
        links = conn.execute(
            "SELECT order_code FROM order_links WHERE chat_id=?",
            (chat_id,),
        ).fetchall()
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
        conn.execute(
            "INSERT OR IGNORE INTO order_links (chat_id, order_code) VALUES (?, ?)",
            (chat_id, clean),
        )
        conn.commit()


def get_all_users() -> List[Dict[str, Any]]:
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute("SELECT chat_id, lang, phone, username FROM users").fetchall()
    out = []
    for r in rows:
        out.append({"chat_id": r[0], "lang": r[1] if r[1] in TXT else "uz", "phone": r[2] or "", "username": r[3] or ""})
    return out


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
    return [u for cid, u in matched.items() if cid not in ADMIN_IDS]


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
    stage = int(meta.get("cargoStage") or (5 if status == "paid" and False else 1))
    stage = max(1, min(5, stage))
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
        "raw_items": raw_items,
    }


async def fetch_orders() -> List[Dict[str, Any]]:
    if not SUPABASE_URL or not SUPABASE_ANON_KEY:
        return []
    url = f"{SUPABASE_URL}/rest/v1/orders?select=*&order=created_at.desc&limit=100"
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12)) as sess:
            async with sess.get(url, headers=supa_headers()) as resp:
                if resp.status != 200:
                    log.warning("Supabase orders fetch failed: HTTP %s", resp.status)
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
    url = f"{SUPABASE_URL}/rest/v1/products?select=id,name,category,price,sku,material,stock&limit=80"
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as sess:
            async with sess.get(url, headers=supa_headers()) as resp:
                if resp.status != 200:
                    return []
                rows = await resp.json()
                return [r for r in rows if r.get("sku") != "__7STAR_SYS_CFG__"]
    except Exception:
        return []


async def update_order_in_supabase(ord_obj: Dict[str, Any], new_status: Optional[str] = None, new_stage: Optional[int] = None, customer_chat_id: Optional[str] = None) -> bool:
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
    packed = list(ord_obj.get("items") or []) + [{"_7star_meta": meta}]
    url = f"{SUPABASE_URL}/rest/v1/orders?id=eq.{ord_obj['id']}"
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12)) as sess:
            async with sess.patch(url, headers=supa_headers(), json={"items": packed}) as resp:
                return resp.status in (200, 204)
    except Exception as exc:
        log.warning("Supabase update order exception: %s", exc)
        return False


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
        pr = f"{int(float(it.get('price') or 0)):,}".replace(",", " ")
        meta_parts = [col] + ([f"Size: {sz}"] if sz else [])
        lines.append(f"{idx}. <b>{name}</b> ({', '.join(meta_parts)}) — {pr} UZS")
    total_str = f"{int(ord_obj.get('total') or 0):,}".replace(",", " ")
    lines.extend([
        "",
        f"💰 <b>{t['total_lbl']}: {total_str} UZS</b>",
        f"📍 {t['addr_lbl']}: {ord_obj.get('address', '')}",
        "",
        f"{emoji} <b>{t['stage_lbl']} ({st_day}):</b> {st_title}",
        f"✨ {st_desc}",
        "",
        f"💬 {t['questions_lbl']}: @{ADMIN_USERNAME}",
    ])
    return "\n".join(lines)


async def ask_gemini(user_text: str, lang: str, user_orders: List[Dict[str, Any]], catalog: List[Dict[str, Any]]) -> str:
    if not GEMINI_API_KEY:
        return TXT[lang]["ai_no_key"].format(admin=ADMIN_USERNAME)

    ord_summary = []
    for o in user_orders[:5]:
        st_num = o.get("cargoStage", 1)
        st_title = STAGES.get(st_num, STAGES[1])[lang][0]
        ord_summary.append(f"#{o['orderCode']} | {o['total']} UZS | Status: {o['status']} | Stage {st_num}/5 ({st_title}) | Date: {o['date']}")

    cat_summary = []
    for p in catalog[:40]:
        cat_summary.append(f"{p.get('name')} [{p.get('category')}] - {p.get('price')} UZS ({p.get('material')}, stock: {p.get('stock')})")

    lang_name = {"uz": "Uzbek", "ru": "Russian", "en": "English"}.get(lang, "Uzbek")
    system_prompt = (
        f"You are the luxury AI Stylist and Order Assistant for 7STAR Atelier (Old Money style menswear, womenswear, shoes 36-46, accessories).\n"
        f"ALWAYS reply in {lang_name}. Keep answers warm, concise, and helpful.\n"
        f"Avia-Cargo delivery from Guangzhou to Tashkent takes 5-8 business days.\n"
        f"Customer's current orders:\n" + ("\n".join(ord_summary) if ord_summary else "No orders linked yet.") + "\n\n"
        f"Available 7STAR catalog items:\n" + ("\n".join(cat_summary) if cat_summary else "Catalog unavailable.") + "\n\n"
        f"When recommending outfits, ONLY recommend real items from the catalog above with their exact names and UZS prices."
    )

    body = {
        "contents": [{"role": "user", "parts": [{"text": f"{system_prompt}\n\nCustomer message: {user_text}"}]}],
        "generationConfig": {"temperature": 0.6, "maxOutputTokens": 450},
    }
    headers = {"Content-Type": "application/json", "x-goog-api-key": GEMINI_API_KEY}
    models = (
        "gemini-3.5-flash-lite",
        "gemini-3.7-flash",
        "gemini-2.5-flash-lite",
        "gemini-2.5-flash",
        "gemini-2.0-flash",
    )
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as sess:
                async with sess.post(url, headers=headers, json=body) as resp:
                    if resp.status != 200:
                        err_txt = (await resp.text())[:250]
                        log.warning("Gemini model %s HTTP %s: %s", model, resp.status, err_txt)
                        continue
                    data = await resp.json()
                    cands = data.get("candidates") or []
                    if cands:
                        parts = (cands[0].get("content") or {}).get("parts") or []
                        if parts and parts[0].get("text"):
                            return parts[0]["text"].strip()
        except Exception as exc:
            log.warning("Gemini model %s exception: %s", model, exc)
            continue
    return TXT[lang]["ai_no_key"].format(admin=ADMIN_USERNAME)


# ---------------- Keyboards ----------------
def lang_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🇺🇿 O‘zbekcha", callback_data="lang:uz"),
                InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang:ru"),
                InlineKeyboardButton(text="🇬🇧 English", callback_data="lang:en"),
            ]
        ]
    )


def main_menu_keyboard(lang: str) -> ReplyKeyboardMarkup:
    t = TXT.get(lang, TXT["uz"])
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=t["menu_shop"], web_app=WebAppInfo(url=WEBAPP_URL))],
            [KeyboardButton(text=t["menu_orders"]), KeyboardButton(text=t["menu_pay"])],
            [KeyboardButton(text=t["menu_ai"]), KeyboardButton(text=t["menu_phone"])],
            [KeyboardButton(text=t["menu_lang"])],
        ],
        resize_keyboard=True,
    )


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
    next_st = min(5, st + 1)
    rows = [
        [
            InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"adm:approve:{oid}"),
            InlineKeyboardButton(text="❌ Rad etish", callback_data=f"adm:reject:{oid}"),
        ]
    ]
    if st < 5:
        rows.append([InlineKeyboardButton(text=f"✈️ Bosqich {st} → {next_st} ({STAGES[next_st]['uz'][0]})", callback_data=f"adm:stage:{oid}:{next_st}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ---------------- Bot Router & States ----------------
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


@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject, state: FSMContext) -> None:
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
                    await message.answer(
                        format_order_card(o, u["lang"], heading=TXT[u["lang"]]["order_linked"].format(code=o["orderCode"])),
                        reply_markup=main_menu_keyboard(u["lang"]),
                    )
                    return
            await message.answer(TXT[u["lang"]]["order_linked"].format(code=code_raw), reply_markup=main_menu_keyboard(u["lang"]))
            return

    u = get_user(cid)
    await message.answer(TXT[u["lang"]]["choose_lang"], reply_markup=lang_keyboard())


@router.callback_query(F.data.startswith("lang:"))
async def cb_set_lang(cb: CallbackQuery) -> None:
    lang = cb.data.split(":", 1)[1]
    if lang not in TXT:
        lang = "uz"
    upsert_user(cb.message.chat.id, lang=lang, username=(cb.from_user.username or ""))
    await cb.message.answer(TXT[lang]["menu_ready"], reply_markup=main_menu_keyboard(lang))
    await cb.answer()


@router.message(F.text.in_([TXT[l]["btn_back"] for l in TXT]))
async def go_back(message: Message, state: FSMContext) -> None:
    await state.clear()
    u = get_user(message.chat.id)
    await message.answer(TXT[u["lang"]]["menu_ready"], reply_markup=main_menu_keyboard(u["lang"]))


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
async def handle_contact(message: Message, state: FSMContext) -> None:
    await state.clear()
    phone = message.contact.phone_number if message.contact else ""
    upsert_user(message.chat.id, phone=phone, username=(message.from_user.username or ""))
    u = get_user(message.chat.id)
    await message.answer(TXT[u["lang"]]["phone_saved"].format(phone=phone), reply_markup=main_menu_keyboard(u["lang"]))


@router.message(F.text.in_([TXT[l]["btn_manual_phone"] for l in TXT]))
async def ask_manual_phone(message: Message, state: FSMContext) -> None:
    u = get_user(message.chat.id)
    await state.set_state(BotStates.waiting_manual_phone)
    await message.answer(TXT[u["lang"]]["type_phone"], reply_markup=phone_keyboard(u["lang"]))


@router.message(BotStates.waiting_manual_phone)
async def save_manual_phone(message: Message, state: FSMContext) -> None:
    u = get_user(message.chat.id)
    txt = (message.text or "").strip()
    if len(digits_only(txt)) < 9:
        await message.answer(TXT[u["lang"]]["bad_phone"])
        return
    await state.clear()
    upsert_user(message.chat.id, phone=txt, username=(message.from_user.username or ""))
    await message.answer(TXT[u["lang"]]["phone_saved"].format(phone=txt), reply_markup=main_menu_keyboard(u["lang"]))


@router.message(F.text.in_([TXT[l]["menu_orders"] for l in TXT]))
async def show_my_orders(message: Message, state: FSMContext) -> None:
    await state.clear()
    u = get_user(message.chat.id)
    all_orders = await fetch_orders()
    mine = user_orders_filter(all_orders, u)
    if not mine:
        await message.answer(TXT[u["lang"]]["no_orders"], reply_markup=phone_keyboard(u["lang"]))
        return
    for o in mine[:5]:
        await message.answer(format_order_card(o, u["lang"]), reply_markup=main_menu_keyboard(u["lang"]))


@router.message(F.text.in_([TXT[l]["menu_pay"] for l in TXT]))
async def show_payment_info(message: Message, state: FSMContext) -> None:
    await state.clear()
    u = get_user(message.chat.id)
    await message.answer(
        TXT[u["lang"]]["pay_info"].format(card=CARD_NUMBER, holder=CARD_HOLDER, admin=ADMIN_USERNAME),
        reply_markup=main_menu_keyboard(u["lang"]),
    )


@router.message(F.text.in_([TXT[l]["menu_ai"] for l in TXT]))
async def open_ai_mode(message: Message, state: FSMContext) -> None:
    u = get_user(message.chat.id)
    await state.set_state(BotStates.waiting_ai_question)
    await message.answer(TXT[u["lang"]]["ai_prompt"], reply_markup=main_menu_keyboard(u["lang"]))


@router.message(F.photo)
async def handle_receipt_photo(message: Message, bot: Bot) -> None:
    u = get_user(message.chat.id)
    all_orders = await fetch_orders()
    mine = user_orders_filter(all_orders, u)
    target = mine[0] if mine else None
    code_lbl = target["orderCode"] if target else "NOMA'LUM"

    await message.answer(TXT[u["lang"]]["receipt_received"].format(code=code_lbl), reply_markup=main_menu_keyboard(u["lang"]))
    photo_id = message.photo[-1].file_id
    caption = (
        f"💳 <b>YANGI TO‘LOV CHEKI</b>\n"
        f"👤 Mijoz: {message.from_user.full_name} (@{message.from_user.username or '—'})\n"
        f"📱 Ulangan tel: {u['phone'] or '—'}\n"
        f"📦 Buyurtma: <b>#{code_lbl}</b>"
    )
    if target:
        caption += f"\n💰 Summa: <b>{int(target['total']):,} UZS</b>".replace(",", " ")
    kb = admin_order_keyboard(target) if target else None
    for adm_id in ADMIN_IDS:
        try:
            await bot.send_photo(chat_id=adm_id, photo=photo_id, caption=caption, reply_markup=kb)
        except Exception as exc:
            log.warning("Failed sending receipt to admin %s: %s", adm_id, exc)


# ---------------- Admin Commands & Callbacks ----------------
@router.message(Command("stat"))
async def cmd_stat(message: Message) -> None:
    if message.chat.id not in ADMIN_IDS:
        return
    all_orders = await fetch_orders()
    pending = sum(1 for o in all_orders if o["status"] == "pending")
    paid = sum(1 for o in all_orders if o["status"] == "paid")
    revenue = sum(o["total"] for o in all_orders if o["status"] == "paid" or o["cargoStage"] >= 4)
    rev_str = f"{revenue:,}".replace(",", " ")
    await message.answer(
        f"📊 <b>7STAR ADMIN STATISTIKA</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📦 Jami buyurtmalar: <b>{len(all_orders)}</b>\n"
        f"🟡 Tekshirilmoqda: <b>{pending}</b>\n"
        f"🟢 Tasdiqlangan: <b>{paid}</b>\n"
        f"💰 Tasdiqlangan summa: <b>{rev_str} UZS</b>"
    )


@router.message(Command("admin"))
async def cmd_admin(message: Message) -> None:
    if message.chat.id not in ADMIN_IDS:
        return
    all_orders = await fetch_orders()
    if not all_orders:
        await message.answer("📦 Hozircha buyurtmalar yo‘q.")
        return
    for o in all_orders[:5]:
        text = (
            f"📦 <b>#{o['orderCode']}</b> — {o['name']} ({o['phone']})\n"
            f"💰 {int(o['total']):,} UZS | Holat: <b>{o['status']}</b> | Bosqich: <b>{o['cargoStage']}/5</b>\n"
            f"📍 {o['address']}"
        ).replace(",", " ")
        await message.answer(text, reply_markup=admin_order_keyboard(o))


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
                msg = TXT[u["lang"]]["approved_msg"].format(code=target["orderCode"])
                await bot.send_message(u["chat_id"], f"{msg}\n\n{format_order_card(target, u['lang'])}")
            except Exception:
                pass
        await cb.answer("✅ Tasdiqlandi!")
        await cb.message.answer(f"✅ #{target['orderCode']} tasdiqlandi va mijozga xabar yuborildi.")

    elif action == "reject":
        await update_order_in_supabase(target, new_status="rejected")
        set_notified_state(str(target["id"]), target["cargoStage"], "rejected", 1)
        for u in get_users_for_order(target):
            try:
                await bot.send_message(
                    u["chat_id"],
                    TXT[u["lang"]]["rejected_msg"].format(code=target["orderCode"], admin=ADMIN_USERNAME),
                )
            except Exception:
                pass
        await cb.answer("❌ Rad etildi")
        await cb.message.answer(f"❌ #{target['orderCode']} rad etildi.")

    elif action == "stage" and len(parts) >= 4:
        new_st = max(1, min(5, int(parts[3])))
        new_status = "paid" if new_st == 5 else target["status"]
        await update_order_in_supabase(target, new_status=new_status, new_stage=new_st)
        set_notified_state(str(target["id"]), new_st, new_status, 1)
        for u in get_users_for_order(target):
            try:
                await bot.send_message(
                    u["chat_id"],
                    format_order_card(target, u["lang"], heading=TXT[u["lang"]]["status_updated"]),
                )
            except Exception:
                pass
        await cb.answer(f"✈️ Bosqich {new_st}/5 ga o‘tkazildi!")
        await cb.message.answer(f"✈️ #{target['orderCode']} -> {new_st}/5 bosqichga o‘tkazildi va mijozga xabar yuborildi.")


# ---------------- Fallback Text: Order Code Lookup or Gemini AI ----------------
@router.message(F.text)
async def handle_text(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    cid = message.chat.id
    u = get_user(cid)

    # Direct order code lookup (e.g. "7S-1234" or "7S1234")
    code_match = re.search(r"7S[-_\s]?(\d{3,6})", text.upper())
    if code_match:
        clean_code = "7S" + code_match.group(1)
        link_order_code(cid, clean_code)
        all_orders = await fetch_orders()
        for o in all_orders:
            if re.sub(r"[^A-Za-z0-9]", "", o["orderCode"]).upper() == clean_code:
                await update_order_in_supabase(o, customer_chat_id=str(cid))
                await message.answer(
                    format_order_card(o, u["lang"], heading=TXT[u["lang"]]["order_linked"].format(code=o["orderCode"])),
                    reply_markup=main_menu_keyboard(u["lang"]),
                )
                return

    # Otherwise answer with Gemini AI (reading real catalog + customer's own orders)
    all_orders, catalog = await asyncio.gather(fetch_orders(), fetch_products_for_ai())
    mine = user_orders_filter(all_orders, u)
    reply = await ask_gemini(text, u["lang"], mine, catalog)
    await message.answer(reply, reply_markup=main_menu_keyboard(u["lang"]))


# ---------------- Background Stage Watcher & Gentle Payment Reminder ----------------
async def order_watcher_loop(bot: Bot) -> None:
    await asyncio.sleep(5)
    while True:
        try:
            all_orders = await fetch_orders()
            now_utc = dt.datetime.now(dt.timezone.utc)
            for o in all_orders:
                oid = str(o["id"])
                last_stage, last_status, rem_sent = get_notified_state(oid)
                cur_stage = int(o.get("cargoStage") or 1)
                cur_status = str(o.get("status") or "pending")

                # First time seeing this order: record baseline without spamming
                if last_stage == 0 and last_status == "":
                    set_notified_state(oid, cur_stage, cur_status, 0)
                    continue

                if cur_stage != last_stage or cur_status != last_status:
                    set_notified_state(oid, cur_stage, cur_status, rem_sent)
                    for u in get_users_for_order(o):
                        try:
                            if cur_status == "rejected":
                                await bot.send_message(
                                    u["chat_id"],
                                    TXT[u["lang"]]["rejected_msg"].format(code=o["orderCode"], admin=ADMIN_USERNAME),
                                )
                            else:
                                await bot.send_message(
                                    u["chat_id"],
                                    format_order_card(o, u["lang"], heading=TXT[u["lang"]]["status_updated"]),
                                )
                        except Exception:
                            pass

                # One gentle payment reminder after REMINDER_HOURS if still pending/unpaid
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
                                    )
                                except Exception:
                                    pass
                    except Exception:
                        pass
        except Exception as exc:
            log.warning("Watcher loop error: %s", exc)
        await asyncio.sleep(35)


async def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN environment variable is required!")
    init_db()
    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    await bot.delete_webhook(drop_pending_updates=False)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)
    asyncio.create_task(order_watcher_loop(bot))
    log.info("7STAR Atelier Telegram Bot started!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())