#!/bin/bash
# Test deployment notification

BOT_TOKEN="8248150554:AAEzQbzlX1aTqDhfzknTU_pfaTuE7uWVm74"
DEPLOY_CHAT_ID="-1003303161760"

TEST_MESSAGE="🧪 *Test Deployment Notification*

✅ This is a test message for deployment notifications.

Server: Testing
Time: $(date '+%Y-%m-%d %H:%M:%S')
Status: Test successful

If you see this message, deployment notifications are working! 🎉"

echo "Sending test notification to novax-notifications channel..."

curl -s -X POST "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" \
  -H "Content-Type: application/json" \
  -d "{\"chat_id\": \"${DEPLOY_CHAT_ID}\", \"text\": \"${TEST_MESSAGE}\", \"parse_mode\": \"Markdown\"}"

echo ""
echo "✅ Test notification sent!"
echo "Check your Telegram channel: https://t.me/+-Pe-4q-lfqs3ZDA0"
