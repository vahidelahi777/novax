"""
ICT / Smart Money Concepts Engine
──────────────────────────────────
Uses the `smartmoneyconcepts` PyPI package to detect:
  • Fair Value Gaps (FVG)
  • Order Blocks (OB)
  • Break of Structure / Change of Character (BOS/CHOCH)
  • Swing Highs / Swing Lows
  • Liquidity levels (Equal Highs/Lows)
  • Premium / Discount zones

Returns structured dicts for the strategy layer.
"""
import logging
from typing import Optional

import pandas as pd

try:
    import smartmoneyconcepts.smc as smc
    SMC_AVAILABLE = True
except ImportError:
    SMC_AVAILABLE = False
    logging.warning("smartmoneyconcepts not installed — SMC analysis disabled")

logger = logging.getLogger(__name__)


# ── Helpers ────────────────────────────────────────────────────────────────────

def _safe_smc(fn, df, **kwargs):
    """Run an SMC function safely, returning None on any exception."""
    try:
        return fn(df, **kwargs)
    except Exception as e:
        logger.debug("SMC fn %s failed: %s", fn.__name__, e)
        return None


# ── Core SMC functions ─────────────────────────────────────────────────────────

def detect_fvg(df: pd.DataFrame) -> Optional[pd.DataFrame]:
    """
    Fair Value Gap — 3-candle imbalance.
    Bullish FVG: high[i-2] < low[i]
    Bearish FVG: low[i-2]  > high[i]
    Returns DataFrame with columns: FVG, Top, Bottom, MitigatedIndex, Type
    """
    if not SMC_AVAILABLE or len(df) < 5:
        return None
    return _safe_smc(smc.fvg, df)


def detect_order_blocks(df: pd.DataFrame) -> Optional[pd.DataFrame]:
    """
    Order Blocks — last bullish/bearish candle before a significant move.
    Returns DataFrame with: OB, Top, Bottom, OBVolume, Percentage
    """
    if not SMC_AVAILABLE or len(df) < 20:
        return None
    return _safe_smc(smc.ob, df)


def detect_bos_choch(df: pd.DataFrame) -> Optional[pd.DataFrame]:
    """
    Break of Structure / Change of Character.
    BOS = continuation; CHOCH = potential reversal.
    Returns DataFrame with: BOS, CHOCH columns.
    """
    if not SMC_AVAILABLE or len(df) < 20:
        return None
    return _safe_smc(smc.bos_choch, df)


def detect_swing_highs_lows(df: pd.DataFrame, swing_length: int = 5) -> Optional[pd.DataFrame]:
    """Returns DataFrame with HighLow (1=swing high, -1=swing low) and Level."""
    if not SMC_AVAILABLE or len(df) < swing_length * 2:
        return None
    return _safe_smc(smc.swing_highs_lows, df, swing_length=swing_length)


def detect_liquidity(df: pd.DataFrame) -> Optional[pd.DataFrame]:
    """Equal highs/lows acting as liquidity pools above/below price."""
    if not SMC_AVAILABLE or len(df) < 20:
        return None
    return _safe_smc(smc.liquidity, df)


def get_premium_discount_zone(df: pd.DataFrame) -> dict:
    """
    Returns whether current price is in premium (>50% fib) or discount (<50%).
    Uses the last swing high/low as range.
    """
    if len(df) < 50:
        return {"zone": "NEUTRAL", "pct": 0.5}

    hi = df["high"].iloc[-50:].max()
    lo = df["low"].iloc[-50:].min()
    current = df["close"].iloc[-1]

    if hi == lo:
        return {"zone": "NEUTRAL", "pct": 0.5}

    pct = (current - lo) / (hi - lo)   # 0=bottom, 1=top
    zone = "PREMIUM" if pct > 0.5 else "DISCOUNT"
    return {"zone": zone, "pct": round(pct, 4)}


