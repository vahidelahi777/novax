"""
Prediction Scorer (Background Job)
────────────────────────────────────
Runs every SCORE_INTERVAL_SECONDS.
For every OPEN prediction, fetches the latest live price from MT5
and evaluates whether TP1/TP2/TP3 or SL has been hit.

Win logic:
  • If any TP is hit  → WIN (or PARTIAL if SL also closed part)
  • If SL is hit first → LOSS
  • If signal is > 48h old with no resolution → EXPIRED
"""
import logging
from datetime import datetime, timedelta
from typing import Optional

import MetaTrader5 as mt5

from config.settings import SYMBOLS
from data.database import Signal, Prediction, SessionLocal
from notifications.telegram_bot import send_prediction_update
from data.fetcher import connect_mt5

logger = logging.getLogger(__name__)

EXPIRY_HOURS = 48   # signals expire after this many hours if not resolved


def _live_price(symbol: str) -> Optional[float]:
    """Get current bid price from MT5 for a symbol."""
    try:
        tick = mt5.symbol_info_tick(symbol)
        if tick:
            return tick.bid
    except Exception as e:
        logger.warning("Cannot get price for %s: %s", symbol, e)
    return None


def _evaluate_prediction(pred: Prediction, signal: Signal,
                          current_price: float) -> Optional[str]:
    """
    Determine if the prediction should be resolved.
    Returns new status string or None if still open.
    """
    direction = signal.direction
    sl   = signal.sl
    tp1  = signal.tp1
    tp2  = signal.tp2 or tp1
    tp3  = signal.tp3 or tp2

    if direction == "BUY":
        if current_price <= sl:
            return "LOSS"
        if current_price >= tp3:
            return "WIN", 3
        if current_price >= tp2:
            return "WIN", 2
        if current_price >= tp1:
            return "WIN", 1
    else:   # SELL
        if current_price >= sl:
            return "LOSS"
        if current_price <= tp3:
            return "WIN", 3
        if current_price <= tp2:
            return "WIN", 2
        if current_price <= tp1:
            return "WIN", 1

    # Check expiry
    age = datetime.utcnow() - signal.created_at
    if age > timedelta(hours=EXPIRY_HOURS):
        return "EXPIRED", 0

    return None   # still open


def _calc_pips(signal: Signal, close_price: float) -> float:
    from analysis.signal_generator import PIP_SIZES
    pip = PIP_SIZES.get(signal.symbol, 0.0001)
    diff = close_price - signal.entry
    return (diff if signal.direction == "BUY" else -diff) / pip


def _calc_rr(signal: Signal, close_price: float) -> float:
    sl_dist = abs(signal.entry - signal.sl)
    if sl_dist == 0:
        return 0
    pnl_dist = abs(close_price - signal.entry)
    rr = pnl_dist / sl_dist
    # negative if loss
    if (signal.direction == "BUY" and close_price < signal.entry) or \
       (signal.direction == "SELL" and close_price > signal.entry):
        rr = -rr
    return round(rr, 2)


def score_open_predictions():
    """
    Main job: iterate open predictions, update resolved ones, send Telegram updates.
    """
    if not connect_mt5():
        logger.warning("MT5 not connected — skipping prediction scoring")
        return

    db = SessionLocal()
    try:
        open_preds = (
            db.query(Prediction)
            .filter(Prediction.status == "OPEN")
            .all()
        )

        resolved = 0
        for pred in open_preds:
            signal = db.query(Signal).filter(Signal.id == pred.signal_id).first()
            if not signal:
                continue

            price = _live_price(signal.symbol)
            if price is None:
                continue

            # Track best price
            if signal.direction == "BUY":
                if pred.max_price is None or price > pred.max_price:
                    pred.max_price = price
            else:
                if pred.max_price is None or price < pred.max_price:
                    pred.max_price = price

            result = _evaluate_prediction(pred, signal, price)
            if result is None:
                db.commit()
                continue

            if isinstance(result, tuple):
                new_status, tp_hit = result
            else:
                new_status = result
                tp_hit = 0

            pred.status       = new_status
            pred.tp_hit       = tp_hit
            pred.sl_hit       = (new_status == "LOSS")
            pred.evaluated_at = datetime.utcnow()
            pred.close_price  = price
            pred.pips_gained  = _calc_pips(signal, price)
            pred.rr_achieved  = _calc_rr(signal, price)

            db.commit()
            resolved += 1

            # Telegram update
            try:
                send_prediction_update(
                    signal={
                        "id": signal.id, "symbol": signal.symbol,
                        "direction": signal.direction,
                    },
                    prediction={
                        "status": pred.status, "tp_hit": pred.tp_hit,
                        "pips_gained": pred.pips_gained,
                        "rr_achieved": pred.rr_achieved,
                    },
                )
            except Exception as e:
                logger.error("Telegram update failed: %s", e)

        if resolved:
            logger.info("Scored %d predictions", resolved)

    finally:
        db.close()


def daily_summary():
    """Generate and send daily P&L summary via Telegram."""
    from notifications.telegram_bot import send_daily_summary
    from sqlalchemy import func

    db = SessionLocal()
    try:
        since = datetime.utcnow() - timedelta(hours=24)
        preds = (
            db.query(Prediction)
            .filter(Prediction.evaluated_at >= since,
                    Prediction.status != "OPEN")
            .all()
        )

        wins    = sum(1 for p in preds if p.status == "WIN")
        losses  = sum(1 for p in preds if p.status == "LOSS")
        partial = sum(1 for p in preds if p.status == "PARTIAL")
        total_pips = sum(p.pips_gained or 0 for p in preds)
        rr_values  = [p.rr_achieved for p in preds if p.rr_achieved]
        avg_rr = sum(rr_values) / len(rr_values) if rr_values else 0

        send_daily_summary(wins, losses, partial, avg_rr, total_pips)
    finally:
        db.close()
