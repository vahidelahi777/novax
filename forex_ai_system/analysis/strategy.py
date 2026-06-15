"""
Multi-Strategy Confluence Scorer
──────────────────────────────────
Combines signals from 6 strategy families into a weighted 0-100 score.
Strategy weights are calibrated for professional FX / Gold trading.

Strategy families & weights:
  1. ICT / SMC           → 30 pts  (highest — institutional grade)
  2. Trend (EMA stack)   → 20 pts
  3. MACD + ADX          → 15 pts
  4. RSI + Stochastic    → 15 pts
  5. Bollinger / Keltner → 10 pts
  6. Fibonacci + Pivot   → 10 pts

A signal needs ≥ 65 pts to be published; ≥ 82 pts to auto-trade.
"""
import logging
import math
from typing import Tuple

import numpy as np
import pandas as pd

from analysis.smc_engine import get_smc_context

logger = logging.getLogger(__name__)


# ── Column safe-get ────────────────────────────────────────────────────────────

def _col(df: pd.DataFrame, col: str, default=np.nan):
    """Return last value of column, or default if missing/NaN."""
    if col not in df.columns:
        return default
    val = df[col].dropna()
    return val.iloc[-1] if not val.empty else default


# ── Strategy scorers ───────────────────────────────────────────────────────────

def _score_smc(df: pd.DataFrame, direction: str) -> Tuple[float, list]:
    """ICT/SMC confluence — up to 30 pts."""
    ctx = get_smc_context(df)
    score = 0.0
    reasons = []

    if direction == "BUY":
        if ctx["bullish_fvg"]:
            score += 8;  reasons.append("Bullish FVG nearby")
        if ctx["bullish_ob"]:
            score += 8;  reasons.append("Price at Bullish OB")
        if ctx["bos_bullish"]:
            score += 6;  reasons.append("Bullish BOS")
        if ctx["choch_bullish"]:
            score += 5;  reasons.append("CHOCH → Bullish reversal")
        if ctx["zone"] == "DISCOUNT":
            score += 3;  reasons.append("Price in Discount zone")
        if ctx["liquidity_above"]:
            score += 0   # liquidity above is target, neutral for entry
    else:  # SELL
        if ctx["bearish_fvg"]:
            score += 8;  reasons.append("Bearish FVG nearby")
        if ctx["bearish_ob"]:
            score += 8;  reasons.append("Price at Bearish OB")
        if ctx["bos_bearish"]:
            score += 6;  reasons.append("Bearish BOS")
        if ctx["choch_bearish"]:
            score += 5;  reasons.append("CHOCH → Bearish reversal")
        if ctx["zone"] == "PREMIUM":
            score += 3;  reasons.append("Price in Premium zone")

    return min(score, 30.0), reasons


def _score_ema_trend(df: pd.DataFrame, direction: str) -> Tuple[float, list]:
    """EMA 9/21/50/200 alignment — up to 20 pts."""
    e9   = _col(df, "EMA_9")
    e21  = _col(df, "EMA_21")
    e50  = _col(df, "EMA_50")
    e200 = _col(df, "EMA_200")
    close = _col(df, "close")

    if any(math.isnan(v) for v in [e9, e21, e50, e200, close]):
        return 0, []

    score = 0.0
    reasons = []

    if direction == "BUY":
        if e9 > e21:   score += 5;  reasons.append("EMA9 > EMA21")
        if e21 > e50:  score += 5;  reasons.append("EMA21 > EMA50")
        if e50 > e200: score += 5;  reasons.append("EMA50 > EMA200 (bull trend)")
        if close > e200: score += 5; reasons.append("Price above EMA200")
    else:
        if e9 < e21:   score += 5;  reasons.append("EMA9 < EMA21")
        if e21 < e50:  score += 5;  reasons.append("EMA21 < EMA50")
        if e50 < e200: score += 5;  reasons.append("EMA50 < EMA200 (bear trend)")
        if close < e200: score += 5; reasons.append("Price below EMA200")

    return min(score, 20.0), reasons


def _score_macd_adx(df: pd.DataFrame, direction: str) -> Tuple[float, list]:
    """MACD + ADX momentum — up to 15 pts."""
    macd   = _col(df, "MACD_12_26_9")
    macdh  = _col(df, "MACDh_12_26_9")
    macds  = _col(df, "MACDs_12_26_9")
    adx    = _col(df, "ADX_14")

    score = 0.0
    reasons = []

    if not math.isnan(macd) and not math.isnan(macds):
        if direction == "BUY":
            if macd > macds:  score += 4;  reasons.append("MACD > Signal (bullish)")
            if macdh > 0:     score += 3;  reasons.append("MACD histogram positive")
            if macd > 0:      score += 2;  reasons.append("MACD above zero line")
        else:
            if macd < macds:  score += 4;  reasons.append("MACD < Signal (bearish)")
            if macdh < 0:     score += 3;  reasons.append("MACD histogram negative")
            if macd < 0:      score += 2;  reasons.append("MACD below zero line")

    if not math.isnan(adx):
        if adx > 25:   score += 4;  reasons.append(f"Strong trend ADX={adx:.1f}")
        elif adx > 20: score += 2;  reasons.append(f"Emerging trend ADX={adx:.1f}")

    return min(score, 15.0), reasons


