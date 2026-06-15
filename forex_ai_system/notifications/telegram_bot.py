"""
Telegram Notification Module
─────────────────────────────
Sends formatted signal alerts and prediction outcome updates.
Requires python-telegram-bot v20+ (async).
For VPS/background use we use the synchronous requests approach to keep
it simple and dependency-light (no asyncio event loop needed).
"""
import logging
import requests
from datetime import datetime
from typing import Optional

from config.settings import TELEGRAM_TOKEN, TELEGRAM_CHAT_ID

logger = logging.getLogger(__name__)

BASE_URL = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"

DIRECTION_EMOJI = {"BUY": "🟢", "SELL": "🔴"}
SCORE_BADGE = {
    (82, 101): "🔥 ULTRA HIGH CONFIDENCE",
    (70,  82): "⭐ HIGH CONFIDENCE",
    (65,  70): "✅ MODERATE CONFIDENCE",
}


def _score_badge(score: float) -> str:
    for (lo, hi), label in SCORE_BADGE.items():
        if lo <= score < hi:
            return label
    return "📊 SIGNAL"


def _send(text: str, parse_mode: str = "HTML") -> bool:
    """Low-level send to Telegram chat."""
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        logger.warning("Telegram not configured — message skipped")
        return False
    try:
        resp = requests.post(
            f"{BASE_URL}/sendMessage",
            json={"chat_id": TELEGRAM_CHAT_ID, "text": text, "parse_mode": parse_mode},
            timeout=10,
        )
        if not resp.ok:
            logger.error("Telegram error: %s", resp.text)
            return False
        return True
    except Exception as e:
        logger.error("Telegram send failed: %s", e)
        return False


def send_signal(signal: dict) -> bool:
    """
    Format and send a new trading signal.

    signal dict keys: symbol, timeframe, direction, score,
                      entry, sl, tp1, tp2, tp3, sl_pips, reasoning, id
    """
    d   = signal["direction"]
    sym = signal["symbol"]
    tf  = signal["timeframe"]
    sc  = signal["score"]
    emj = DIRECTION_EMOJI.get(d, "📌")
    badge = _score_badge(sc)

    reasons_text = ""
    if signal.get("reasoning"):
        bullets = [f"  • {r}" for r in signal["reasoning"].split("; ")[:8]]
        reasons_text = "\n" + "\n".join(bullets)

    msg = (
        f"{emj} <b>{badge}</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"<b>Pair:</b>      {sym}\n"
        f"<b>Direction:</b> {d}\n"
        f"<b>Timeframe:</b> {tf}\n"
        f"<b>Score:</b>     {sc:.1f}/100\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"<b>Entry:</b>  {signal['entry']}\n"
        f"<b>SL:</b>     {signal['sl']}  ({signal.get('sl_pips', '?')} pips)\n"
        f"<b>TP1:</b>    {signal['tp1']}  (R:R {1.5})\n"
        f"<b>TP2:</b>    {signal['tp2']}  (R:R {2.5})\n"
        f"<b>TP3:</b>    {signal['tp3']}  (R:R {4.0})\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"<b>Confluence:</b>{reasons_text}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"🕐 {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} UTC  |  #ID{signal.get('id','?')}"
    )

    return _send(msg)


def send_prediction_update(signal: dict, prediction: dict) -> bool:
    """Send outcome update when a prediction is resolved."""
    d      = signal["direction"]
    sym    = signal["symbol"]
    status = prediction["status"]
    tp_hit = prediction.get("tp_hit", 0)
    pips   = prediction.get("pips_gained", 0)
    rr     = prediction.get("rr_achieved", 0)

    status_map = {
        "WIN":     "✅ WINNER",
        "PARTIAL": "🔶 PARTIAL WIN",
        "LOSS":    "❌ STOPPED OUT",
        "EXPIRED": "⏰ EXPIRED",
    }
    label = status_map.get(status, status)

    tp_text = ""
    if tp_hit == 1:   tp_text = "TP1 reached"
    elif tp_hit == 2: tp_text = "TP1 + TP2 reached"
    elif tp_hit == 3: tp_text = "TP1 + TP2 + TP3 reached 🎯"

    msg = (
        f"<b>{label}</b> — {sym} {d}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"<b>Pips:</b>        {pips:+.1f}\n"
        f"<b>R:R achieved:</b> {rr:.2f}\n"
        f"<b>TP hit:</b>      {tp_text or 'None'}\n"
        f"<b>Signal #ID:</b>  {signal.get('id', '?')}\n"
        f"🕐 {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} UTC"
    )
    return _send(msg)


def send_system_alert(text: str) -> bool:
    """Generic system message (startup, error, daily summary)."""
    msg = f"⚙️ <b>SYSTEM</b>\n{text}\n🕐 {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} UTC"
    return _send(msg)


def send_daily_summary(wins: int, losses: int, partial: int,
                       avg_rr: float, total_pips: float) -> bool:
    """Daily performance summary."""
    winrate = 100 * wins / max(wins + losses + partial, 1)
    msg = (
        f"📊 <b>DAILY SUMMARY</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"<b>Wins:</b>     {wins}\n"
        f"<b>Losses:</b>   {losses}\n"
        f"<b>Partials:</b> {partial}\n"
        f"<b>Winrate:</b>  {winrate:.1f}%\n"
        f"<b>Avg R:R:</b>  {avg_rr:.2f}\n"
        f"<b>Total pips:</b> {total_pips:+.1f}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"🕐 {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} UTC"
    )
    return _send(msg)
