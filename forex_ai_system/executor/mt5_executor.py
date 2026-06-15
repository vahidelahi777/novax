"""
MT5 Trade Executor + Risk Manager
───────────────────────────────────
Receives a signal dict and places a real trade on MT5.

Safety layers:
  1. Score must be ≥ AUTO_TRADE_SCORE
  2. Open trades < MAX_OPEN_TRADES
  3. Daily loss < MAX_DAILY_LOSS_PCT
  4. Lot size calculated from RISK_PERCENT of balance / SL distance
  5. Duplicate guard — won't open same symbol twice
"""
import logging
import time
from datetime import datetime, timedelta
from typing import Optional

import MetaTrader5 as mt5

from config.settings import (
    AUTO_TRADE_SCORE, RISK_PERCENT, MAX_OPEN_TRADES, MAX_DAILY_LOSS_PCT
)
from data.database import Trade, Signal, SessionLocal
from data.fetcher import connect_mt5
from notifications.telegram_bot import send_system_alert

logger = logging.getLogger(__name__)

# MT5 order types
ORDER_TYPE = {"BUY": mt5.ORDER_TYPE_BUY, "SELL": mt5.ORDER_TYPE_SELL}
FILLING_MODE = mt5.ORDER_FILLING_IOC   # most brokers support this


# ── Risk calculations ──────────────────────────────────────────────────────────

def _lot_size(symbol: str, entry: float, sl: float,
              balance: float) -> float:
    """
    Calculate lot size so that a SL hit = RISK_PERCENT of balance.
    Formula: lot = (balance × risk%) / (SL_pips × pip_value_per_lot)
    For simplicity we use contract_size from symbol_info.
    """
    info = mt5.symbol_info(symbol)
    if info is None:
        logger.error("Symbol info not found: %s", symbol)
        return 0.01

    sl_dist = abs(entry - sl)                    # in price units
    # pip value per lot = (1 pip / price) × contract_size (for USD accounts)
    pip_size = info.point * 10                   # 1 pip in price
    pips_sl  = sl_dist / pip_size if pip_size else 0
    if pips_sl == 0:
        return 0.01

    # For USD account: pip_value_per_lot = pip_size × contract_size
    # Simplified for cross pairs — broker fills the rest
    risk_amount = balance * (RISK_PERCENT / 100)
    pip_value   = pip_size * info.trade_contract_size

    lot = risk_amount / (pips_sl * pip_value)
    lot = max(info.volume_min, min(lot, info.volume_max))
    # Round to nearest step
    step = info.volume_step
    lot  = round(round(lot / step) * step, 8)
    return max(info.volume_min, lot)


def _get_balance() -> float:
    acc = mt5.account_info()
    return acc.balance if acc else 0.0


def _daily_loss_pct() -> float:
    """Return % of starting balance lost today."""
    acc = mt5.account_info()
    if not acc:
        return 0.0
    # Today's closed trades P&L
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    deals = mt5.history_deals_get(today, datetime.now())
    if not deals:
        return 0.0
    pnl = sum(d.profit for d in deals if d.entry == mt5.DEAL_ENTRY_OUT)
    if pnl >= 0:
        return 0.0
    return abs(pnl) / acc.balance * 100


def _open_trade_count() -> int:
    positions = mt5.positions_get()
    return len(positions) if positions else 0


def _symbol_already_open(symbol: str) -> bool:
    positions = mt5.positions_get(symbol=symbol)
    return bool(positions)


# ── Trade placement ────────────────────────────────────────────────────────────

def _place_order(symbol: str, direction: str, lot: float,
                 entry: float, sl: float, tp: float,
                 comment: str = "AI_Signal") -> Optional[int]:
    """
    Send a market order to MT5.
    Returns MT5 ticket number on success, None on failure.
    """
    info = mt5.symbol_info(symbol)
    if info is None or not info.visible:
        mt5.symbol_select(symbol, True)
        time.sleep(0.5)
        info = mt5.symbol_info(symbol)

    if info is None:
        logger.error("Cannot get symbol info for %s", symbol)
        return None

    price = mt5.symbol_info_tick(symbol)
    if price is None:
        logger.error("No tick for %s", symbol)
        return None

    ask = price.ask
    bid = price.bid
    exec_price = ask if direction == "BUY" else bid

    request = {
        "action":       mt5.TRADE_ACTION_DEAL,
        "symbol":       symbol,
        "volume":       lot,
        "type":         ORDER_TYPE[direction],
        "price":        exec_price,
        "sl":           round(sl, info.digits),
        "tp":           round(tp, info.digits),
        "deviation":    20,
        "magic":        202500,
        "comment":      comment,
        "type_time":    mt5.ORDER_TIME_GTC,
        "type_filling": FILLING_MODE,
    }

    result = mt5.order_send(request)
    if result is None:
        logger.error("order_send returned None for %s", symbol)
        return None

    if result.retcode != mt5.TRADE_RETCODE_DONE:
        logger.error(
            "Order failed %s: retcode=%d comment=%s",
            symbol, result.retcode, result.comment
        )
        return None

    logger.info("Order placed %s %s lot=%.2f ticket=%d", direction, symbol, lot, result.order)
    return result.order


