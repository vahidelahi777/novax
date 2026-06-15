"""
Central configuration — all values read from environment variables.
Copy .env.example to .env and fill in your credentials.
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ── Pairs & Timeframes ─────────────────────────────────────────────────────────
SYMBOLS = [
    "EURUSD", "GBPUSD", "USDJPY", "USDCHF",
    "AUDUSD", "USDCAD", "NZDUSD",
    "XAUUSD", "XAGUSD",
]

# MT5 timeframe constants map (string → mt5 constant resolved at runtime)
TIMEFRAMES = ["M1", "M5", "M15", "H1", "H4", "D1", "W1"]

# Bars to fetch per symbol/TF on initial backfill
BACKFILL_BARS = {
    "M1": 5000, "M5": 5000, "M15": 5000,
    "H1": 3000, "H4": 2000, "D1": 1000, "W1": 500,
}

# ── MT5 Connection ─────────────────────────────────────────────────────────────
MT5_LOGIN    = int(os.getenv("MT5_LOGIN", "0"))
MT5_PASSWORD = os.getenv("MT5_PASSWORD", "")
MT5_SERVER   = os.getenv("MT5_SERVER", "")
MT5_PATH     = os.getenv("MT5_PATH", "")          # e.g. C:/Program Files/MetaTrader 5/terminal64.exe

# ── PostgreSQL ─────────────────────────────────────────────────────────────────
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://forex:forex@localhost:5432/forex_ai"
)

# ── Telegram ───────────────────────────────────────────────────────────────────
TELEGRAM_TOKEN   = os.getenv("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# ── Signal thresholds ──────────────────────────────────────────────────────────
MIN_SIGNAL_SCORE   = 65      # 0-100; below this → no signal sent
AUTO_TRADE_SCORE   = 82      # score required to auto-execute on MT5
RISK_PERCENT       = 1.0     # % of balance risked per trade
MAX_OPEN_TRADES    = 5       # hard cap on concurrent trades
MAX_DAILY_LOSS_PCT = 3.0     # halt trading if daily loss exceeds this %

# ── Scheduler intervals (seconds) ─────────────────────────────────────────────
FETCH_INTERVAL_SECONDS   = 60    # how often to pull new M1 candles
ANALYSE_INTERVAL_SECONDS = 300   # analyse + signal every 5 min
SCORE_INTERVAL_SECONDS   = 120   # re-score open predictions every 2 min

# ── Risk/Reward defaults ───────────────────────────────────────────────────────
DEFAULT_RR_TP1 = 1.5
DEFAULT_RR_TP2 = 2.5
DEFAULT_RR_TP3 = 4.0
