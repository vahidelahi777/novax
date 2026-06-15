"""
MT5 Data Fetcher
────────────────
• Connects to MetaTrader 5 terminal via the official Python API
• Backfills historical OHLCV candles into PostgreSQL on first run
• Incrementally appends only new candles on subsequent runs
• Exposes get_latest_df() for the analysis engine
"""
import logging
from datetime import datetime, timezone
from typing import Optional

import pandas as pd
import MetaTrader5 as mt5
from sqlalchemy.orm import Session

from config.settings import (
    MT5_LOGIN, MT5_PASSWORD, MT5_SERVER, MT5_PATH,
    SYMBOLS, TIMEFRAMES, BACKFILL_BARS,
)
from data.database import Candle, SessionLocal

logger = logging.getLogger(__name__)

# ── MT5 timeframe string → constant ───────────────────────────────────────────
TF_MAP = {
    "M1":  mt5.TIMEFRAME_M1,
    "M5":  mt5.TIMEFRAME_M5,
    "M15": mt5.TIMEFRAME_M15,
    "H1":  mt5.TIMEFRAME_H1,
    "H4":  mt5.TIMEFRAME_H4,
    "D1":  mt5.TIMEFRAME_D1,
    "W1":  mt5.TIMEFRAME_W1,
}

_connected = False


def connect_mt5() -> bool:
    """Initialise and login to MT5 terminal. Returns True on success."""
    global _connected
    if _connected:
        return True

    kwargs = {}
    if MT5_PATH:
        kwargs["path"] = MT5_PATH

    if not mt5.initialize(**kwargs):
        logger.error("MT5 initialize() failed: %s", mt5.last_error())
        return False

    if MT5_LOGIN:
        ok = mt5.login(MT5_LOGIN, password=MT5_PASSWORD, server=MT5_SERVER)
        if not ok:
            logger.error("MT5 login failed: %s", mt5.last_error())
            mt5.shutdown()
            return False

    _connected = True
    acc = mt5.account_info()
    logger.info("Connected to MT5 | account=%s server=%s", acc.login, acc.server)
    return True


def disconnect_mt5():
    global _connected
    mt5.shutdown()
    _connected = False


def _fetch_from_mt5(symbol: str, tf: str, n_bars: int) -> Optional[pd.DataFrame]:
    """Pull last n_bars candles from MT5. Returns DataFrame or None."""
    mt5_tf = TF_MAP.get(tf)
    if mt5_tf is None:
        logger.warning("Unknown timeframe: %s", tf)
        return None

    rates = mt5.copy_rates_from_pos(symbol, mt5_tf, 0, n_bars)
    if rates is None or len(rates) == 0:
        logger.warning("No data for %s %s: %s", symbol, tf, mt5.last_error())
        return None

    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
    df.rename(columns={"tick_volume": "tick_volume"}, inplace=True)
    return df


def _last_stored_time(db: Session, symbol: str, tf: str) -> Optional[datetime]:
    row = (
        db.query(Candle.time)
        .filter(Candle.symbol == symbol, Candle.timeframe == tf)
        .order_by(Candle.time.desc())
        .first()
    )
    return row[0] if row else None


def _upsert_candles(db: Session, symbol: str, tf: str, df: pd.DataFrame):
    """Insert candles that don't already exist (on conflict ignore)."""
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
                spread=row.get("spread", 0),
                real_volume=row.get("real_volume", 0),
            ))
            new += 1
    if new:
        db.commit()
    return new


def backfill_all():
    """
    Called once at startup.
    For every symbol/TF, fetches BACKFILL_BARS candles and stores them.
    """
    if not connect_mt5():
        raise RuntimeError("Cannot connect to MT5 for backfill")

    db = SessionLocal()
    try:
        for symbol in SYMBOLS:
            for tf in TIMEFRAMES:
                n = BACKFILL_BARS.get(tf, 1000)
                df = _fetch_from_mt5(symbol, tf, n)
                if df is None:
                    continue
                added = _upsert_candles(db, symbol, tf, df)
                logger.info("Backfill %s %s → %d new candles", symbol, tf, added)
    finally:
        db.close()


def fetch_latest():
    """
    Called every FETCH_INTERVAL_SECONDS.
    Fetches only the last 200 bars per symbol/TF to append new candles.
    """
    if not connect_mt5():
        logger.error("MT5 not connected, skipping fetch")
        return

    db = SessionLocal()
    try:
        for symbol in SYMBOLS:
            for tf in TIMEFRAMES:
                df = _fetch_from_mt5(symbol, tf, 200)
                if df is None:
                    continue
                added = _upsert_candles(db, symbol, tf, df)
                if added:
                    logger.debug("New candles: %s %s +%d", symbol, tf, added)
    finally:
        db.close()


def get_latest_df(symbol: str, tf: str, n: int = 500) -> pd.DataFrame:
    """
    Returns the last n candles for (symbol, tf) as a DataFrame.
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
