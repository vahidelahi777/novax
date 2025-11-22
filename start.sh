#!/bin/bash

# Novax Trading Bot - Quick Start Script
# This script helps you set up and run the bot quickly

set -e

echo "============================================"
echo "🚀 Novax Trading Bot v6.0 - Quick Start"
echo "============================================"
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if .env exists
if [ ! -f .env ]; then
    echo -e "${YELLOW}⚠️  .env file not found. Creating from .env.example...${NC}"
    cp .env.example .env
    echo -e "${GREEN}✅ .env file created. Please edit it with your credentials.${NC}"
    echo ""
    echo "Required settings:"
    echo "  1. TELEGRAM_BOT_TOKEN - Get from @BotFather"
    echo "  2. TELEGRAM_CHAT_ID - Your chat or channel ID"
    echo ""
    read -p "Do you want to edit .env now? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        ${EDITOR:-nano} .env
    else
        echo -e "${RED}❌ Please edit .env file before running the bot${NC}"
        exit 1
    fi
fi

# Create necessary directories
echo "📁 Creating directories..."
mkdir -p data logs models

# Check Docker
if ! command -v docker &> /dev/null; then
    echo -e "${RED}❌ Docker is not installed${NC}"
    echo "Please install Docker: https://docs.docker.com/get-docker/"
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo -e "${RED}❌ Docker Compose is not installed${NC}"
    echo "Please install Docker Compose: https://docs.docker.com/compose/install/"
    exit 1
fi

echo -e "${GREEN}✅ Docker is installed${NC}"

# Ask user what to do
echo ""
echo "What would you like to do?"
echo "  1) Build and run the bot (Docker)"
echo "  2) Run the bot (Docker)"
echo "  3) Stop the bot"
echo "  4) View logs"
echo "  5) Run locally (without Docker)"
echo "  6) Test configuration"
echo ""
read -p "Enter your choice (1-6): " choice

case $choice in
    1)
        echo "🔨 Building Docker image..."
        docker-compose build
        echo ""
        echo "🚀 Starting bot..."
        docker-compose up -d
        echo ""
        echo -e "${GREEN}✅ Bot is running!${NC}"
        echo ""
        echo "View logs with: docker-compose logs -f"
        echo "Stop bot with: docker-compose down"
        ;;
    2)
        echo "🚀 Starting bot..."
        docker-compose up -d
        echo ""
        echo -e "${GREEN}✅ Bot is running!${NC}"
        echo ""
        echo "View logs with: docker-compose logs -f"
        ;;
    3)
        echo "🛑 Stopping bot..."
        docker-compose down
        echo -e "${GREEN}✅ Bot stopped${NC}"
        ;;
    4)
        echo "📋 Showing logs (Ctrl+C to exit)..."
        docker-compose logs -f
        ;;
    5)
        echo "🐍 Running locally..."
        
        # Check Python
        if ! command -v python3 &> /dev/null; then
            echo -e "${RED}❌ Python 3 is not installed${NC}"
            exit 1
        fi
        
        # Create virtual environment if not exists
        if [ ! -d "venv" ]; then
            echo "📦 Creating virtual environment..."
            python3 -m venv venv
        fi
        
        # Activate virtual environment
        source venv/bin/activate
        
        # Install dependencies
        echo "📦 Installing dependencies..."
        pip install -r requirements.txt
        
        # Run bot
        echo "🚀 Starting bot..."
        python -m app.main
        ;;
    6)
        echo "🧪 Testing configuration..."
        
        # Check if required env vars are set
        source .env 2>/dev/null || true
        
        if [ -z "$TELEGRAM_BOT_TOKEN" ] || [ "$TELEGRAM_BOT_TOKEN" = "your_telegram_bot_token_here" ]; then
            echo -e "${RED}❌ TELEGRAM_BOT_TOKEN not configured${NC}"
            exit 1
        fi
        
        if [ -z "$TELEGRAM_CHAT_ID" ] || [ "$TELEGRAM_CHAT_ID" = "your_chat_id_here" ]; then
            echo -e "${RED}❌ TELEGRAM_CHAT_ID not configured${NC}"
            exit 1
        fi
        
        if [ -z "$TWELVE_DATA_API_KEY" ]; then
            echo -e "${RED}❌ TWELVE_DATA_API_KEY not configured${NC}"
            exit 1
        fi
        
        echo -e "${GREEN}✅ Configuration looks good!${NC}"
        echo ""
        echo "Configuration Summary:"
        echo "  • Bot Token: ${TELEGRAM_BOT_TOKEN:0:10}..."
        echo "  • Chat ID: $TELEGRAM_CHAT_ID"
        echo "  • API Key: ${TWELVE_DATA_API_KEY:0:10}..."
        echo "  • Mode: ${BOT_MODE:-continuous}"
        echo "  • Interval: ${ANALYSIS_INTERVAL:-15} minutes"
        ;;
    *)
        echo -e "${RED}❌ Invalid choice${NC}"
        exit 1
        ;;
esac

echo ""
echo "============================================"
echo "For more information, see README.md"
echo "Telegram Channel: https://t.me/+_NsFZaWFBXdkM2U0"
echo "============================================"
