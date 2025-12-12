# Novax Production Deployment Guide

Complete step-by-step guide for deploying Novax to production server.

## Prerequisites

- Ubuntu 20.04+ or similar Linux server
- Docker and Docker Compose installed
- SSH access to server
- Domain name (optional, for HTTPS)

---

## Quick Deployment (5 Minutes)

### Step 1: Connect to Server

```bash
ssh user@your-server-ip
```

### Step 2: Install Docker

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# Install Docker Compose
sudo apt install docker-compose -y

# Add user to docker group
sudo usermod -aG docker $USER

# Logout and login again for group to take effect
exit
```

### Step 3: Clone Repository

```bash
# Login again
ssh user@your-server-ip

# Clone repo
git clone https://github.com/vahidelahi777/novax.git
cd novax
```

### Step 4: Configure Environment

```bash
# Copy environment file
cp .env.example .env

# Edit with your values
nano .env
```

**Required settings:**
```bash
# Database
POSTGRES_PASSWORD=your_secure_password_here

# Telegram
TELEGRAM_BOT_TOKEN=your_bot_token_from_botfather
TELEGRAM_CHAT_ID=your_chat_id

# Trading (optional)
SYMBOL=XAUUSD
TIMEFRAMES=M15,H1,H4
```

### Step 5: Start Services

```bash
# Start with production config
docker-compose -f docker-compose.prod.yml up -d

# Check status
docker-compose -f docker-compose.prod.yml ps

# View logs
docker-compose -f docker-compose.prod.yml logs -f novax
```

**Done! 🎉** Novax is now running in production.

---

## Detailed Deployment

### 1. Server Setup

#### A. Create User

```bash
# On server
sudo adduser novax
sudo usermod -aG sudo novax
sudo usermod -aG docker novax
```

#### B. Setup SSH Key

```bash
# On local machine
ssh-copy-id novax@your-server-ip
```

#### C. Security Hardening

```bash
# Firewall
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable

# Disable root SSH
sudo nano /etc/ssh/sshd_config
# Set: PermitRootLogin no
sudo systemctl restart sshd
```

### 2. Install Dependencies

```bash
# Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER

# Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/download/v2.24.0/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# Verify
docker --version
docker-compose --version
```

### 3. Deploy Application

```bash
# Clone
cd /opt
sudo git clone https://github.com/vahidelahi777/novax.git
sudo chown -R novax:novax novax
cd novax

# Configure
cp .env.example .env
nano .env
```

**Production .env:**
```bash
# PostgreSQL
POSTGRES_DB=novax
POSTGRES_USER=novax
POSTGRES_PASSWORD=CHANGE_ME_STRONG_PASSWORD

# Telegram
TELEGRAM_BOT_TOKEN=YOUR_BOT_TOKEN
TELEGRAM_CHAT_ID=YOUR_CHAT_ID

# Trading
BROKER=metatrader5
SYMBOL=XAUUSD
TIMEFRAMES=M15,H1,H4

# Twelve Data API (optional)
TWELVE_DATA_API_KEY=your_api_key

# Configuration
MIN_OB_SCORE=70.0
MIN_CONFLUENCE_SCORE=70.0
REQUIRE_HTF_ALIGNMENT=true

# Logging
LOG_LEVEL=INFO
```

```bash
# Build and start
docker-compose -f docker-compose.prod.yml build
docker-compose -f docker-compose.prod.yml up -d

# Check status
docker-compose -f docker-compose.prod.yml ps
docker-compose -f docker-compose.prod.yml logs -f
```

### 4. Setup SystemD (Alternative to Docker)

If you prefer SystemD service instead of Docker:

```bash
# Copy service file
sudo cp deployment/systemd/novax.service /etc/systemd/system/
sudo cp deployment/systemd/novax-backup.service /etc/systemd/system/
sudo cp deployment/systemd/novax-backup.timer /etc/systemd/system/

# Edit paths in service file
sudo nano /etc/systemd/system/novax.service
# Update WorkingDirectory and paths

# Reload and enable
sudo systemctl daemon-reload
sudo systemctl enable novax.service
sudo systemctl enable novax-backup.timer

# Start
sudo systemctl start novax.service
sudo systemctl status novax.service

# View logs
sudo journalctl -u novax -f
```

### 5. Database Setup

#### Initialize Database

```bash
# Using Docker
docker-compose -f docker-compose.prod.yml exec novax python scripts/test_db_connection.py