def _save_trade(signal_id: int, ticket: int, symbol: str,
                direction: str, lot: float, entry: float,
                sl: float, tp1: float) -> None:
    db = SessionLocal()
    try:
        t = Trade(
            signal_id=signal_id, ticket=ticket,
            symbol=symbol, direction=direction, lot_size=lot,
            open_price=entry, sl=sl, tp1=tp1,
            opened_at=datetime.utcnow(), status="OPEN",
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
    Top-level function: validate safety checks, place trade, save to DB.
    Returns True if trade was placed successfully.
    """
    if not connect_mt5():
        logger.error("MT5 not connected — cannot execute signal")
        return False

    score = signal.get("score", 0)
    if score < AUTO_TRADE_SCORE:
        logger.info("Score %.1f below AUTO_TRADE_SCORE %d — skip", score, AUTO_TRADE_SCORE)
        return False

    # Safety checks
    if _open_trade_count() >= MAX_OPEN_TRADES:
        logger.warning("Max open trades (%d) reached", MAX_OPEN_TRADES)
        send_system_alert(f"⚠️ Max open trades reached ({MAX_OPEN_TRADES}). Signal skipped.")
        return False

    daily_loss = _daily_loss_pct()
    if daily_loss >= MAX_DAILY_LOSS_PCT:
        logger.warning("Daily loss %.1f%% ≥ %.1f%% — halt", daily_loss, MAX_DAILY_LOSS_PCT)
        send_system_alert(f"🛑 Daily loss limit hit ({daily_loss:.1f}%). Trading paused.")
        return False

    symbol    = signal["symbol"]
    direction = signal["direction"]

    if _symbol_already_open(symbol):
        logger.info("Already have open position on %s — skip", symbol)
        return False

    balance = _get_balance()
    if balance == 0:
        return False

    lot    = _lot_size(symbol, signal["entry"], signal["sl"], balance)
    ticket = _place_order(
        symbol=symbol, direction=direction,
        lot=lot, entry=signal["entry"],
        sl=signal["sl"], tp=signal["tp1"],
        comment=f"AI#{signal.get('id','?')} s={score:.0f}",
    )

    if ticket:
        _save_trade(
            signal_id=signal.get("id"),
            ticket=ticket, symbol=symbol,
            direction=direction, lot=lot,
            entry=signal["entry"], sl=signal["sl"],
            tp1=signal["tp1"],
        )
        send_system_alert(
            f"🤖 AUTO TRADE PLACED\n"
            f"{direction} {symbol} | lot={lot:.2f} | "
            f"entry={signal['entry']} | SL={signal['sl']} | TP={signal['tp1']}\n"
            f"Score: {score:.1f} | Ticket: #{ticket}"
        )
        return True

    return False


# ── Close all trades (emergency) ───────────────────────────────────────────────

def close_all_trades():
    """Emergency close-all. Sends market close for every open position."""
    if not connect_mt5():
        return

    positions = mt5.positions_get()
    if not positions:
        return

    for pos in positions:
        direction = "SELL" if pos.type == mt5.ORDER_TYPE_BUY else "BUY"
        price = mt5.symbol_info_tick(pos.symbol)
        if not price:
            continue
        exec_price = price.bid if direction == "SELL" else price.ask
        info = mt5.symbol_info(pos.symbol)

        request = {
            "action":       mt5.TRADE_ACTION_DEAL,
            "symbol":       pos.symbol,
            "volume":       pos.volume,
            "type":         ORDER_TYPE[direction],
            "position":     pos.ticket,
            "price":        exec_price,
            "deviation":    20,
            "magic":        202500,
            "comment":      "AI_EMERGENCY_CLOSE",
            "type_time":    mt5.ORDER_TIME_GTC,
            "type_filling": FILLING_MODE,
        }
        result = mt5.order_send(request)
        if result and result.retcode == mt5.TRADE_RETCODE_DONE:
            logger.info("Closed position %d on %s", pos.ticket, pos.symbol)
        else:
            logger.error("Failed to close %d: %s", pos.ticket,
                         result.comment if result else "None")

    send_system_alert("🛑 EMERGENCY CLOSE executed — all positions closed.")
