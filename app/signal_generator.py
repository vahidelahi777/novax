"""
SIGNAL GENERATOR PRO — XAUUSD SCALPING MODEL
Strategy: EMA50 + Liquidity + SSL Flip + BOS + Rejection Candle + Volume + ATR
Author: NOVAX
Version: 7.0 — Professional Edition
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional, Dict, Literal, List
import pandas as pd

logger = logging.getLogger(__name__)

SignalSide = Literal["LONG", "SHORT", None]


# ============================================================
# RISK CONFIG
# ============================================================

@dataclass
class RiskConfig:
    atr_sl_multiplier: float = 1.5
    atr_tp1_multiplier: float = 2.0
    atr_tp2_multiplier: float = 3.0
    min_rr: float = 1.5
    min_bars: int = 80


# ============================================================
# MAIN SIGNAL GENERATOR PRO
# ============================================================

class SignalGeneratorPRO:

    def __init__(self, indicators, risk_config: Optional[RiskConfig] = None):
        self.ind = indicators
        self.cfg = risk_config or RiskConfig()

    # ---------------------------------------------------------
    # PUBLIC ENTRY
    # ---------------------------------------------------------

    def analyze(self, df: pd.DataFrame, symbol: str) -> Dict:
        """
        Returns: structured signal dict
        """
        try:
            if len(df) < self.cfg.min_bars:
                return self._empty("INSUFFICIENT_DATA")

            df = df.copy()
            df.columns = df.columns.str.lower()

            # Extract columns
            close = df["close"]
            high = df["high"]
            low = df["low"]
            volume = df["volume"] if "volume" in df else pd.Series([1]*len(df))

            # Indicators
            ema50 = self.ind.calculate_ema(close, 50)
            atr = self.ind.calculate_atr(high, low, close)

            ssl = self._ssl(df)
            liquidity = self._liquidity(df)
            rejection = self._rejection(df)
            bos = self._bos(df)
            vol = self._volume_confluence(close, volume)
            trend = self._ema_trend(close, ema50)

            # Build signal based on confluence
            return self._decision(
                close.iloc[-1],
                ema50.iloc[-1],
                atr.iloc[-1],
                trend,
                liquidity,
                ssl,
                rejection,
                bos,
                vol,
            )

        except Exception as e:
            logger.error(f"Error in PRO Signal Generator: {e}", exc_info=True)
            return self._empty("ERROR")

    # ============================================================
    # 🔵 MODULE 1 — EMA50 TREND
    # ============================================================

    def _ema_trend(self, close, ema50) -> str:
        if close.iloc[-1] > ema50.iloc[-1]:
            return "LONG"
        if close.iloc[-1] < ema50.iloc[-1]:
            return "SHORT"
        return None

    # ============================================================
    # 🔵 MODULE 2 — LIQUIDITY SWEEP
    # ============================================================

    def _liquidity(self, df) -> Dict:
        high = df["high"]
        low = df["low"]

        swing_high = high.iloc[-5:-1].max()
        swing_low = low.iloc[-5:-1].min()

        sweep_up = high.iloc[-1] > swing_high
        sweep_down = low.iloc[-1] < swing_low

        if sweep_up:
            return {"sweep": True, "type": "SHORT", "level": swing_high}

        if sweep_down:
            return {"sweep": True, "type": "LONG", "level": swing_low}

        return {"sweep": False}

    # ============================================================
    # 🔵 MODULE 3 — REJECTION CANDLE
    # ============================================================

    def _rejection(self, df) -> Dict:
        if len(df) < 2:
            return {"valid": False}

        o2, c2 = df["open"].iloc[-1], df["close"].iloc[-1]
        h2, l2 = df["high"].iloc[-1], df["low"].iloc[-1]

        body = abs(c2 - o2)
        range_ = h2 - l2

        # Hammer / Pinbar
        lower = min(c2, o2) - l2
        upper = h2 - max(c2, o2)

        # Bullish rejection
        if body < range_ * 0.3 and lower > body * 2:
            return {"valid": True, "dir": "LONG"}

        # Bearish rejection
        if body < range_ * 0.3 and upper > body * 2:
            return {"valid": True, "dir": "SHORT"}

        return {"valid": False}

    # ============================================================
    # 🔵 MODULE 4 — SSL FLIP
    # ============================================================

    def _ssl(self, df) -> Dict:
        close = df["close"]
        high = df["high"]
        low = df["low"]

        mid_high = high.rolling(10).max()
        mid_low = low.rolling(10).min()

        if close.iloc[-1] > mid_low.iloc[-1]:
            return {"valid": True, "dir": "LONG"}

        if close.iloc[-1] < mid_high.iloc[-1]:
            return {"valid": True, "dir": "SHORT"}

        return {"valid": False}

    # ============================================================
    # 🔵 MODULE 5 — BOS
    # ============================================================

    def _bos(self, df) -> Dict:
        high = df["high"]
        low = df["low"]

        last_high = high.iloc[-4:-1].max()
        last_low = low.iloc[-4:-1].min()

        if df["close"].iloc[-1] > last_high:
            return {"valid": True, "dir": "LONG"}

        if df["close"].iloc[-1] < last_low:
            return {"valid": True, "dir": "SHORT"}

        return {"valid": False}

    # ============================================================
    # 🔵 MODULE 6 — VOLUME POC CONFLUENCE
    # ============================================================

    def _volume_confluence(self, close, volume) -> Dict:
        avg_vol = volume.tail(10).mean()
        now_vol = volume.iloc[-1]
        strong = now_vol > avg_vol * 1.2

        return {"valid": strong}

    # ============================================================
    # 🔵 DECISION ENGINE
    # ============================================================

    def _decision(
        self, price, ema50, atr, trend, liq, ssl, rej, bos, vol
    ) -> Dict:

        if not liq["sweep"]:
            return self._empty("NO_LIQUIDITY")

        if not ssl["valid"]:
            return self._empty("SSL_FAIL")

        if not rej["valid"]:
            return self._empty("NO_REJECTION")

        if not bos["valid"]:
            return self._empty("NO_BOS")

        if not vol["valid"]:
            return self._empty("LOW_VOLUME")

        # Direction confluence
        direction = liq["type"]
        if trend and trend != direction:
            return self._empty("TREND_MISMATCH")

        entry = price

        # Stop loss = 1.5 ATR behind liquidity
        if direction == "LONG":
            sl = liq["level"] - atr * self.cfg.atr_sl_multiplier
            tp1 = entry + atr * self.cfg.atr_tp1_multiplier
            tp2 = entry + atr * self.cfg.atr_tp2_multiplier
        else:
            sl = liq["level"] + atr * self.cfg.atr_sl_multiplier
            tp1 = entry - atr * self.cfg.atr_tp1_multiplier
            tp2 = entry - atr * self.cfg.atr_tp2_multiplier

        risk = abs(entry - sl)
        reward = abs(tp1 - entry)
        rr = reward / risk

        if rr < self.cfg.min_rr:
            return self._empty(f"RR_TOO_LOW_{rr:.2f}")

        return {
            "type": direction,
            "entry": round(entry, 2),
            "stop_loss": round(sl, 2),
            "take_profit": (round(tp1, 2), round(tp2, 2)),
            "risk_reward": f"1:{rr:.2f}",
            "reason": "ALL_CRITERIA_MET",
        }

    # ============================================================
    # EMPTY SIGNAL
    # ============================================================

    def _empty(self, reason: str) -> Dict:
        return {
            "type": None,
            "entry": None,
            "stop_loss": None,
            "take_profit": None,
            "risk_reward": None,
            "reason": reason,
        }
