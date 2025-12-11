# 🚀 Novax V2 Production Deployment Guide

Complete guide for deploying Novax V2 trading system to production.

---

## 📋 Table of Contents

1. [Prerequisites](#prerequisites)
2. [Environment Setup](#environment-setup)
3. [Database Setup](#database-setup)
4. [Configuration](#configuration)
5. [Docker Deployment](#docker-deployment)
6. [Manual Deployment](#manual-deployment)
7. [Monitoring](#monitoring)
8. [Troubleshooting](#troubleshooting)
9. [Security](#security)
10. [Maintenance](#maintenance)

---

## 1. Prerequisites

### System Requirements

- **OS**: Linux (Ubuntu 20.04+ recommended) or macOS
- **RAM**: Minimum 2GB, recommended 4GB+
- **Storage**: 10GB minimum
- **Network**: Stable internet connection (required for market data)

### Software Requirements

- Python 3.11+
- Docker & Docker Compose (for containerized deployment)
- PostgreSQL 15+
- Redis 7+
- Git

### External Services

1. **Twelve Data API**: https://twelvedata.com/
   - Sign up for API key
   - WebSocket plan recommended for real-time data
   
2. **Telegram Bot**: https://t.me/BotFather
   - Create a bot to get token
   - Get your chat ID from @userinfobot

---

## 2. Environment Setup

### Clone Repository

```bash
git clone <your-repo-url>
cd novax/v2
```

### Install Dependencies

```bash
# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install packages
pip install -r requirements.txt
```

### Verify Installation

```bash
python -c "import pandas, numpy, ta; print('Dependencies OK')"
```

---

## 3. Database Setup

### Option A: Docker (Recommended)

Docker Compose will automatically set up PostgreSQL and Redis.

### Option B: Manual Installation

#### PostgreSQL

```bash
# Ubuntu
sudo apt-get install postgresql-15

# macOS
brew install postgresql@15

# Start service
sudo systemctl start postgresql  # Linux
brew services start postgresql@15  # macOS

# Create database
sudo -u postgres psql
CREATE DATABASE novax;
CREATE USER novax WITH PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE novax TO novax;
\q
```

#### Redis

```bash
# Ubuntu
sudo apt-get install redis-server

# macOS
brew install redis

# Start service
sudo systemctl start redis  # Linux
brew services start redis  # macOS
```

#### Initialize Database Schema

```bash
# Run initialization script
psql -U novax -d novax -f ../scripts/init.sql
```

---

## 4. Configuration

### Create Environment File

```bash
cp .env.example .env
```

### Edit Configuration

```bash
nano .env  # or vim, code, etc.
```

**Required settings:**

```env
# Database
POSTGRES_PASSWORD=your_secure_password

# Market Data
TWELVE_DATA_API_KEY=your_api_key

# Telegram
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id

# Trading
SYMBOLS=EURUSD,GBPUSD,USDJPY
MODE=paper  # Start with paper trading!
ACCOUNT_SIZE=10000
```

**Security Notes:**
- Use strong passwords
- Never commit `.env` to git
- Rotate API keys periodically

---

## 5. Docker Deployment

### Quick Start

```bash
# Build and start all services
docker-compose up -d

# View logs
docker-compose logs -f novax

# Check status
docker-compose ps
```

### Service Architecture

```
┌─────────────────────────────────────────┐
│         Novax Trading System            │
│  ┌──────────────────────────────────┐   │
│  │   Production Runner              │   │
│  │   - Signal Generation            │   │
│  │   - Trade Management             │   │
│  │   - Risk Management              │   │
│  └──────────────────────────────────┘   │
│              │        │        │         │
│              ▼        ▼        ▼         │
│  ┌─────────┐ ┌────────┐ ┌──────────┐   │
│  │PostgreSQL│ │ Redis  │ │ Telegram │   │
│  │ (Data)  │ │(Cache) │ │(Alerts)  │   │
│  └─────────┘ └────────┘ └──────────┘   │
│              │                           │
│              ▼                           │
│  ┌──────────────────────────────────┐   │
│  │   Twelve Data API                │   │
│  │   - Real-time Market Data        │   │
│  └──────────────────────────────────┘   │
└─────────────────────────────────────────┘
```

### Container Management

```bash
# Stop all services
docker-compose stop

# Restart specific service
docker-compose restart novax

# View logs for specific service
docker-compose logs -f postgres

# Remove all containers
docker-compose down

# Remove with volumes (WARNING: deletes data)
docker-compose down -v
```

---

## 6. Manual Deployment

### Start Services

#### 1. Start Database & Cache

```bash
# PostgreSQL
sudo systemctl start postgresql

# Redis
sudo systemctl start redis
```

#### 2. Activate Virtual Environment

```bash
source venv/bin/activate
```

#### 3. Run Production System

```bash
# Set environment variables
export $(cat .env | xargs)

# Start main runner
python -m v2.production.runner
```

#### 4. Start Monitoring (Optional - separate terminal)

```bash
python -m v2.production.monitor
```

### Using Screen (Persistent Sessions)

```bash
# Start screen session
screen -S novax

# Run system
python -m v2.production.runner

# Detach: Ctrl+A, then D

# Reattach later
screen -r novax
```

### Using Systemd Service

Create service file: `/etc/systemd/system/novax.service`

```ini
[Unit]
Description=Novax V2 Trading System
After=network.target postgresql.service redis.service

[Service]
Type=simple
User=novax
WorkingDirectory=/opt/novax/v2
EnvironmentFile=/opt/novax/v2/.env
ExecStart=/opt/novax/venv/bin/python -m v2.production.runner
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
# Enable and start
sudo systemctl enable novax
sudo systemctl start novax

# Check status
sudo systemctl status novax

# View logs
sudo journalctl -u novax -f
```

---

## 7. Monitoring

### Dashboard

```bash
# View real-time dashboard
python -m v2.production.monitor
```

Output:
```
================================================================================
📊 NOVAX V2 MONITORING DASHBOARD
================================================================================

🏥 SYSTEM HEALTH
  Database:     ✅ OK
  Cache:        ✅ OK
  Data Feed:    ✅ OK
  Active Trades: 3
  Signals Today: 12
  Errors Today:  0
  Uptime:        4h 23m

📈 DAILY PERFORMANCE
  Total Trades:   8
  Win Rate:       62.5%
  Total P&L:      +245.30
  Profit Factor:  1.85
  Avg Win:        52.40
  Avg Loss:       -28.60
  Max Drawdown:   89.20

🎯 SIGNAL ANALYTICS (Today)
  Total Signals:  12
  Signals Taken:  8
  Avg Confidence: 67.3%
  Avg R:R:        2.8
  By Symbol:
    EURUSD: 5
    GBPUSD: 4
    USDJPY: 3
```

### Health Checks

```bash
# Check container health
docker-compose ps

# Check logs
docker-compose logs -f novax

# Check database connection
docker-compose exec postgres psql -U novax -c "SELECT COUNT(*) FROM trades;"

# Check Redis
docker-compose exec redis redis-cli ping
```

### Telegram Alerts

The system automatically sends:
- 🎯 New trading signals
- 📈 Trade entry confirmations
- 📉 Trade exit notifications
- 📊 Daily performance summaries
- ❌ Error alerts

### Log Files

```bash
# View application logs
tail -f logs/novax_$(date +%Y%m%d).log

# View error logs
tail -f logs/errors_$(date +%Y%m%d).log
```

---

## 8. Troubleshooting

### Common Issues

#### 1. Database Connection Error

**Error**: `could not connect to server: Connection refused`

**Solution**:
```bash
# Check if PostgreSQL is running
sudo systemctl status postgresql

# Check connection settings
docker-compose logs postgres

# Verify credentials in .env
```

#### 2. Redis Connection Error

**Error**: `Error connecting to Redis: Connection refused`

**Solution**:
```bash
# Check if Redis is running
sudo systemctl status redis

# Test connection
redis-cli ping

# Check password in .env
```

#### 3. API Rate Limit

**Error**: `TwelveData API rate limit exceeded`

**Solution**:
- Upgrade API plan
- Reduce number of symbols
- Increase check interval
- Use WebSocket instead of REST

#### 4. No Signals Generated

**Possible causes**:
1. Market conditions don't meet criteria
2. Confidence threshold too high
3. Risk:reward filter too strict

**Solution**:
```bash
# Check signal analytics
python -m v2.production.monitor

# Review parameters in .env
# See PARAMETER_GUIDE.md for tuning

# Enable debug logging
export LOG_LEVEL=DEBUG
```

#### 5. Container Won't Start

**Solution**:
```bash
# Check logs
docker-compose logs novax

# Verify environment variables
docker-compose config

# Rebuild image
docker-compose build --no-cache novax
```

---

## 9. Security

### Best Practices

1. **Environment Variables**
   - Never commit `.env` to version control
   - Use strong passwords (16+ characters)
   - Rotate credentials regularly

2. **Database**
   - Use SSL connections in production
   - Restrict network access
   - Regular backups

3. **API Keys**
   - Store securely
   - Use read-only keys when possible
   - Monitor usage

4. **Network**
   - Use firewall rules
   - Limit exposed ports
   - Enable HTTPS for APIs

5. **Updates**
   - Keep dependencies updated
   - Monitor security advisories
   - Test updates in staging first

### Securing Docker Deployment

```yaml
# docker-compose.yml additions for production

services:
  postgres:
    # Don't expose port publicly
    # ports:
    #   - "5432:5432"  # Remove this
    networks:
      - novax_internal  # Internal network only
    
  redis:
    # Same for Redis
    networks:
      - novax_internal
```

---

## 10. Maintenance

### Daily Tasks

```bash
# Check system health
python -m v2.production.monitor

# Review trades
psql -U novax -d novax -c "SELECT * FROM trades WHERE DATE(entry_time) = CURRENT_DATE;"

# Check logs for errors
grep ERROR logs/novax_$(date +%Y%m%d).log
```

### Weekly Tasks

```bash
# Backup database
pg_dump -U novax novax > backup_$(date +%Y%m%d).sql

# Review performance
python -m v2.production.monitor

# Check disk space
df -h

# Update dependencies (in staging first!)
pip list --outdated
```

### Monthly Tasks

```bash
# Full system backup
./scripts/backup.sh

# Review and optimize parameters
# See PARAMETER_GUIDE.md

# Security audit
# - Rotate passwords
# - Review API key usage
# - Check firewall rules

# Database maintenance
psql -U novax -d novax -c "VACUUM ANALYZE;"
```

### Backup Strategy

```bash
#!/bin/bash
# backup.sh

DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR=/backups

# Database
docker-compose exec -T postgres pg_dump -U novax novax > $BACKUP_DIR/db_$DATE.sql

# Redis
docker-compose exec -T redis redis-cli SAVE
docker cp novax_redis:/data/dump.rdb $BACKUP_DIR/redis_$DATE.rdb

# Configuration
cp .env $BACKUP_DIR/env_$DATE

# Logs
tar -czf $BACKUP_DIR/logs_$DATE.tar.gz logs/

# Upload to cloud storage (optional)
# aws s3 cp $BACKUP_DIR s3://your-bucket/novax-backups/
```

---

## 🚨 Important Notes

### Before Going Live

- [ ] Test in paper trading mode for at least 1 week
- [ ] Review all parameter settings
- [ ] Set appropriate risk limits
- [ ] Configure Telegram alerts
- [ ] Set up monitoring and alerts
- [ ] Implement backup strategy
- [ ] Document recovery procedures
- [ ] Test failure scenarios

### Risk Warnings

⚠️ **Trading involves significant risk of loss**
- Start with paper trading
- Use proper risk management
- Don't risk more than you can afford to lose
- Past performance doesn't guarantee future results
- Always monitor your system

### Getting Help

- **Documentation**: See `/docs` folder
- **Issues**: Open a GitHub issue
- **Logs**: Check `logs/` directory
- **Monitoring**: Use built-in dashboard

---

## 📚 Additional Resources

- [CODE_REVIEW.md](../CODE_REVIEW.md) - System architecture and code quality
- [PARAMETER_GUIDE.md](../PARAMETER_GUIDE.md) - Strategy parameter tuning
- [OPTIMIZATION_SUMMARY.md](../OPTIMIZATION_SUMMARY.md) - Performance optimization
- [README.md](../README.md) - Project overview

---

## ✅ Deployment Checklist

### Pre-Deployment
- [ ] Clone repository
- [ ] Install dependencies
- [ ] Set up databases (PostgreSQL & Redis)
- [ ] Configure `.env` file
- [ ] Get API keys (Twelve Data, Telegram)
- [ ] Review and adjust strategy parameters

### Initial Deployment
- [ ] Start with MODE=paper
- [ ] Deploy using Docker or manual method
- [ ] Verify all services running
- [ ] Check Telegram notifications working
- [ ] Monitor for errors

### Testing Phase (1 week minimum)
- [ ] Generate signals successfully
- [ ] Verify signal quality
- [ ] Check database records
- [ ] Test monitoring dashboard
- [ ] Validate risk management
- [ ] Review daily summaries

### Production Launch
- [ ] Apply critical fixes (see CODE_REVIEW.md)
- [ ] Final parameter tuning
- [ ] Set MODE=live (if using real trading)
- [ ] Enable all alerts
- [ ] Set up backup automation
- [ ] Document current configuration

### Post-Launch
- [ ] Daily monitoring
- [ ] Weekly performance review
- [ ] Monthly optimization
- [ ] Regular backups
- [ ] Security updates

---

**Last Updated**: 2024
**Version**: 2.0

**Status**: ✅ Production Ready (after testing in paper mode)
