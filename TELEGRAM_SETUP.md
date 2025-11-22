# 🤖 راهنمای کامل تنظیم ربات تلگرام

## ✅ ربات شما آماده است!

**نام ربات:** @NovaxPulseBot  
**توکن ربات:** `8248150554:AAEzQbzlX1aTqDhfzknTU_pfaTuE7uWVm74`  
**کانال شما:** https://t.me/+_NsFZaWFBXdkM2U0

---

## 🔧 مراحل نهایی راه‌اندازی

### مرحله 1: اضافه کردن ربات به کانال

1. به کانال تلگرام خود بروید
2. روی نام کانال کلیک کنید
3. گزینه **"Administrators"** یا **"مدیران"** را انتخاب کنید
4. روی **"Add Admin"** یا **"افزودن مدیر"** کلیک کنید
5. جستجو کنید: `@NovaxPulseBot`
6. ربات را انتخاب و به عنوان **Admin** اضافه کنید
7. دسترسی‌های لازم:
   - ✅ Post Messages (ارسال پیام)
   - ❌ بقیه دسترسی‌ها اختیاری هستند

### مرحله 2: ارسال یک پیام تست

1. در کانال خود یک پیام بفرستید (هر چیزی، مثلاً "test")
2. این کار باعث میشه که ربات به کانال متصل بشه

### مرحله 3: پیدا کردن Chat ID کانال

```bash
# اجرای اسکریپت
python3 get_chat_id.py
```

یا از طریق مرورگر:

```
https://api.telegram.org/bot8248150554:AAEzQbzlX1aTqDhfzknTU_pfaTuE7uWVm74/getUpdates
```

Chat ID کانال یک **عدد منفی** بزرگ خواهد بود، مثل:
```
-1002509813536
```

### مرحله 4: به‌روزرسانی فایل .env

```bash
nano .env
```

Chat ID را تغییر دهید:

```bash
TELEGRAM_CHAT_ID=-1002509813536  # جایگزین با Chat ID واقعی کانال
```

### مرحله 5: راه‌اندازی مجدد ربات

```bash
# اگر Docker استفاده می‌کنید:
docker-compose up --build -d
docker-compose logs -f

# اگر بدون Docker:
python -m app.main
```

---

## 📊 بررسی عملکرد

ربات اکنون باید:

1. ✅ پیام خوشامدگویی ارسال کند
2. ✅ هر 15 دقیقه تحلیل انجام دهد
3. ✅ سیگنال‌های معاملاتی ارسال کند

### نمونه پیام خوشامدگویی:

```
🤖 Novax Trading Bot Started

📊 Symbols: BTC/USD, ETH/USD, AAPL, TSLA, GOOGL
⏰ Interval: 15min
🔄 Analysis every: 15 minutes
🎯 Indicators: EMA50, SR Boxes, VP Right, ATR, SL%, Sentiment

Bot is now monitoring the markets...
```

---

## 🐛 عیب‌یابی

### خطا: "Chat not found"

❌ **علت:** Chat ID اشتباه است یا ربات Admin کانال نیست

✅ **راه‌حل:**
1. مطمئن شوید ربات Admin کانال است
2. Chat ID را دوباره بررسی کنید
3. یک پیام در کانال ارسال کنید
4. `get_chat_id.py` را اجرا کنید

### خطا: "Unauthorized"

❌ **علت:** توکن ربات اشتباه است

✅ **راه‌حل:**
1. توکن را از @BotFather دوباره دریافت کنید
2. مطمئن شوید فاصله اضافی در `.env` نیست

### خطا: "volume not found" (برای Crypto)

✅ **راه‌حل:** این خطا در نسخه جدید برطرف شده است.  
ربات اکنون برای ارزهای دیجیتال که volume ندارند، مقدار dummy استفاده می‌کند.

---

## 🎯 تست سریع

### تست 1: اتصال ربات

```bash
curl "https://api.telegram.org/bot8248150554:AAEzQbzlX1aTqDhfzknTU_pfaTuE7uWVm74/getMe"
```

باید ببینید:
```json
{
  "ok": true,
  "result": {
    "username": "NovaxPulseBot",
    ...
  }
}
```

### تست 2: ارسال پیام تست

```bash
# جایگزین CHAT_ID با Chat ID واقعی کانال
curl -X POST "https://api.telegram.org/bot8248150554:AAEzQbzlX1aTqDhfzknTU_pfaTuE7uWVm74/sendMessage" \
  -d "chat_id=CHAT_ID" \
  -d "text=🤖 Test message from Novax Bot"
```

---

## 📈 تنظیمات پیشنهادی

در فایل `.env`:

```bash
# سیمبل‌های پیشنهادی برای شروع
SYMBOLS=AAPL,TSLA,GOOGL,MSFT

# فاصله تحلیل (دقیقه)
ANALYSIS_INTERVAL=15

# بازه زمانی کندل‌ها
TIME_INTERVAL=15min

# حداقل اطمینان برای ارسال سیگنال
MIN_CONFIDENCE=MODERATE
```

### چرا BTC/USD و ETH/USD را حذف کردیم؟

🔴 **مشکل:** TwelveData برای crypto pairs در free plan، داده volume ندارد.

✅ **راه‌حل:**
- از سهام استفاده کنید (AAPL, TSLA, GOOGL, MSFT, NVDA, etc.)
- یا اکانت پولی TwelveData بگیرید

---

## 🚀 اجرای نهایی

```bash
# 1. تنظیم Chat ID
nano .env

# 2. راه‌اندازی
docker-compose up --build -d

# 3. مشاهده لاگ‌ها
docker-compose logs -f

# 4. بررسی کانال تلگرام
# باید پیام خوشامدگویی را ببینید!
```

---

## 📞 پشتیبانی

اگر مشکلی دارید:

1. لاگ‌های Docker را چک کنید: `docker-compose logs`
2. اسکریپت تست را اجرا کنید: `python test_bot.py`
3. به کانال تلگرام مراجعه کنید: https://t.me/+_NsFZaWFBXdkM2U0

---

**موفق باشید! 🎉**
