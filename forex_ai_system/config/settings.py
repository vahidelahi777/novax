"""
Central configuration — reads from environment variables (docker-compose injects these).
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ── Pairs & Timeframes ─────────────────────────────────────────────────────────
_symbols_env = os.getenv("SYMBOLS", "EURUSD,GBPUSD,USDJPY,USDCHF,AUDUSD,USDCAD,NZDUSD,XAUUSD,XAGUSD")
SYMBOLS = [s.strip() for s in _symbols_env.split(",")]

TIMEFRAMES = ["M1", "M5", "M15", "H1", "H4", "D1", "W1"]

BACKFILL_BARS = {
    "M1": 500, "M5": 500, "M15": 500,   # Twelve Data free tier limits
    "H1": 500, "H4": 500, "D1": 500, "W1": 200,
}

# ── Twelve Data API (replaces MT5 on Linux) ────────────────────────────────────
TWELVE_DATA_API_KEY = os.getenv("TWELVE_DATA_API_KEY", "d44b267100834b42b5e9f55ed7e70fd3")
TWELVE_DATA_BASE_URL = "https://api.twelvedata.com"

# Twelve Data timeframe string map
TWELVE_DATA_TF_MAP = {
    "M1": "1min", "M5": "5min", "M15": "15min",
    "H1": "1h",   "H4": "4h",   "D1": "1day", "W1": "1week",
}

# ── PostgreSQL — uses existing novax_postgres container ───────────────────────
_db_host = os.getenv("DATABASE_HOST", os.getenv("DB_HOST", "postgres"))
_db_port = os.getenv("DATABASE_PORT", os.getenv("DB_PORT", "5432"))
_db_name = os.getenv("DATABASE_NAME", os.getenv("DB_NAME", "novax"))
_db_user = os.getenv("DATABASE_USER", os.getenv("DB_USER", "novax"))
_db_pass = os.getenv("DATABASE_PASSWORD", os.getenv("DB_PASSWORD", "novax_secure_pass_2024"))

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"postgresql+psycopg2://{_db_user}:{_db_pass}@{_db_host}:{_db_port}/{_db_name}"
)

# ── Redis ──────────────────────────────────────────────────────────────────────
REDIS_HOST     = os.getenv("REDIS_HOST", "redis")
REDIS_PORT     = int(os.getenv("REDIS_PORT", "6379"))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "redis123")

# ── Telegram ───────────────────────────────────────────────────────────────────
TELEGRAM_TOKEN   = os.getenv("TELEGRAM_BOT_TOKEN", os.getenv("TELEGRAM_TOKEN", "8248150554:AAEzQbzlX1aTqDhfzknTU_pfaTuE7uWVm74"))
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "-1003467751115")

# Trading mode: paper = signals only, live = execute real trades
TRADING_MODE = os.getenv("MODE", "paper")   # "paper" | "live"

# ── Signal thresholds ──────────────────────────────────────────────────────────
MIN_SIGNAL_SCORE   = 65
AUTO_TRADE_SCORE   = 82
RISK_PERCENT       = float(os.getenv("MAX_RISK_PER_TRADE", "1.0"))
MAX_OPEN_TRADES    = 5
MAX_DAILY_LOSS_PCT = float(os.getenv("MAX_DAILY_RISK", "3.0"))

# ── Scheduler intervals (seconds) ─────────────────────────────────────────────
FETCH_INTERVAL_SECONDS   = 60    # how often to pull new M1 candles
ANALYSE_INTERVAL_SECONDS = 300   # analyse + signal every 5 min
SCORE_INTERVAL_SECONDS   = 120   # re-score open predictions every 2 min

# ── Risk/Reward defaults ───────────────────────────────────────────────────────
DEFAULT_RR_TP1 = 1.5
DEFAULT_RR_TP2 = 2.5
DEFAULT_RR_TP3 = 4.0
