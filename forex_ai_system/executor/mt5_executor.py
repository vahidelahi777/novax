"""
Trade Executor
───────────────
Paper mode (MODE=paper): logs trades to DB, no real orders sent.
Live mode  (MODE=live):  requires MT5 running on a Windows machine
                         accessible via network — placeholder for Phase 2.

On Linux VPS, MT5 direct API is unavailable.
For live trading, connect via a Windows MT5 bridge or use a broker REST API.
"""
import logging
from datetime import datetime
from typing import Optional

from config.settings import (
    AUTO_TRADE_SCORE, RISK_PERCENT, MAX_OPEN_TRADES,
    MAX_DAILY_LOSS_PCT, TRADING_MODE,
)
from data.database import Trade, Signal, SessionLocal
from notifications.telegram_bot import send_system_alert

logger = logging.getLogger(__name__)


# ── Paper trade helpers ────────────────────────────────────────────────────────

def _paper_open_count(db) -> int:
    return db.query(Trade).filter(Trade.status == "OPEN").count()


def _paper_symbol_open(db, symbol: str) -> bool:
    return db.query(Trade).filter(
        Trade.symbol == symbol, Trade.status == "OPEN"
    ).first() is not None


def _lot_size_estimate(entry: float, sl: float, balance: float = 10000) -> float:
    """Estimate lot size for paper trading display."""
    sl_dist = abs(entry - sl)
    if sl_dist == 0:
        return 0.01
    risk_amount = balance * (RISK_PERCENT / 100)
    # Simplified: 1 pip = 0.0001, standard lot = 100,000 units
    pip_value_per_lot = 10   # USD per pip for majors
    pips_sl = sl_dist / 0.0001
    lot = risk_amount / (pips_sl * pip_value_per_lot)
    return round(max(0.01, min(lot, 10.0)), 2)


def _save_trade(signal_id, symbol, direction, lot, entry, sl, tp1,
                ticket=None, status="OPEN", comment="") -> None:
    db = SessionLocal()
    try:
        t = Trade(
            signal_id=signal_id,
            ticket=ticket,
            symbol=symbol,
            direction=direction,
            lot_size=lot,
            open_price=entry,
            sl=sl,
            tp1=tp1,
            opened_at=datetime.utcnow(),
            status=status,
            comment=comment,
        )
        db.add(t)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# ── Main executor ──────────────────────────────────────────────────────────────

def execute_signal(signal: dict) -> bool:
    """
    Execute a signal as paper trade or live trade depending on MODE.
    Returns True if trade was recorded/placed.
    """
    score = signal.get("score", 0)
    if score < AUTO_TRADE_SCORE:
        return False

    db = SessionLocal()
    try:
        if _paper_open_count(db) >= MAX_OPEN_TRADES:
            logger.warning("Max open trades reached")
            return False
        if _paper_symbol_open(db, signal["symbol"]):
            logger.info("Already open position on %s", signal["symbol"])
            return False
    finally:
        db.close()

    symbol    = signal["symbol"]
    direction = signal["direction"]
    entry     = signal["entry"]
    sl        = signal["sl"]
    tp1       = signal["tp1"]
    lot       = _lot_size_estimate(entry, sl)

    if TRADING_MODE == "paper":
        _save_trade(
            signal_id=signal.get("id"),
            symbol=symbol, direction=direction,
            lot=lot, entry=entry, sl=sl, tp1=tp1,
            ticket=None, status="OPEN",
            comment=f"PAPER | score={score:.0f}",
        )
        send_system_alert(
            f"📋 PAPER TRADE OPENED\n"
            f"{direction} {symbol} | lot={lot:.2f}\n"
            f"Entry={entry} | SL={sl} | TP={tp1}\n"
            f"Score: {score:.1f}"
        )
        logger.info("Paper trade opened: %s %s entry=%s", direction, symbol, entry)
        return True

    elif TRADING_MODE == "live":
        # Phase 2: implement broker REST API or MT5 Windows bridge here
        send_system_alert(
            "⚠️ Live trading not yet configured on this server.\n"
            "Set MODE=paper or connect a Windows MT5 bridge."
        )
        logger.warning("Live trading called but not configured on Linux VPS")
        return False

    return False


def close_all_trades():
    """Mark all open paper trades as closed (emergency stop)."""
    db = SessionLocal()
    try:
        open_trades = db.query(Trade).filter(Trade.status == "OPEN").all()
        for t in open_trades:
            t.status     = "CLOSED"
            t.closed_at  = datetime.utcnow()
            t.comment    = (t.comment or "") + " | EMERGENCY CLOSE"
        db.commit()
        count = len(open_trades)
    finally:
        db.close()
    send_system_alert(f"🛑 Emergency close: {count} paper trades closed.")
    logger.info("Emergency close: %d trades closed", count)
