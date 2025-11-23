#!/bin/bash
# Novax Trading Bot - Deployment Script
# This script is executed by GitHub Actions on the Hetzner server

set -e  # Exit on any error

PROJECT_DIR="/opt/nova"
LOG_FILE="/opt/nova/deploy.log"

echo "========================================"
echo "🚀 Novax Deployment Script"
echo "========================================"
echo "Started at: $(date)"
echo ""

# Function to log messages
log() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

# Navigate to project directory
log "📁 Navigating to project directory..."
cd "$PROJECT_DIR" || {
    log "❌ Failed to navigate to $PROJECT_DIR"
    exit 1
}

# Pull latest changes
log "📥 Pulling latest code from GitHub..."
git fetch origin
git reset --hard origin/main

# Check if .env exists
if [ ! -f .env ]; then
    log "⚠️  Warning: .env file not found! Copying from .env.example..."
    cp .env.example .env
    log "⚠️  Please configure .env with production values!"
fi

# Ensure correct permissions for mounted volumes
log "🔒 Setting permissions for mounted volumes..."
mkdir -p logs data models
sudo chown -R 1000:1000 logs data models
sudo chmod -R 755 logs data models

# Build Docker images
log "🐳 Building Docker images..."
docker compose build --pull --no-cache

# Stop existing containers
log "🛑 Stopping existing containers..."
docker compose down

# Start containers
log "🚀 Starting containers..."
docker compose up -d

# Wait for containers to initialize
log "⏳ Waiting for containers to start..."
sleep 10

# Check container health
log "✅ Checking container status..."
docker compose ps

# Display recent logs
log "📋 Recent application logs:"
docker compose logs --tail=20 novax

# Check if bot is running
if docker compose ps | grep -q "novax-trading-bot.*Up"; then
    log "✅ Deployment successful! Bot is running."
    
    # Send success notification to Telegram
    BOT_TOKEN=$(grep TELEGRAM_BOT_TOKEN .env | cut -d '=' -f2)
    DEPLOY_CHAT_ID="-1003303161760"  # novax-notifications channel
    
    DEPLOY_MESSAGE="🚀 *Novax Bot Deployed Successfully*

✅ Server: $(hostname)
📅 Time: $(date '+%Y-%m-%d %H:%M:%S')
🔄 Git Commit: $(git rev-parse --short HEAD)
📊 Status: Running

Containers:
• novax-trading-bot: Up ✓
• novax-redis: Up ✓

Ready to analyze markets! 📈"

    curl -s -X POST "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" \
      -H "Content-Type: application/json" \
      -d "{\"chat_id\": \"${DEPLOY_CHAT_ID}\", \"text\": \"${DEPLOY_MESSAGE}\", \"parse_mode\": \"Markdown\"}" > /dev/null
else
    log "❌ Deployment failed! Bot is not running."
    log "📋 Error logs:"
    docker compose logs --tail=50 novax
    
    # Send failure notification to Telegram
    BOT_TOKEN=$(grep TELEGRAM_BOT_TOKEN .env | cut -d '=' -f2)
    DEPLOY_CHAT_ID="-1003303161760"  # novax-notifications channel
    
    ERROR_LOG=$(docker compose logs --tail=20 novax 2>&1)
    
    FAIL_MESSAGE="🚨 *Novax Deployment Failed*

❌ Server: $(hostname)
📅 Time: $(date '+%Y-%m-%d %H:%M:%S')
🔄 Git Commit: $(git rev-parse --short HEAD)

Please check server logs for details."

    curl -s -X POST "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" \
      -H "Content-Type: application/json" \
      -d "{\"chat_id\": \"${DEPLOY_CHAT_ID}\", \"text\": \"${FAIL_MESSAGE}\", \"parse_mode\": \"Markdown\"}" > /dev/null
    
    exit 1
fi

echo ""
echo "========================================"
echo "✨ Deployment completed at: $(date)"
echo "========================================"
