# 🚀 Novax Trading Bot v6.0

<div dir="rtl">

## 📊 بات تحلیل تکنیکال حرفه‌ای

بات نواکس یک سیستم تحلیل تکنیکال پیشرفته است که قیمت‌ها را از TwelveData دریافت کرده، با استفاده از اندیکاتورهای مختلف تحلیل می‌کند و سیگنال‌های خرید/فروش را به کانال تلگرام شما ارسال می‌کند.

</div>

---

## ✨ Features

### 📈 Technical Indicators
- **EMA50** - Exponential Moving Average (50-period trend indicator)
- **SR Boxes** - Support & Resistance levels identification
- **VP Right** - Volume Profile analysis
- **ATR** - Average True Range for volatility measurement
- **SL%** - Dynamic Stop Loss calculation
- **Entries** - Smart entry point detection
- **Sentiment (v6)** - Advanced market sentiment analysis

### 🎯 Capabilities
- ✅ Real-time price monitoring from TwelveData
- ✅ Multi-symbol analysis (Crypto, Stocks, Forex)
- ✅ Automated signal generation (BUY/SELL)
- ✅ Telegram notifications with detailed analysis
- ✅ Risk management with SL/TP calculation
- ✅ Continuous monitoring or one-time analysis
- ✅ Docker support for easy deployment

---

## 🏗️ Architecture

```
app/
├── __init__.py              # Package initialization
├── config.py                # Configuration management
├── cache.py                 # Redis caching helper
├── market_data.py           # TwelveData API integration
├── indicators.py            # Technical indicators (EMA, ATR, SR, VP, etc.)
├── signal_generator.py      # Signal generation logic
├── telegram_notifier.py     # Telegram bot integration
└── main.py                  # Main application orchestrator
```

---

## 🚀 Quick Start

### 1️⃣ Clone the Repository

```bash
git clone <your-repo-url>
cd novax
```

### 2️⃣ Configure Environment

```bash
cp .env.example .env
nano .env  # Edit with your credentials
```

**Required Configuration:**

```bash
# Telegram Bot Token (from @BotFather)
TELEGRAM_BOT_TOKEN=your_bot_token_here

# Your Telegram Chat ID or Channel
TELEGRAM_CHAT_ID=-1001234567890

# TwelveData API Key
TWELVE_DATA_API_KEY=d44b267100834b42b5e9f55ed7e70fd3
```

### 3️⃣ Run with Docker (Recommended)

```bash
# Build the image
docker-compose build

# Run the bot
docker-compose up -d

# View logs
docker-compose logs -f
```

> ℹ️  The compose stack now launches a Redis cache container (`redis:7-alpine`) alongside the bot. No additional setup is required beyond the default configuration.

### 4️⃣ Run Locally (Alternative)

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Create logs directory
mkdir -p logs

# Run the bot
python -m app.main
```

---

## ⚙️ Configuration

### Symbols to Monitor

Edit in `.env`:

```bash
SYMBOLS=NVDA,SHOP,AMD,XAU/USD,BTC/USD
```

### Analysis Interval

```bash
# Time interval for candlestick data (TwelveData)
TIMEFRAME=5min  # Options: 1min, 5min, 15min, 30min, 1h, 4h, 1day

# How often to run analysis (minutes)
ANALYSIS_INTERVAL=5
```

### Bot Mode

```bash
# continuous: Runs every ANALYSIS_INTERVAL minutes
# once: Runs analysis once and exits
BOT_MODE=continuous
```

### Redis Cache

Market data responses are cached in Redis to reduce TwelveData API usage. Defaults work out of the box when using Docker Compose, but you can customise them in `.env`:

```bash
REDIS_ENABLED=true
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0
# REDIS_PASSWORD=your_password_if_set
```

Set `REDIS_ENABLED=false` if you prefer to disable caching (e.g., during local testing without Redis).

---

## 📱 Telegram Setup

### 1. Create a Bot

1. Open Telegram and search for `@BotFather`
2. Send `/newbot` command
3. Follow instructions and copy the **Bot Token**

### 2. Get Chat ID

**For Private Chat:**
```bash
# Start your bot, then visit:
https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getUpdates
```

**For Channel:**
1. Add bot as admin to your channel
2. Use channel username (with @) or numeric ID
3. Example: `@your_channel` or `-1001234567890`

### 3. Test Connection

```bash
# The bot will send a test message on startup
docker-compose up
```

---

## 📊 Signal Format

The bot sends detailed analysis messages:

```
========================================
🎯 **SIGNAL: BTC/USD**
========================================

💰 **Price:** $43,250.00
📊 **EMA20:** $42,800.00
📊 **EMA50:** $42,000.00
📏 **ATR:** $850.00

────────────────────────────────────────
🎲 **SIGNAL:** 📈 BUY

📍 **Entry:** $43,250.00
🛑 **Stop Loss:** $41,550.00 (-3.93%)
🎯 **Take Profit:** $46,650.00 (+7.86%)
💎 **Risk/Reward:** 1:2

**Reasons:**
  • Price above EMA50
  • Near support level: $43,100.00

────────────────────────────────────────
🟢 **Sentiment:** BULLISH (HIGH)
📈 **Trend:** BULLISH
⚡ **Momentum:** STRONG
📊 **Score:** 7/8

────────────────────────────────────────
🎯 **Support Levels:**
  • $43,100.00
  • $42,500.00
  • $41,800.00

