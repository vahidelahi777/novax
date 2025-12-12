# Production Deployment - API Optimization Update

## Quick Deploy Commands

```bash
# SSH to production server
ssh user@your-production-server

# Navigate to project
cd /opt/novax  # or your project path

# Pull latest changes
git pull origin main

# Update environment variables
nano .env

# Add backup API keys (IMPORTANT!)
TWELVE_DATA_API_KEY=757c3b2fe2024b19ba2e4b14c20d8321
TWELVE_DATA_FALLBACK_KEYS=backup_key2,backup_key3,backup_key4

# Restart services
docker-compose down
docker-compose up -d

# Watch logs for startup and credit tracking
docker-compose logs -f novax
```

## What to Look For in Logs

### ✅ Successful Startup
```
🔑 Initialized with 4 API key(s)
📊 API Credits: 0/800 (0.0%) | Calls - Price: 0, Historical: 0, WebSocket: 0
✅ Data feed started
🎯 Signal generation loop started
💰 Price alert loop started
💊 Health check loop started
```

### ✅ Credit Tracking
```
📊 API Credits: 45/800 (5.6%) | Calls - Price: 12, Historical: 4, WebSocket: 856
```

### ✅ Auto-Switch (When Key 1 Exhausted)
```
⚠️ API credit limit reached on key #0
🔄 Switched API key: #0 → #1 (757c3b2f...)
📊 API Credits: 0/800 (0.0%) | Calls - Price: 0, Historical: 0, WebSocket: 0
✅ Switched to backup API key
```

## Monitoring Commands

```bash
# Check credit usage
docker-compose exec novax cat ~/.novax/api_credits_key_0.json

# Watch logs for credit tracking
docker-compose logs novax | grep "API Credits"

# Check which key is active
docker-compose logs novax | grep "Switched API key"

# Check for errors
docker-compose logs novax | grep "ERROR"
```

## Expected Performance

- **Daily Credit Usage**: 40-50 credits per day
- **WebSocket Updates**: Unlimited (FREE)
- **Signal Checks**: Every 5 minutes (minimal credits)
- **Price Alerts**: Every 8 hours
- **Auto-Failover**: Automatic when limit reached

---

**Status**: Ready for production deployment! 🚀
