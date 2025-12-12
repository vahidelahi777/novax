# API Credit Optimization Guide

## Overview

Novax is optimized to work within the **Twelve Data free tier limit of 800 API credits per day**.

## Key Optimizations

### 1. **WebSocket Priority** (FREE - No Credits)
- All real-time price data comes from WebSocket connection
- Price cache updated automatically via WebSocket
- WebSocket connection is FREE and doesn't count against daily limit

### 2. **Smart Price Fetching**
```python
# Old approach (costs 1 credit per call)
price = data_feed.get_current_price(symbol)

# New approach (uses cached WebSocket data)
price = data_feed.get_current_price(symbol, max_age_seconds=60)
# Only makes REST API call if cache is older than 60 seconds
```

### 3. **Buffered Historical Data**
```python
# Old: Always fetch from API (costs 4-8 credits)
df = data_feed.get_historical_data(symbol, "15min", outputsize=500)

# New: Uses buffered data first, only fetches if needed
df = data_feed.get_historical_data(symbol, "15min", outputsize=100)
# Smaller initial load (1 credit instead of 4)
# Subsequent calls use buffer (0 credits)
```

### 4. **Multi-Key Fallback System**
Configure multiple API keys for automatic failover:

```bash
# .env file
TWELVE_DATA_API_KEY=your_primary_key
TWELVE_DATA_FALLBACK_KEYS=backup_key1,backup_key2,backup_key3
```

System automatically switches to backup keys when:
- Primary key runs out of credits (429 error)
- Daily limit reached (800 credits)
- API returns credit-related errors

### 5. **Credit Tracking**
- Real-time credit usage tracking
- Per-key credit monitoring
- Automatic daily reset
- Usage statistics logged every 10 minutes

## Loop Intervals

### Signal Generation: **5 minutes**
- Frequency: Every 5 minutes
- Strategy: Uses buffered data (0 credits)
- Price: Uses WebSocket cache (0 credits)
- **API Credits Used: 0-1 per check** (only if cache miss)

### Trade Management: **1 minute**
- Frequency: Every minute
- Strategy: Uses WebSocket cache for price updates
- **API Credits Used: 0 per check**

### Price Alerts: **8 hours**
- Frequency: Every 8 hours
- Strategy: Uses buffered data for statistics
- **API Credits Used: 0-1 per alert**

### Health Check: **10 minutes**
- Frequency: Every 10 minutes
- Logs credit usage statistics
- **API Credits Used: 0**

## Daily Credit Budget

### Startup (One-time per day)
```
4 timeframes × 1 symbol × 1 credit = 4 credits
```

### Signal Generation (288 checks/day)
```
288 checks × 0.1 credit/check ≈ 30 credits
(Most checks use buffered data, occasional cache refresh)
```

### Trade Management (1440 checks/day)
```
1440 checks × 0 credits = 0 credits
(Uses WebSocket cache only)
```

### Price Alerts (3 alerts/day)
```
3 alerts × 1 credit = 3 credits
```

### Order Block Reports
```
Weekly report: ~4 credits
Daily summary: 0 credits (uses buffered data)
```

### **Total Daily Usage: ~40-50 credits** ✅

This leaves **750+ credits as buffer** for:
- Manual analysis
- Backup data fetches
- Error recovery
- Additional symbols

## API Key Rotation Example

```python
# Initial state
Current key: key_0
Credits used: 0/800

# After 600 credits used
Current key: key_0
Credits used: 600/800
Status: ⚠️ Warning (75% used)

# After 800 credits (auto-switch)
🔄 Switched API key: #0 → #1
Current key: key_1
Credits used: 0/800
Status: ✅ OK

# All keys exhausted (returns cached data)
❌ All API keys exhausted
Using buffered/cached data only
```

## Best Practices

### 1. **Use WebSocket** (Always)
```python
USE_WEBSOCKET=true  # FREE, unlimited updates
```

### 2. **Configure Multiple Keys**
Get 3-4 free API keys from TwelveData:
- Main trading key
- Backup key 1
- Backup key 2
- Emergency key

### 3. **Monitor Usage**
Check logs every few hours:
```bash
docker-compose logs novax | grep "API Credits"
```

### 4. **Cache Everything**
- Enable Redis cache
- Set appropriate TTLs
- Use buffered data when possible

## Credit Costs Reference

| Operation | Output Size | Credits |
|-----------|-------------|---------|
| WebSocket (any) | Unlimited | **0** ✅ |
| get_current_price | 1 point | **1** |
| get_historical_data | ≤ 100 candles | **1** |
| get_historical_data | 101-500 candles | **4** |
| get_historical_data | 501+ candles | **8** |

## Troubleshooting

### "API credit limit reached"
**Solution:** Add fallback API keys or wait for daily reset

### "All API keys exhausted"
**Solution:** System continues with cached data. Add more keys for next day.

### High credit usage
**Solution:** Check logs for unnecessary API calls. Verify WebSocket is connected.

## Configuration Example

```bash
# .env
TWELVE_DATA_API_KEY=757c3b2fe2024b19ba2e4b14c20d8321
TWELVE_DATA_FALLBACK_KEYS=backup_key1,backup_key2,backup_key3
USE_WEBSOCKET=true
API_RATE_LIMIT=800
```

## Monitoring Commands

```bash
# Check current credit usage
cat ~/.novax/api_credits_key_0.json

# View credit logs
docker-compose logs novax | grep "API Credits"

# Check which key is active
docker-compose logs novax | grep "Switched API key"
```

---

**Note:** With these optimizations, Novax can run **24/7 on free tier** while maintaining full signal generation capability! 🚀
