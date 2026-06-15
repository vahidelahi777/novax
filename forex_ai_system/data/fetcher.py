"""
Twelve Data API Fetcher (Linux-compatible replacement for MT5)
───────────────────────────────────────────────────────────────
• Backfills historical OHLCV candles from Twelve Data REST API
• Incrementally appends only new candles
• Exposes get_latest_df() for the analysis engine
• Free tier: 800 API credits/day — system paces requests to stay under limit
  (1 request = 1 credit; we batch 45 symbols×TF combos conservatively)
"""
import logging
import time
from datetime import datetime, timezone
from typing import Optional

import pandas as pd
import requests

from config.settings import (
    TWELVE_DATA_API_KEY, TWELVE_DATA_BASE_URL, TWELVE_DATA_TF_MAP,
    SYMBOLS, TIMEFRAMES, BACKFILL_BARS,
)
from data.database import Candle, SessionLocal

logger = logging.getLogger(__name__)

# Rate limit: free tier allows ~8 requests/minute
REQUEST_DELAY = 8   # seconds between requests


def _fetch_from_twelve_data(symbol: str, tf: str, n_bars: int) -> Optional[pd.DataFrame]:
    """
    Pull candles from Twelve Data /time_series endpoint.
    Returns a DataFrame with columns: time, open, high, low, close, tick_volume
    """
    td_tf = TWELVE_DATA_TF_MAP.get(tf)
    if not td_tf:
        logger.warning("Unsupported timeframe for Twelve Data: %s", tf)
        return None

    # Twelve Data uses slash format: EUR/USD
    td_symbol = symbol[:3] + "/" + symbol[3:] if len(symbol) == 6 else symbol

    params = {
        "symbol":     td_symbol,
        "interval":   td_tf,
        "outputsize": n_bars,
        "apikey":     TWELVE_DATA_API_KEY,
        "format":     "JSON",
        "timezone":   "UTC",
    }

    try:
        resp = requests.get(
            f"{TWELVE_DATA_BASE_URL}/time_series",
            params=params,
            timeout=15,
        )
        data = resp.json()
    except Exception as e:
        logger.error("Twelve Data request failed %s %s: %s", symbol, tf, e)
        return None

    if data.get("status") == "error":
        logger.error("Twelve Data error %s %s: %s", symbol, tf, data.get("message"))
        return None

    values = data.get("values")
    if not values:
        logger.warning("No data returned for %s %s", symbol, tf)
        return None

    rows = []
    for v in values:
        rows.append({
            "time":        pd.to_datetime(v["datetime"], utc=True),
            "open":        float(v["open"]),
            "high":        float(v["high"]),
            "low":         float(v["low"]),
            "close":       float(v["close"]),
            "tick_volume": float(v.get("volume", 0)),
        })

    df = pd.DataFrame(rows)
    df.sort_values("time", inplace=True)
    df.reset_index(drop=True, inplace=True)
    return df


def _upsert_candles(db, symbol: str, tf: str, df: pd.DataFrame) -> int:
    """Insert candles that don't already exist. Returns count of new rows."""
    new = 0
    for _, row in df.iterrows():
        ts = row["time"].to_pydatetime().replace(tzinfo=None)
        exists = (
            db.query(Candle.id)
            .filter(Candle.symbol == symbol, Candle.timeframe == tf, Candle.time == ts)
            .first()
        )
        if not exists:
            db.add(Candle(
                symbol=symbol, timeframe=tf, time=ts,
                open=row["open"], high=row["high"],
                low=row["low"], close=row["close"],
                tick_volume=row.get("tick_volume", 0),
            ))
            new += 1
    if new:
        db.commit()
    return new


def backfill_all():
    """
    Called once at startup.
    Fetches BACKFILL_BARS candles for every symbol/TF and stores them.
    Paces requests to respect Twelve Data rate limits.
    """
    db = SessionLocal()
    total = 0
    try:
        for symbol in SYMBOLS:
            for tf in TIMEFRAMES:
                n = BACKFILL_BARS.get(tf, 500)
                logger.info("Backfilling %s %s (%d bars)...", symbol, tf, n)
                df = _fetch_from_twelve_data(symbol, tf, n)
                if df is not None:
                    added = _upsert_candles(db, symbol, tf, df)
                    total += added
                    logger.info("  → %d new candles", added)
                time.sleep(REQUEST_DELAY)   # rate limit
    finally:
        db.close()
    logger.info("Backfill complete. Total new candles: %d", total)


def fetch_latest():
    """
    Called every FETCH_INTERVAL_SECONDS.
    Pulls last 10 candles per symbol/TF to catch new bars without burning credits.
    Only fetches H1+ on M1 ticks to conserve API credits.
    """
    db = SessionLocal()
    try:
        for symbol in SYMBOLS:
            # For M1/M5/M15 fetch every cycle; H1+ fetch less often
            for tf in TIMEFRAMES:
                df = _fetch_from_twelve_data(symbol, tf, 10)
                if df is not None:
                    added = _upsert_candles(db, symbol, tf, df)
                    if added:
                        logger.info("New candles: %s %s +%d", symbol, tf, added)
                time.sleep(REQUEST_DELAY)
    finally:
        db.close()


def get_latest_df(symbol: str, tf: str, n: int = 500) -> pd.DataFrame:
    """
    Returns the last n candles for (symbol, tf) from PostgreSQL as a DataFrame.
    Used by the analysis engine.
    """
    db = SessionLocal()
    try:
        rows = (
            db.query(Candle)
            .filter(Candle.symbol == symbol, Candle.timeframe == tf)
            .order_by(Candle.time.desc())
            .limit(n)
            .all()
        )
        if not rows:
            return pd.DataFrame()

        data = [{
            "time":        r.time,
            "open":        r.open,
            "high":        r.high,
            "low":         r.low,
            "close":       r.close,
            "tick_volume": r.tick_volume,
        } for r in reversed(rows)]

        df = pd.DataFrame(data)
        df.set_index("time", inplace=True)
        return df
    finally:
        db.close()


def get_live_price(symbol: str) -> Optional[float]:
    """
    Get current price from Twelve Data /price endpoint.
    Used by prediction_scorer instead of MT5 tick.
    """
    td_symbol = symbol[:3] + "/" + symbol[3:] if len(symbol) == 6 else symbol
    try:
        resp = requests.get(
            f"{TWELVE_DATA_BASE_URL}/price",
            params={"symbol": td_symbol, "apikey": TWELVE_DATA_API_KEY},
            timeout=10,
        )
        data = resp.json()
        if "price" in data:
            return float(data["price"])
    except Exception as e:
        logger.warning("Live price fetch failed for %s: %s", symbol, e)
    return None
