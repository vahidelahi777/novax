"""
Signal Generator
─────────────────
• Runs across all (symbol, timeframe) pairs
• Computes entry / SL / TP levels using ATR-based calculation
• Stores Signal records in PostgreSQL
• Returns list of new signals for the notification module
"""
import json
import logging
import math
from datetime import datetime
from typing import List, Optional

import pandas as pd

from config.settings import (
    SYMBOLS, TIMEFRAMES, MIN_SIGNAL_SCORE,
    DEFAULT_RR_TP1, DEFAULT_RR_TP2, DEFAULT_RR_TP3,
)
from data.fetcher import get_latest_df
from data.database import Signal, Prediction, SessionLocal
from analysis.indicators import add_all
from analysis.strategy import decide_direction

logger = logging.getLogger(__name__)

# Pip value per symbol (approximate, used for SL display)
PIP_SIZES = {
    "EURUSD": 0.0001, "GBPUSD": 0.0001, "AUDUSD": 0.0001,
    "USDCAD": 0.0001, "USDCHF": 0.0001, "NZDUSD": 0.0001,
    "USDJPY": 0.01,
    "XAUUSD": 0.1,   "XAGUSD": 0.001,
}


def _pip(symbol: str) -> float:
    return PIP_SIZES.get(symbol, 0.0001)


def _atr_value(df: pd.DataFrame) -> float:
    col = "ATRr_14"
    if col in df.columns:
        val = df[col].dropna()
        if not val.empty:
            return val.iloc[-1]
    # fallback: 14-bar average true range manual
    highs  = df["high"].values
    lows   = df["low"].values
    closes = df["close"].values
    trs = [
        max(highs[i] - lows[i],
            abs(highs[i] - closes[i-1]),
            abs(lows[i]  - closes[i-1]))
        for i in range(1, min(15, len(df)))
    ]
    return sum(trs) / len(trs) if trs else 0.0


def _calc_levels(direction: str, entry: float, atr: float,
                 symbol: str) -> dict:
    """
    ATR-based SL and R:R TP levels.
    SL = 1.5 × ATR, TP1-3 at DEFAULT_RR ratios.
    """
    sl_dist = atr * 1.5
    pip     = _pip(symbol)

    if direction == "BUY":
        sl  = entry - sl_dist
        tp1 = entry + sl_dist * DEFAULT_RR_TP1
        tp2 = entry + sl_dist * DEFAULT_RR_TP2
        tp3 = entry + sl_dist * DEFAULT_RR_TP3
    else:
        sl  = entry + sl_dist
        tp1 = entry - sl_dist * DEFAULT_RR_TP1
        tp2 = entry - sl_dist * DEFAULT_RR_TP2
        tp3 = entry - sl_dist * DEFAULT_RR_TP3

    sl_pips = sl_dist / pip

    return {
        "sl": round(sl, 5), "tp1": round(tp1, 5),
        "tp2": round(tp2, 5), "tp3": round(tp3, 5),
        "sl_pips": round(sl_pips, 1),
    }


def _generate_for_pair(symbol: str, tf: str) -> Optional[dict]:
    """
    Full pipeline for one (symbol, timeframe) combination.
    Returns signal dict if score ≥ MIN_SIGNAL_SCORE, else None.
    """
    df = get_latest_df(symbol, tf, n=500)
    if df.empty or len(df) < 210:
        return None

    df = add_all(df)
    direction, score, reasons = decide_direction(df)

    if score < MIN_SIGNAL_SCORE:
        return None

    entry = float(df["close"].iloc[-1])
    atr   = _atr_value(df)
    if atr == 0 or math.isnan(atr):
        return None

    levels = _calc_levels(direction, entry, atr, symbol)

    return {
        "symbol":    symbol,
        "timeframe": tf,
        "direction": direction,
        "score":     score,
        "entry":     round(entry, 5),
        "reasoning": "; ".join(reasons),
        "strategies": json.dumps(reasons),
        **levels,
    }


def _save_signal(sig: dict) -> Signal:
    """Persist signal + create open prediction record."""
    db = SessionLocal()
    try:
        s = Signal(
            symbol=sig["symbol"], timeframe=sig["timeframe"],
            direction=sig["direction"], score=sig["score"],
            entry=sig["entry"], sl=sig["sl"],
            tp1=sig["tp1"], tp2=sig["tp2"], tp3=sig["tp3"],
            sl_pips=sig["sl_pips"],
            reasoning=sig["reasoning"],
            strategies=sig["strategies"],
            created_at=datetime.utcnow(),
        )
        db.add(s)
        db.flush()

        p = Prediction(signal_id=s.id, status="OPEN", created_at=datetime.utcnow())
        db.add(p)
        db.commit()
        db.refresh(s)
        return s
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def run_analysis() -> List[dict]:
    """
    Run analysis for all (symbol, timeframe) pairs.
    Returns list of new signal dicts (with DB id) to be notified.
    """
    new_signals = []

    for symbol in SYMBOLS:
        for tf in TIMEFRAMES:
            try:
                result = _generate_for_pair(symbol, tf)
                if result:
                    saved = _save_signal(result)
                    result["id"] = saved.id
                    new_signals.append(result)
                    logger.info(
                        "✅ Signal: %s %s %s score=%.1f",
                        symbol, tf, result["direction"], result["score"]
                    )
            except Exception as e:
                logger.error("Error analysing %s %s: %s", symbol, tf, e, exc_info=True)

    return new_signals