🚧 **Resistance Levels:**
  • $44,200.00
  • $45,500.00
  • $46,800.00

========================================
⏰ 2025-11-22T10:30:00
========================================
```

---

## 🔧 Advanced Configuration

### Custom Indicators

Edit `app/indicators.py` to customize:

```python
# EMA Periods
EMA_PERIOD_SHORT = 20
EMA_PERIOD_LONG = 50

# ATR Settings
ATR_PERIOD = 14
ATR_MULTIPLIER = 2.0

# Support/Resistance
SR_LOOKBACK = 20  # Bars to look back
SR_LEVELS = 5     # Number of levels to identify
```

### Signal Criteria

Edit `app/signal_generator.py`:

```python
def should_send_signal(self, analysis: Dict) -> bool:
    """Customize when to send signals"""
    # Your custom logic here
    pass
```

---

## 📂 Project Structure

```
novax/
├── app/
│   ├── __init__.py
│   ├── config.py              # Environment configuration
│   ├── market_data.py         # TwelveData API client
│   ├── indicators.py          # Technical indicators
│   ├── signal_generator.py    # Signal generation
│   ├── telegram_notifier.py   # Telegram integration
│   └── main.py                # Main application
├── data/                       # Market data cache
├── logs/                       # Application logs
├── models/                     # ML models (future)
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
├── .env.example
└── README.md
```

---

## 🐛 Troubleshooting

### Bot not sending messages

1. Check Telegram token is correct
2. Verify bot is admin in channel
3. Check chat ID format
4. View logs: `docker-compose logs -f`

### API Rate Limits

TwelveData free tier has limits:
- 8 API calls/minute
- 800 API calls/day

Adjust `ANALYSIS_INTERVAL` accordingly.

Production-safe defaults are enabled to help stay under the daily cap:

```bash
# Auto-increase analysis cadence to keep daily requests under TD_DAILY_LIMIT
AUTO_ADJUST_INTERVAL=true
TD_DAILY_LIMIT=800
TD_TARGET_UTILIZATION=0.85

# Align to bar close so analysis runs right after new candles finalize
ALIGN_TO_BAR=true

# Save one API request during startup test
SKIP_PRICE_TEST=true

# Limit parallel analyses to respect minute-level limits
CONCURRENCY=1
REQUEST_DELAY_SECONDS=2
```

### Insufficient Data

If symbols fail to analyze:
```bash
# Increase data points
DATA_POINTS=150

# Use longer interval
TIME_INTERVAL=1h
```

---

## 📝 Logging

View logs in real-time:

```bash
# Docker
docker-compose logs -f

# Local
tail -f logs/trading_bot.log
```

Log levels:
- `DEBUG` - Detailed debugging info
- `INFO` - General information (default)
- `WARNING` - Warning messages
- `ERROR` - Error messages
- `CRITICAL` - Critical errors

---

## 🔐 Security Best Practices

1. **Never commit `.env` file**
   ```bash
   echo ".env" >> .gitignore
   ```

2. **Use environment variables in production**
   ```bash
   export TELEGRAM_BOT_TOKEN="your_token"
   ```

3. **Rotate API keys regularly**

4. **Use Docker secrets for sensitive data**

---

## 🚀 Production Deployment

### Using Docker Swarm

```bash
docker swarm init
docker stack deploy -c docker-compose.yml novax
```

### Using Kubernetes

```bash
kubectl apply -f k8s/deployment.yaml
```

### Resource Limits

In `docker-compose.yml`:
```yaml
deploy:
  resources:
    limits:
      cpus: '1'
      memory: 512M
```

---

## 📈 Performance Tips

1. **Optimize API Calls**
   - Increase `ANALYSIS_INTERVAL` to reduce API usage
   - Monitor fewer symbols

2. **Use Caching**
   - Store historical data locally
   - Reduce redundant API calls

3. **Parallel Analysis**
   - Analyze multiple symbols concurrently (future feature)

---

## 🤝 Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to the branch
5. Create a Pull Request

---

## 📜 License

This project is licensed under the MIT License.

---

## 🆘 Support

For issues and questions:

- Create an issue on GitHub
- Join our Telegram channel: https://t.me/+_NsFZaWFBXdkM2U0

---

## 🔄 Updates

### Version 6.0
- ✅ EMA50 indicator
- ✅ Support/Resistance boxes
- ✅ Volume Profile (VP Right)
- ✅ ATR-based stop loss
- ✅ Entry point detection
- ✅ Advanced sentiment analysis
- ✅ Multi-symbol support
- ✅ Docker containerization

---

<div dir="rtl">

## 📚 راهنمای فارسی

### نصب و راه‌اندازی

1. فایل `.env` را کانفیگ کنید
2. توکن ربات تلگرام را از `@BotFather` دریافت کنید
3. Chat ID خود را پیدا کنید
4. با دستور `docker-compose up -d` ربات را اجرا کنید

### ویژگی‌ها

- دریافت قیمت از TwelveData
- تحلیل با اندیکاتورهای EMA50، SR Boxes، VP Right، ATR
- محاسبه Stop Loss و Take Profit هوشمند
- ارسال سیگنال به تلگرام
- پشتیبانی از ارزهای دیجیتال، سهام و فارکس

### پشتیبانی

برای سوالات به کانال تلگرام مراجعه کنید:
https://t.me/+_NsFZaWFBXdkM2U0

</div>

---

**Made with ❤️ for traders by traders**
