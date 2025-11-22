#!/bin/bash

# Script to send test message to Telegram channel
# Usage: ./send_test.sh CHAT_ID

if [ -z "$1" ]; then
  echo "❌ Usage: ./send_test.sh CHAT_ID"
  echo ""
  echo "Example: ./send_test.sh -1002509813536"
  echo ""
  echo "📝 To find your Chat ID:"
  echo "1. Add @NovaxPulseBot to your channel as admin"
  echo "2. Send a test message in the channel"
  echo "3. Visit: https://api.telegram.org/bot8248150554:AAEzQbzlX1aTqDhfzknTU_pfaTuE7uWVm74/getUpdates"
  echo "4. Look for 'chat' -> 'id' (negative number)"
  exit 1
fi

CHAT_ID=$1
BOT_TOKEN="8248150554:AAEzQbzlX1aTqDhfzknTU_pfaTuE7uWVm74"

echo "📤 Sending test message to Chat ID: $CHAT_ID"
echo ""

MESSAGE="🤖 *Novax Bot Test*

✅ ربات با موفقیت به کانال متصل شد!

📊 بات آماده ارسال سیگنال است.

⏰ زمان: $(date '+%Y-%m-%d %H:%M:%S')

🔍 وضعیت:
   • Bot: @NovaxPulseBot
   • Symbols: XAU/USD, BTC/USD
   • Interval: 30 minutes
   • Indicators: ✅ Active

🎯 بات در حال نظارت بر بازارها است..."

RESPONSE=$(curl -s -X POST "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" \
  -d "chat_id=${CHAT_ID}" \
  -d "parse_mode=Markdown" \
  -d "text=${MESSAGE}")

echo "$RESPONSE" | python3 -m json.tool 2>/dev/null || echo "$RESPONSE"

if echo "$RESPONSE" | grep -q '"ok":true'; then
  echo ""
  echo "✅ پیام با موفقیت ارسال شد!"
  echo ""
  echo "📝 برای تنظیم دائمی، Chat ID را در .env تنظیم کنید:"
  echo "   TELEGRAM_CHAT_ID=${CHAT_ID}"
  echo ""
  echo "   سپس بات را restart کنید:"
  echo "   docker-compose restart"
else
  echo ""
  echo "❌ خطا در ارسال پیام!"
  echo ""
  echo "🔍 بررسی کنید:"
  echo "   1. ربات به کانال به عنوان Admin اضافه شده؟"
  echo "   2. Chat ID صحیح است؟"
  echo "   3. دسترسی 'Post Messages' فعال است؟"
fi
