#!/usr/bin/env python3
"""
Get Telegram Channel Chat ID
Run this after adding the bot to your channel as admin
"""

import requests
import json

BOT_TOKEN = "8248150554:AAEzQbzlX1aTqDhfzknTU_pfaTuE7uWVm74"

print("=" * 60)
print("🔍 Finding Telegram Channel Chat ID")
print("=" * 60)
print()

print("📋 Instructions:")
print("1. Add @NovaxPulseBot to your channel")
print("2. Make it an admin")
print("3. Send a message in the channel")
print("4. Run this script")
print()
print("-" * 60)
print()

# Get updates
url = f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates"
response = requests.get(url)
data = response.json()

if not data.get('ok'):
    print("❌ Error getting updates")
    print(json.dumps(data, indent=2))
    exit(1)

if not data.get('result'):
    print("⚠️  No updates found!")
    print()
    print("Please:")
    print("1. Make sure the bot is added to your channel as admin")
    print("2. Send a test message in the channel")
    print("3. Run this script again")
    exit(0)

print("✅ Found updates!")
print()

channels = []
for update in data['result']:
    # Check for channel posts
    if 'channel_post' in update:
        chat = update['channel_post']['chat']
        chat_id = chat['id']
        chat_title = chat.get('title', 'Unknown')
        
        channels.append({
            'id': chat_id,
            'title': chat_title,
            'type': chat.get('type', 'unknown')
        })
        
    # Check for messages
    elif 'message' in update:
        chat = update['message']['chat']
        chat_id = chat['id']
        chat_title = chat.get('title') or chat.get('first_name', 'Unknown')
        
        channels.append({
            'id': chat_id,
            'title': chat_title,
            'type': chat.get('type', 'unknown')
        })

if channels:
    print("📱 Found chats:")
    print()
    
    seen_ids = set()
    for channel in channels:
        if channel['id'] not in seen_ids:
            print(f"  • {channel['title']}")
            print(f"    Chat ID: {channel['id']}")
            print(f"    Type: {channel['type']}")
            print()
            seen_ids.add(channel['id'])
    
    # Find channel (negative ID with many digits)
    channel_ids = [c for c in channels if c['id'] < 0 and abs(c['id']) > 1000000000]
    
    if channel_ids:
        recommended = channel_ids[0]
        print("-" * 60)
        print("✅ Recommended Chat ID for .env:")
        print()
        print(f"TELEGRAM_CHAT_ID={recommended['id']}")
        print()
        print(f"This is your channel: {recommended['title']}")
else:
    print("⚠️  No chats found in updates")

print()
print("=" * 60)
