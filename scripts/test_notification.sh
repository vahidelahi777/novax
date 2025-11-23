#!/bin/bash
# Test deployment notification

echo "Testing Telegram deployment notification..."

BOT_TOKEN="8248150554:AAEzQbzlX1aTqDhfzknTU_pfaTuE7uWVm74"
CHAT_ID="-1003467751115"

MESSAGE="🧪 *Test Deployment Notification*

✅ Server: $(hostname)
📅 Time: $(date '+%Y-%m-%d %H:%M:%S')
🔄 Git Commit: $(git rev-parse --short HEAD 2>/dev/null || echo 'N/A')

This is a test deployment notification.
If you see this, deployment notifications are working! ✓"

curl -s -X POST "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" \
  -H "Content-Type: application/json" \
  -d "{\"chat_id\": \"${CHAT_ID}\", \"text\": \"${MESSAGE}\", \"parse_mode\": \"Markdown\"}"

echo ""
echo "✅ Notification sent! Check your Telegram channel."
