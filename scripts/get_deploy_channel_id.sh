#!/bin/bash
# Get Chat ID for Telegram Channel

BOT_TOKEN="8248150554:AAEzQbzlX1aTqDhfzknTU_pfaTuE7uWVm74"

echo "🔍 Getting chat ID for deployment channel..."
echo ""
echo "Steps:"
echo "1. Make sure bot is admin in channel: https://t.me/+-Pe-4q-lfqs3ZDA0"
echo "2. Send any message to the channel"
echo "3. Run this script"
echo ""

# Get updates
RESPONSE=$(curl -s "https://api.telegram.org/bot${BOT_TOKEN}/getUpdates")

echo "Recent updates:"
echo "$RESPONSE" | python3 -m json.tool | grep -A 5 "chat"

echo ""
echo "Look for the chat ID (negative number starting with -100...)"
echo ""
echo "Full response:"
echo "$RESPONSE" | python3 -m json.tool
