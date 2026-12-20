# 7STAR Atelier Telegram Bot — Ishga tushirish qo‘llanmasi

Bu bot **Moliya AI** (`@sekretar01bot`) kabi **Railway** da 24/7 ishlaydi va to‘g‘ridan-to‘g‘ri **7STAR Atelier** saytingizning **Supabase** bazasiga ulanadi.

## Imkoniyatlari
1. **3 til:** O‘zbekcha, Ruscha, Inglizcha (`/start` yoki menyudan istalgan vaqtda almashtiriladi).
2. **Mijozni 3 xil usulda tanish (ikki xil raqam muammosini hal qiladi):**
   - `📲 Telegram raqamimni yuborish` (1 bosishda)
   - `✍️ Boshqa raqam kiritish` (saytda zakaz bergan raqamini qo‘lda yozadi)
   - Saytdan `?start=order_7S1234` havolasi orqali yoki **Mini App** (`🛍 7STAR Do‘konni ochish`) ichidan zakaz berganda avtomatik bog‘lanadi.
3. **«Mening buyurtmalarim»:** Har bir zakaz uchun sana, kiyimlar (rangi, o‘lchami, narxi), jami summa va 5 bosqichli **Avia-Kargo progress-bar** (`[███░░] 60%`).
4. **Avtomatik status xabarlari:** Siz `7staratelierr.uz` Admin panelidan (yoki bot ichidagi `/admin` dan) bosqichni o‘zgartirsangiz, bot mijozga 35 soniya ichida chiroyli xabar yuboradi.
5. **To‘lov va chek qabul qilish:** Mijoz botga chek rasmini yuboradi, bot sizga **`✅ Tasdiqlash`** va **`❌ Rad etish`** tugmalari bilan uzatadi. Tasdiqlashingiz bilan Supabase ham, mijoz ham darhol yangilanadi.
6. **Gemini AI Stilist & Yordamchi:** Haqiqiy **Supabase katalogingiz** va mijozning o‘z buyurtmalari asosida 24/7 javob beradi.

## Railway’ga joylash (5 daqiqa)
1. Arxivni kompyuteringizga ochib, yangi **GitHub** repository’ga yuklang (yoki Railway’da **Empty Project** → GitHub repo ulang).
2. Railway’da **Variables** bo‘limiga kirib, `.env.example` dagi barcha qiymatlarni kiriting:
   - `BOT_TOKEN`
   - `SUPABASE_URL`
   - `SUPABASE_ANON_KEY`
   - `ADMIN_IDS` (`1184007742,7428475274`)
   - `WEBAPP_URL` (`https://7staratelierr.uz`)
   - `CARD_NUMBER` va `CARD_HOLDER`
   - `GEMINI_API_KEY` (ixtiyoriy — AI Stilist uchun)
3. Deploy tugagach, **@BotFather** da `/setmenubutton` orqali **Mini App** havolasini `https://7staratelierr.uz` ga ulab qo‘ying.
4. Tayyor! Bot 24/7 ishlaydi.

## Admin komandalari (faqat `ADMIN_IDS` uchun)
- `/admin` — oxirgi 5 ta buyurtma va 1 bosishda bosqichni o‘zgartirish / tasdiqlash / rad etish tugmalari.
- `/stat` — jami, kutilayotgan, tasdiqlangan buyurtmalar va tushum statistikasi.
