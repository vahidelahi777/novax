"""
Technical indicator layer.
Uses pandas-ta for 200+ indicators.
All functions return the input DataFrame with new columns appended.
"""
import pandas as pd
import pandas_ta as ta


def add_trend_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """EMA 9/21/50/200, MACD, ADX, Ichimoku."""
    df.ta.ema(length=9,   append=True)   # EMA_9
    df.ta.ema(length=21,  append=True)   # EMA_21
    df.ta.ema(length=50,  append=True)   # EMA_50
    df.ta.ema(length=200, append=True)   # EMA_200
    df.ta.macd(fast=12, slow=26, signal=9, append=True)  # MACD_12_26_9, MACDh_, MACDs_
    df.ta.adx(length=14, append=True)    # ADX_14, DMP_14, DMN_14
    df.ta.ichimoku(append=True)          # ITS_9, IKS_26, ISA_9, ISB_26, ICS_26
    return df


def add_momentum_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """RSI, Stochastic, CCI, Williams %R, MFI."""
    df.ta.rsi(length=14,  append=True)   # RSI_14
    df.ta.stoch(k=14, d=3, append=True)  # STOCHk_14_3_3, STOCHd_14_3_3
    df.ta.cci(length=20,  append=True)   # CCI_20_0.015
    df.ta.willr(length=14,append=True)   # WILLR_14
    df.ta.mfi(length=14,  append=True)   # MFI_14
    return df


def add_volatility_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Bollinger Bands, ATR, Keltner Channel."""
    df.ta.bbands(length=20, std=2, append=True)   # BBL_20_2.0, BBM_20_2.0, BBU_20_2.0, BBB_20_2.0, BBP_20_2.0
    df.ta.atr(length=14,   append=True)            # ATRr_14
    df.ta.kc(length=20,    append=True)            # KCLe_20_2, KCBe_20_2, KCUe_20_2
    return df


def add_volume_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """OBV, VWAP, CMF."""
    df.ta.obv(append=True)          # OBV
    df.ta.cmf(length=20, append=True)  # CMF_20
    try:
        df.ta.vwap(append=True)     # VWAP_D (needs DatetimeIndex)
    except Exception:
        pass
    return df


def add_support_resistance(df: pd.DataFrame, window: int = 20) -> pd.DataFrame:
    """
    Rolling pivot-based support/resistance zones.
    Adds: pivot, r1, r2, s1, s2 (classic floor pivots on last closed bar).
    """
    high  = df["high"].iloc[-window-1:-1]
    low   = df["low"].iloc[-window-1:-1]
    close = df["close"].iloc[-window-1:-1]

    pp = (high.max() + low.min() + close.iloc[-1]) / 3
    r1 = 2 * pp - low.min()
    r2 = pp + (high.max() - low.min())
    s1 = 2 * pp - high.max()
    s2 = pp - (high.max() - low.min())

    df["pivot"] = pp
    df["r1"]    = r1
    df["r2"]    = r2
    df["s1"]    = s1
    df["s2"]    = s2
    return df


def add_fibonacci(df: pd.DataFrame, lookback: int = 50) -> pd.DataFrame:
    """
    Fibonacci retracement levels from the swing high/low in last `lookback` bars.
    Adds: fib_236, fib_382, fib_500, fib_618, fib_786, swing_high, swing_low
    """
    slice_ = df.iloc[-lookback:]
    swing_high = slice_["high"].max()
    swing_low  = slice_["low"].min()
    diff = swing_high - swing_low

    df["swing_high"] = swing_high
    df["swing_low"]  = swing_low
    df["fib_236"] = swing_high - 0.236 * diff
    df["fib_382"] = swing_high - 0.382 * diff
    df["fib_500"] = swing_high - 0.500 * diff
    df["fib_618"] = swing_high - 0.618 * diff
    df["fib_786"] = swing_high - 0.786 * diff
    return df


def add_all(df: pd.DataFrame) -> pd.DataFrame:
    """Run all indicator groups in sequence."""
    if len(df) < 210:
        return df   # not enough history
    df = add_trend_indicators(df)
    df = add_momentum_indicators(df)
    df = add_volatility_indicators(df)
    df = add_volume_indicators(df)
    df = add_support_resistance(df)
    df = add_fibonacci(df)
    return df