# Create migrations
docker-compose -f docker-compose.prod.yml exec novax python scripts/migrate.py init

# Apply migrations
docker-compose -f docker-compose.prod.yml exec novax python scripts/migrate.py upgrade
```

#### Backup Database

```bash
# Manual backup
docker-compose -f docker-compose.prod.yml exec postgres pg_dump -U novax novax > backup_$(date +%Y%m%d).sql

# Restore
cat backup_20251212.sql | docker-compose -f docker-compose.prod.yml exec -T postgres psql -U novax novax
```

### 6. Monitoring

#### Check Services

```bash
# Docker status
docker-compose -f docker-compose.prod.yml ps

# View logs
docker-compose -f docker-compose.prod.yml logs -f novax
docker-compose -f docker-compose.prod.yml logs -f postgres

# Resource usage
docker stats
```

#### Health Checks

```bash
# Container health
docker inspect novax-app | grep -A5 Health

# Database connection
docker-compose -f docker-compose.prod.yml exec novax python scripts/test_db_connection.py
```

---

## Updating Novax

### Pull Latest Changes

```bash
cd /opt/novax

# Pull updates
git pull origin main

# Rebuild and restart
docker-compose -f docker-compose.prod.yml down
docker-compose -f docker-compose.prod.yml build
docker-compose -f docker-compose.prod.yml up -d

# Check logs
docker-compose -f docker-compose.prod.yml logs -f novax
```

### Zero-Downtime Update

```bash
# Build new image
docker-compose -f docker-compose.prod.yml build novax

# Recreate only novax service
docker-compose -f docker-compose.prod.yml up -d --no-deps novax

# Old container stops, new one starts
```

---

## Troubleshooting

### Service Won't Start

```bash
# Check logs
docker-compose -f docker-compose.prod.yml logs novax

# Common issues:
# 1. Database not ready
docker-compose -f docker-compose.prod.yml ps postgres

# 2. Missing environment variables
docker-compose -f docker-compose.prod.yml config

# 3. Port already in use
sudo lsof -i :5432
```

### Database Connection Failed

```bash
# Test connection
docker-compose -f docker-compose.prod.yml exec novax python scripts/test_db_connection.py

# Check PostgreSQL
docker-compose -f docker-compose.prod.yml exec postgres psql -U novax -d novax -c "SELECT version();"

# Reset database
docker-compose -f docker-compose.prod.yml down -v
docker-compose -f docker-compose.prod.yml up -d
```

### High Memory Usage

```bash
# Check resource usage
docker stats

# Restart services
docker-compose -f docker-compose.prod.yml restart

# Update resource limits in docker-compose.prod.yml
```

---

## Maintenance

### Daily Tasks

```bash
# Check logs for errors
docker-compose -f docker-compose.prod.yml logs --tail 100 novax | grep ERROR

# Check disk space
df -h

# Check database size
docker-compose -f docker-compose.prod.yml exec postgres psql -U novax -d novax -c "SELECT pg_size_pretty(pg_database_size('novax'));"
```

### Weekly Tasks

```bash
# Backup database
docker-compose -f docker-compose.prod.yml exec postgres pg_dump -U novax novax > /backups/novax_$(date +%Y%m%d).sql

# Clean old logs
find logs/ -name "*.log" -mtime +30 -delete

# Update system
sudo apt update && sudo apt upgrade -y
```

### Monthly Tasks

```bash
# Review performance metrics
docker-compose -f docker-compose.prod.yml exec novax python -m novax.monitoring.reports

# Optimize database
docker-compose -f docker-compose.prod.yml exec postgres psql -U novax -d novax -c "VACUUM ANALYZE;"

# Review and rotate backups
ls -lh /backups/
```

---

## Security Best Practices

1. **Strong Passwords**: Use strong passwords for database and services
2. **Firewall**: Enable UFW and only allow necessary ports
3. **SSL/TLS**: Use HTTPS with Let's Encrypt for web interfaces
4. **Regular Updates**: Keep system and Docker images updated
5. **Backups**: Automated daily backups to remote location
6. **Monitoring**: Setup alerts for errors and downtime
7. **Access Control**: Limit SSH access, use SSH keys only

---

## Support

- **Documentation**: See `docs/` folder
- **Issues**: https://github.com/vahidelahi777/novax/issues
- **Telegram**: Your configured bot

---

**Deployment tested on:** Ubuntu 22.04, Docker 24.0, Docker Compose 2.24

**Last updated:** December 2025
