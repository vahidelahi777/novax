# 📱 Novax Notification System

## ✅ Implemented Features

### 1. **Trading Session Alerts** 🌍
**Location:** `novax/notifications/sessions.py`

**What it does:**
- Sends notification when each trading session opens
- Sessions: Asia (00:00 UTC), London (08:00 UTC), New York (13:00 UTC)
- Includes current prices for all symbols
- Shows market bias (Bullish/Bearish/Neutral)

**Example:**
```
🌏 ASIA SESSION OPENED

Current Prices:
  💰 XAU/USD: 4213.32

Market Bias: ⚖️ NEUTRAL

Strategy Active:
• Multi-timeframe analysis (1h/15m/5m/1m)
• Order Block detection
• Supply/Demand zones monitoring

Ready to catch opportunities! 🎯
```

---

### 2. **Order Block Reports** 📊
**Location:** `novax/notifications/reporter.py`

**What it does:**
- **Daily Report:** Every day at 00:30 UTC
- **Weekly Report:** Every Monday at 01:00 UTC (market open)
- Shows top 5 Supply zones (resistance)
- Shows top 5 Demand zones (support)
- Includes distance in pips, freshness, and timeframe

**Example:**
```
📊 DAILY ORDER BLOCK REPORT

Symbol: XAU/USD
Current Price: 💰 4213.32

🔴 SUPPLY ZONES (Resistance):
1. ✨ 4211.17 - 4215.38
   Distance: -420 pips | [5 Minutes]

2. 🔄 4214.23 - 4218.45
   Distance: +302 pips | [15 Minutes]

🟢 DEMAND ZONES (Support):
1. ✨ 4210.85 - 4215.06
   Distance: -36 pips | [5 Minutes]

2. 🔄 4207.75 - 4211.96
   Distance: -346 pips | [5 Minutes]

Total Zones: 30 Supply | 27 Demand

💡 Trading Plan:
• Watch for price reaction at these zones
• Look for rejection/bounce patterns
• Confirm with multi-timeframe analysis
```

---

### 3. **Price Change Alerts** 💹
**Location:** `novax/notifications/price_monitor.py`

**What it does:**
- Monitors price every 30 seconds
- Sends alert when price changes ≥ 0.5%
- Cooldown: 15 minutes between alerts (no spam)
- Shows direction (bullish/bearish), pips, and percentage

**Example:**
```
🟢 PRICE ALERT - XAU/USD

📈 BULLISH MOVE

Previous: 4210.50
Current: 4225.75
Change: +0.36% (+152 pips)
Timeframe: 5min

⚠️ Significant price movement detected!
Check charts for potential opportunities.
```

---

### 4. **Buy/Sell Signal Alerts** 🎯
**Location:** `novax/notifications/telegram.py` (already exists)

**What it does:**
- Real-time signal notifications
- Includes entry, stop loss, take profits
- Shows confidence score and R:R ratio
- HTF/LTF trend alignment

**Example:**
```
🟢 NEW TRADING SIGNAL 🟢

Symbol: XAU/USD
Side: BUY
Entry: 4210.85
Stop Loss: 4206.64

Take Profits:
  TP1: 4219.27
  TP2: 4223.48
  TP3: 4231.90

Risk: 42.1 pips
R:R Ratio: 2.50
Confidence: 75.0%

HTF Trend: BULLISH
Timeframes: 1h / 5min

Signal ID: abc123...
```

---

## 🔄 Loop Schedule

| Loop | Frequency | Purpose |
|------|-----------|---------|
| Session Notifications | Every 1 minute | Check for session start times |
| Order Block Reports | Every 5 minutes | Check if it's time for daily/weekly report |
| Price Change Monitor | Every 30 seconds | Detect significant price moves |
| Price Updates | Every 4 hours | Send periodic price summaries |
| Signal Generation | Every 5 minutes | Look for trading opportunities |

---

## ⏰ Notification Schedule

### Daily:
- **00:00 UTC** - Asia Session Start
- **00:30 UTC** - Daily Order Block Report
- **08:00 UTC** - London Session Start
- **13:00 UTC** - New York Session Start

### Weekly:
- **Monday 01:00 UTC** - Weekly Order Block Report

### Real-time:
- Signal generation (when conditions met)
- Price change alerts (≥0.5% move with 15min cooldown)

---

## 🎯 How It Works

1. **System starts** → Sends session start with current prices
2. **Every 30 seconds** → Check for significant price moves (≥0.5%)
3. **Every 1 minute** → Check if trading session is starting
4. **Every 5 minutes** → Check for signals + check if report time
5. **00:30 UTC daily** → Send Order Block report
6. **Monday 01:00 UTC** → Send weekly Order Block report
7. **Real-time** → Send signal alerts when generated

---

## 🔧 Configuration

All managed in `novax/monitoring/runner.py`:

```python
# Price change threshold
self.price_monitor = PriceChangeMonitor(
    self.notifier, 
    min_change_pct=0.5  # 0.5% minimum change
)

# Session times (UTC)
SESSIONS = {
    "Asia": time(0, 0),      # 00:00 UTC
    "London": time(8, 0),    # 08:00 UTC
    "New York": time(13, 0)  # 13:00 UTC
}

# Report times
Daily Report: 00:30 UTC
Weekly Report: Monday 01:00 UTC
```

---

## 📝 Notes

- All notifications respect Telegram rate limits
- Price change alerts have 15-minute cooldown to avoid spam
- Order Block detection uses simple swing-based algorithm
- Works on ranging markets (unlike strict SMC OB detection)
- Session alerts sent once per day per session
- Reports sent once per period (daily/weekly)

---

## 🚀 Next Steps

To test:
1. Configure Telegram bot token and chat ID in `.env`
2. Rebuild and restart Docker container
3. Check logs for notification loop startup
4. Wait for notifications at scheduled times

To customize:
- Change `min_change_pct` in `price_monitor` for different sensitivity
- Adjust session times in `TradingSessionManager.SESSIONS`
- Modify report times in `OrderBlockReporter`
- Change cooldown period in `PriceChangeMonitor.min_alert_interval`
