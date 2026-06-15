# Forex AI Trading System — Setup Guide

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        FOREX AI SYSTEM                          │
│                                                                 │
│  MT5 Terminal ──► data/fetcher.py ──► PostgreSQL DB            │
│       │                                     │                   │
│       │                          analysis/indicators.py         │
│       │                          analysis/smc_engine.py         │
│       │                          analysis/strategy.py           │
│       │                          analysis/signal_generator.py   │
│       │                                     │                   │
│       │                          ┌──────────▼──────────┐        │
│       │                          │  Signal Score 0-100  │        │
│       │                          └──────────┬──────────┘        │
│       │                                     │                   │
│       │                     ┌───────────────┼──────────────┐    │
│       │                     ▼               ▼              ▼    │
│       │              Telegram Bot     PostgreSQL      MT5 Trade  │
│       │              (all signals)   (predictions)  (score≥82)   │
│       │                                     │                   │
│       └──────────────────────────────────── │                   │
│                tracker/prediction_scorer.py  │                   │
│                (every 2 min — scores OPEN   │                   │
│                 predictions vs live price)   │                   │
└─────────────────────────────────────────────────────────────────┘
```

## Signal Score Breakdown (0-100)

| Strategy Layer         | Max Pts | What it checks                                     |
|------------------------|---------|-----------------------------------------------------|
| ICT / Smart Money      | 30      | FVG, Order Blocks, BOS/CHOCH, Premium/Discount zone |
| EMA Trend Stack        | 20      | EMA 9/21/50/200 alignment + price vs EMA200         |
| MACD + ADX             | 15      | MACD crossover, histogram, zero-line, ADX strength  |
| RSI + Stochastic       | 15      | RSI zones, Stoch crossover, Williams %R, MFI        |
| Bollinger / Keltner    | 10      | BB position, squeeze, breakout                      |
| Fibonacci + Pivot      | 10      | 38.2%, 50%, 61.8% levels + S1/R1 pivot proximity   |

Thresholds:
- **65+** → Signal sent via Telegram
- **82+** → Auto-execute on MT5 real account

---

## Step-by-Step Setup

### 1. Prerequisites

- Windows PC or VPS with MetaTrader 5 installed and logged into your broker
- Python 3.11+
- PostgreSQL 14+ (or use Docker)
- Telegram account

### 2. Install dependencies

```bash
cd forex_ai_system
pip install -r requirements.txt
```

### 3. Configure `.env`

```bash
cp .env.example .env
# Edit .env with your MT5 login, DB URL, Telegram token
```

**Getting your Telegram bot:**
1. Message `@BotFather` on Telegram → `/newbot`
2. Copy the token into `TELEGRAM_TOKEN`
3. Send any message to your new bot
4. Visit `https://api.telegram.org/bot<TOKEN>/getUpdates`
5. Copy the `chat.id` value into `TELEGRAM_CHAT_ID`

### 4. Set up PostgreSQL

**Option A — Docker (easiest):**
```bash
docker-compose up postgres -d
```

**Option B — Native:**
```sql
CREATE USER forex WITH PASSWORD 'forex';
CREATE DATABASE forex_ai OWNER forex;
```

### 5. Initialize database

```bash
python -m data.database
```

### 6. Run the system

```bash
python main.py
```

On first run it backfills historical candles (~5 min). Then it runs continuously.

---

## VPS Deployment (24/7)

### Option A — Docker (recommended)

```bash
# On your VPS (Ubuntu 22.04)
git clone <your-repo> && cd forex_ai_system
cp .env.example .env  # fill credentials
docker-compose up -d
docker-compose logs -f forex_ai
```

> **MT5 on Linux VPS:** MetaTrader5 requires Wine or a Windows VPS.
> Easiest: run MT5 on a Windows VPS, point `MT5_PATH` accordingly.
> Or use a broker that provides a Linux-compatible MT5 data bridge.

### Option B — systemd service (native Python on Windows Server)

