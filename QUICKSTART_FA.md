# 🚀 راهنمای سریع راه‌اندازی

## مرحله 1: کانفیگ تلگرام

### 1.1 ساخت ربات تلگرام
1. به تلگرام برو و `@BotFather` رو پیدا کن
2. دستور `/newbot` رو بفرست
3. یک اسم برای بات انتخاب کن
4. یک username برای بات انتخاب کن (باید به `bot` ختم بشه)
5. توکن ربات رو کپی کن (مثل: `1234567890:ABCdefGHIjklMNOpqrsTUVwxyz`)

### 1.2 پیدا کردن Chat ID

**برای چت شخصی:**
1. به ربات `@userinfobot` پیام بدید
2. Chat ID شما رو بهتون میده (عدد مثل: `123456789`)

**برای کانال/گروه:**
1. ربات رو به کانال/گروه اضافه کنید
2. ربات رو Admin کنید
3. یک پیام در کانال بفرستید
4. این لینک رو باز کنید:
```
https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getUpdates
```
5. Chat ID کانال رو پیدا کنید (عدد منفی مثل: `-1001234567890`)

## مرحله 2: ویرایش فایل .env

```bash
nano .env
```

حداقل این موارد رو تنظیم کنید:

```bash
TELEGRAM_BOT_TOKEN=1234567890:ABCdefGHIjklMNOpqrsTUVwxyz
TELEGRAM_CHAT_ID=-1001234567890
TWELVE_DATA_API_KEY=d44b267100834b42b5e9f55ed7e70fd3
```

## مرحله 3: اجرای بات

### روش 1: با Docker (توصیه میشه)

```bash
# Build کردن image
docker-compose build

# اجرای بات
docker-compose up -d

# مشاهده لاگ‌ها
docker-compose logs -f

# توقف بات
docker-compose down
```

### روش 2: اجرای مستقیم (بدون Docker)

```bash
# نصب وابستگی‌ها
pip install -r requirements.txt

# تست اتصالات
python test_bot.py

# اجرای بات
python -m app.main
```

### روش 3: با اسکریپت start.sh

```bash
./start.sh
```

و گزینه 1 یا 2 رو انتخاب کنید.

## مرحله 4: تست بات

قبل از اجرای اصلی، اتصالات رو تست کنید:

```bash
python test_bot.py
```

اگر همه تست‌ها OK بودن، بات آماده اجراست! ✅

## سیمبل‌های پیشنهادی برای شروع

در فایل `.env`:

```bash
SYMBOLS=NVDA,SHOP,AMD,XAU/USD,BTC/USD
TIMEFRAME=5min
ANALYSIS_INTERVAL=5
AUTO_ADJUST_INTERVAL=true
TD_DAILY_LIMIT=800
TD_TARGET_UTILIZATION=0.85
ALIGN_TO_BAR=true
SKIP_PRICE_TEST=true
CONCURRENCY=1
REQUEST_DELAY_SECONDS=2
```

## کنترل بات

```bash
# مشاهده لاگ‌ها
docker-compose logs -f novax

# Restart بات
docker-compose restart

# توقف بات
docker-compose down

# پاک کردن همه چیز
docker-compose down -v
```

## مشکلات متداول

### 1. خطای "Unauthorized"
- توکن بات رو دوباره چک کنید
- مطمئن شید فاصله اضافی ندارید

### 2. خطای "Chat not found"
- Chat ID رو دوباره چک کنید
- مطمئن شید بات Admin کانال/گروهه

### 3. خطای "API limit"
- `ANALYSIS_INTERVAL` رو بیشتر کنید (مثلاً 30 دقیقه)
- تعداد سیمبل‌ها رو کم کنید

## ساختار پیام‌های ربات

بات این موارد رو ارسال می‌کنه:

- 🚀 پیام شروع (هنگام start)
- 📊 سیگنال‌های تحلیل (BUY/SELL)
- 🎯 سطوح Support/Resistance
- 💰 قیمت فعلی و اندیکاتورها
- 🛑 Stop Loss و Take Profit
- 📈 Sentiment بازار

## پشتیبانی

کانال تلگرام: https://t.me/+_NsFZaWFBXdkM2U0

موفق باشید! 🚀