def _score_rsi_stoch(df: pd.DataFrame, direction: str) -> Tuple[float, list]:
    """RSI + Stochastic momentum — up to 15 pts."""
    rsi   = _col(df, "RSI_14")
    stk   = _col(df, "STOCHk_14_3_3")
    std   = _col(df, "STOCHd_14_3_3")
    willr = _col(df, "WILLR_14")
    mfi   = _col(df, "MFI_14")

    score = 0.0
    reasons = []

    if not math.isnan(rsi):
        if direction == "BUY":
            if 40 <= rsi <= 60:   score += 3;  reasons.append(f"RSI neutral bullish ({rsi:.1f})")
            elif rsi < 40:        score += 5;  reasons.append(f"RSI oversold ({rsi:.1f})")
            if rsi > 50:          score += 2
        else:
            if 40 <= rsi <= 60:   score += 3;  reasons.append(f"RSI neutral bearish ({rsi:.1f})")
            elif rsi > 60:        score += 5;  reasons.append(f"RSI overbought ({rsi:.1f})")
            if rsi < 50:          score += 2

    if not math.isnan(stk) and not math.isnan(std):
        if direction == "BUY":
            if stk > std and stk < 20: score += 4; reasons.append("Stoch oversold crossover")
            elif stk > std:            score += 2; reasons.append("Stoch bullish crossover")
        else:
            if stk < std and stk > 80: score += 4; reasons.append("Stoch overbought crossover")
            elif stk < std:            score += 2; reasons.append("Stoch bearish crossover")

    if not math.isnan(willr):
        if direction == "BUY" and willr < -80:
            score += 2; reasons.append("Williams %R oversold")
        elif direction == "SELL" and willr > -20:
            score += 2; reasons.append("Williams %R overbought")

    return min(score, 15.0), reasons


def _score_bollinger_keltner(df: pd.DataFrame, direction: str) -> Tuple[float, list]:
    """Bollinger Band squeeze + Keltner breakout — up to 10 pts."""
    bbu  = _col(df, "BBU_20_2.0")
    bbl  = _col(df, "BBL_20_2.0")
    bbm  = _col(df, "BBM_20_2.0")
    bbp  = _col(df, "BBP_20_2.0")
    close = _col(df, "close")

    score = 0.0
    reasons = []

    if not any(math.isnan(v) for v in [bbu, bbl, bbm, bbp, close]):
        if direction == "BUY":
            if bbp < 0.2:      score += 5;  reasons.append("Price at lower BB (oversold)")
            elif bbp < 0.35:   score += 2;  reasons.append("Price near lower BB")
            if close > bbm:    score += 3;  reasons.append("Price above BB mid")
        else:
            if bbp > 0.8:      score += 5;  reasons.append("Price at upper BB (overbought)")
            elif bbp > 0.65:   score += 2;  reasons.append("Price near upper BB")
            if close < bbm:    score += 3;  reasons.append("Price below BB mid")

    return min(score, 10.0), reasons


def _score_fibonacci_pivot(df: pd.DataFrame, direction: str) -> Tuple[float, list]:
    """Fibonacci retracement + pivot S/R proximity — up to 10 pts."""
    close  = _col(df, "close")
    fib382 = _col(df, "fib_382")
    fib500 = _col(df, "fib_500")
    fib618 = _col(df, "fib_618")
    s1     = _col(df, "s1")
    r1     = _col(df, "r1")
    pivot  = _col(df, "pivot")

    score = 0.0
    reasons = []

    tol = 0.002   # 0.2% proximity tolerance

    if not math.isnan(close):
        if not math.isnan(fib618):
            if abs(close - fib618) / close < tol:
                score += 4
                reasons.append(f"Price at 61.8% Fibonacci")
        if not math.isnan(fib382):
            if abs(close - fib382) / close < tol:
                score += 3
                reasons.append(f"Price at 38.2% Fibonacci")
        if not math.isnan(fib500):
            if abs(close - fib500) / close < tol:
                score += 2
                reasons.append(f"Price at 50% Fibonacci")

        if direction == "BUY" and not math.isnan(s1):
            if abs(close - s1) / close < tol:
                score += 3; reasons.append("Price bouncing off S1 pivot")
        if direction == "SELL" and not math.isnan(r1):
            if abs(close - r1) / close < tol:
                score += 3; reasons.append("Price rejecting R1 pivot")

    return min(score, 10.0), reasons


# ── Main entry point ───────────────────────────────────────────────────────────

def compute_signal_score(df: pd.DataFrame, direction: str) -> Tuple[float, list]:
    """
    Compute 0-100 confluence score for a given direction ('BUY' or 'SELL').

    Returns:
        (score: float, reasons: list[str])
    """
    if df.empty or len(df) < 30:
        return 0.0, ["Insufficient data"]

    s1, r1 = _score_smc(df, direction)
    s2, r2 = _score_ema_trend(df, direction)
    s3, r3 = _score_macd_adx(df, direction)
    s4, r4 = _score_rsi_stoch(df, direction)
    s5, r5 = _score_bollinger_keltner(df, direction)
    s6, r6 = _score_fibonacci_pivot(df, direction)

    total   = s1 + s2 + s3 + s4 + s5 + s6
    reasons = r1 + r2 + r3 + r4 + r5 + r6

    logger.debug(
        "Score %s %.1f | SMC=%.0f EMA=%.0f MACD=%.0f RSI=%.0f BB=%.0f Fib=%.0f",
        direction, total, s1, s2, s3, s4, s5, s6,
    )

    return round(total, 2), reasons


def decide_direction(df: pd.DataFrame) -> Tuple[str, float, list]:
    """
    Score both BUY and SELL, return the stronger one.
    Returns: (direction, score, reasons)
    """
    buy_score,  buy_reasons  = compute_signal_score(df, "BUY")
    sell_score, sell_reasons = compute_signal_score(df, "SELL")

    if buy_score >= sell_score:
        return "BUY", buy_score, buy_reasons
    else:
        return "SELL", sell_score, sell_reasons
