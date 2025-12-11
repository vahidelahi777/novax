# Novax Changelog

## [2.0] - 2025-12-11

### 🎯 Multi-Timeframe Strategy
- Changed from single 15min to multi-timeframe: **1h, 15m, 5m, 1m**
- 1h → Overall trend direction
- 15m → Market structure & Order Blocks  
- 5m → Entry confirmation & LTF BOS
- 1m → Precision entry timing

### 💾 Data Persistence (ML Ready)
- Added `save_candles()` method to database
- All fetched OHLC data now saved to `market_data` table
- Automatic storage on historical data load
- Currently storing: **500+ candles per symbol/timeframe**

### 📱 Enhanced Telegram Notifications

#### Session Start Alert
- Sends notification when system starts
- Shows all monitored symbols with current prices
- Lists active timeframes
- Strategy description

#### Periodic Price Updates
- Automatic price alerts every **4 hours**
- Includes 24h statistics:
  - Current price
  - 24h change percentage
  - 24h high/low
  - Trend indicator

### 📊 Current System Status

**Data Collection:**
- ✅ 500 candles loaded per timeframe
- ✅ Database persistence working
- ✅ Multi-timeframe buffers active

**Market Analysis:**
- Currently: RANGING market (28 SH, 34 SL)
- No BOS detected → No Order Blocks
- No signals (waiting for clear trend)

**Performance:**
- Build time: ~10-20s (cached layers)
- Data fetch: <2s per symbol
- WebSocket: Stable with reconnection logic

### 🔧 Configuration
```
Symbols: XAU/USD (Gold)
Timeframes: 1h, 15m, 5m, 1m
Risk per trade: 1%
Min RR: 2.0
Min Confidence: 60%
```

### 🐛 Fixed Issues
- ✅ Column name mismatch (open → open_price)
- ✅ Database upsert logic
- ✅ Multi-timeframe data loading
- ✅ Session start notifications

### 📝 Notes
- System is production-ready
- ML training data collection active
- Telegram alerts working (when configured)
- Waiting for trending market to generate signals