```ini
# C:\forex_ai_system\forex_ai.service
[Unit]
Description=Forex AI Trading System

[Service]
WorkingDirectory=C:\forex_ai_system
ExecStart=python main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

---

## Configuration Tuning (`config/settings.py`)

| Setting             | Default | Description                                      |
|---------------------|---------|--------------------------------------------------|
| `MIN_SIGNAL_SCORE`  | 65      | Minimum score to send Telegram notification      |
| `AUTO_TRADE_SCORE`  | 82      | Minimum score to execute real MT5 trade          |
| `RISK_PERCENT`      | 1.0     | % of balance risked per trade                    |
| `MAX_OPEN_TRADES`   | 5       | Maximum concurrent open positions                |
| `MAX_DAILY_LOSS_PCT`| 3.0     | System halts trading if daily loss exceeds this  |
| `DEFAULT_RR_TP1`    | 1.5     | Risk:Reward for TP1                              |
| `DEFAULT_RR_TP2`    | 2.5     | Risk:Reward for TP2                              |
| `DEFAULT_RR_TP3`    | 4.0     | Risk:Reward for TP3                              |

---

## Monitored Pairs

**Forex majors:** EURUSD, GBPUSD, USDJPY, USDCHF, AUDUSD, USDCAD, NZDUSD

**Commodities:** XAUUSD (Gold), XAGUSD (Silver)

**All timeframes:** M1, M5, M15, H1, H4, D1, W1

---

## Telegram Signal Format

```
🟢 🔥 ULTRA HIGH CONFIDENCE
━━━━━━━━━━━━━━━━━━━━━
Pair:      XAUUSD
Direction: BUY
Timeframe: H1
Score:     87.5/100
━━━━━━━━━━━━━━━━━━━━━
Entry:  2312.50
SL:     2298.00  (145.0 pips)
TP1:    2334.25  (R:R 1.5)
TP2:    2348.75  (R:R 2.5)
TP3:    2370.50  (R:R 4.0)
━━━━━━━━━━━━━━━━━━━━━
Confluence:
  • Bullish FVG nearby
  • Price at Bullish OB
  • EMA9 > EMA21
  • EMA50 > EMA200 (bull trend)
  • MACD > Signal (bullish)
  • RSI oversold (38.2)
  • Price at 61.8% Fibonacci
━━━━━━━━━━━━━━━━━━━━━
🕐 2026-06-15 09:30 UTC  |  #ID142
```

---

## Safety Features

- **Score threshold** before any auto-trade (default 82/100)
- **Max open trades** cap (default 5)
- **Daily loss halt** (default 3% of balance)
- **ATR-based SL** — never a fixed pip stop
- **Duplicate guard** — won't open same symbol twice
- **Emergency close** — `from executor.mt5_executor import close_all_trades; close_all_trades()`
- All signals scored 48h post-entry against live price (full audit trail)

---

## File Structure

```
forex_ai_system/
├── main.py                    ← Orchestrator + APScheduler
├── requirements.txt
├── .env.example
├── docker-compose.yml
├── Dockerfile
├── config/
│   └── settings.py            ← All tunable parameters
├── data/
│   ├── database.py            ← SQLAlchemy models (Candle, Signal, Prediction, Trade)
│   └── fetcher.py             ← MT5 → PostgreSQL pipeline
├── analysis/
│   ├── indicators.py          ← pandas-ta wrapper (200+ indicators)
│   ├── smc_engine.py          ← ICT/SMC: FVG, OB, BOS/CHOCH
│   ├── strategy.py            ← 6-layer confluence scorer
│   └── signal_generator.py   ← Entry/SL/TP calculator + DB writer
├── notifications/
│   └── telegram_bot.py        ← Signal + outcome alerts
├── tracker/
│   └── prediction_scorer.py  ← Background P&L tracker
└── executor/
    └── mt5_executor.py        ← Risk-managed MT5 order placement
```