# ── Aggregated SMC context ──────────────────────────────────────────────────────

def get_smc_context(df: pd.DataFrame) -> dict:
    """
    Run all SMC detections and return a unified dict used by the strategy scorer.

    Returns:
        {
          "bullish_fvg":     bool,  # open bullish FVG near current price
          "bearish_fvg":     bool,  # open bearish FVG near current price
          "bullish_ob":      bool,  # price at/near bullish order block
          "bearish_ob":      bool,  # price at/near bearish order block
          "bos_bullish":     bool,  # recent bullish BOS
          "bos_bearish":     bool,  # recent bearish BOS
          "choch_bullish":   bool,  # CHOCH suggesting bullish reversal
          "choch_bearish":   bool,  # CHOCH suggesting bearish reversal
          "zone":            str,   # PREMIUM | DISCOUNT | NEUTRAL
          "zone_pct":        float,
          "liquidity_above": bool,
          "liquidity_below": bool,
        }
    """
    ctx = {
        "bullish_fvg": False, "bearish_fvg": False,
        "bullish_ob": False,  "bearish_ob": False,
        "bos_bullish": False, "bos_bearish": False,
        "choch_bullish": False, "choch_bearish": False,
        "zone": "NEUTRAL", "zone_pct": 0.5,
        "liquidity_above": False, "liquidity_below": False,
    }

    if not SMC_AVAILABLE:
        return ctx

    current_price = df["close"].iloc[-1]
    price_range   = df["high"].max() - df["low"].min()
    proximity_pct = 0.003   # within 0.3% of price counts as "near"

    # FVG
    fvg = detect_fvg(df)
    if fvg is not None:
        last_fvg = fvg.dropna(subset=["FVG"]).tail(5)
        for _, row in last_fvg.iterrows():
            if pd.isna(row.get("Top")) or pd.isna(row.get("Bottom")):
                continue
            mid = (row["Top"] + row["Bottom"]) / 2
            if abs(mid - current_price) / current_price < proximity_pct:
                if row["FVG"] == 1:
                    ctx["bullish_fvg"] = True
                else:
                    ctx["bearish_fvg"] = True

    # Order Blocks
    ob = detect_order_blocks(df)
    if ob is not None:
        last_ob = ob.dropna(subset=["OB"]).tail(5)
        for _, row in last_ob.iterrows():
            if pd.isna(row.get("Top")) or pd.isna(row.get("Bottom")):
                continue
            if row["Bottom"] <= current_price <= row["Top"]:
                if row["OB"] == 1:
                    ctx["bullish_ob"] = True
                else:
                    ctx["bearish_ob"] = True

    # BOS / CHOCH
    bos = detect_bos_choch(df)
    if bos is not None:
        recent = bos.tail(10)
        if "BOS" in recent.columns:
            last_bos = recent["BOS"].dropna()
            if not last_bos.empty:
                val = last_bos.iloc[-1]
                ctx["bos_bullish"] = (val == 1)
                ctx["bos_bearish"] = (val == -1)
        if "CHOCH" in recent.columns:
            last_choch = recent["CHOCH"].dropna()
            if not last_choch.empty:
                val = last_choch.iloc[-1]
                ctx["choch_bullish"] = (val == 1)
                ctx["choch_bearish"] = (val == -1)

    # Premium/Discount
    pd_info = get_premium_discount_zone(df)
    ctx["zone"]     = pd_info["zone"]
    ctx["zone_pct"] = pd_info["pct"]

    # Liquidity
    liq = detect_liquidity(df)
    if liq is not None:
        liq_clean = liq.dropna()
        if not liq_clean.empty and "Liquidity" in liq_clean.columns:
            above = liq_clean[liq_clean["Liquidity"] > current_price]
            below = liq_clean[liq_clean["Liquidity"] < current_price]
            ctx["liquidity_above"] = not above.empty
            ctx["liquidity_below"] = not below.empty

    return ctx
