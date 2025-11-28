"""
Technical Indicators Module
Implements Pine Script-style technical analysis indicators for trading signals.
Enhanced with volume confirmation, time decay, and adaptive sentiment analysis.
"""

import logging
import numpy as np
import pandas as pd
from typing import Tuple, List, Dict, Optional

logger = logging.getLogger(__name__)


class TechnicalIndicators:
    """Core technical indicators with enhanced features for robust trading signals."""

    @staticmethod
    def calculate_ema(series: pd.Series, length: Optional[int] = None, period: Optional[int] = None) -> pd.Series:
        """Calculate Exponential Moving Average with validation.

        Accepts either `length` (existing signature) or `period` (compatibility with other callers).
        """
        # backward-compatible aliasing
        if length is None and period is not None:
            length = period

        if length is None or length <= 0 or series is None or getattr(series, "empty", True):
            return pd.Series(dtype=float)

        try:
            return series.ewm(span=length, adjust=False).mean()
        except Exception as e:
            logger.warning(f"Error calculating EMA: {e}")
            return pd.Series(dtype=float)

    @staticmethod
    def calculate_atr(
        high: pd.Series, low: pd.Series, close: pd.Series, length: int = 14, period: Optional[int] = None
    ) -> pd.Series:
        """Calculate Average True Range with vectorized operations.

        Accepts either `length` or `period` for compatibility.
        """
        # backward-compatible aliasing
        if length is None and period is not None:
            length = period

        if any(getattr(s, "empty", True) for s in [high, low, close]):
            return pd.Series(dtype=float)

        try:
            # True Range calculation (vectorized)
            hl = high - low
            hc = (high - close.shift(1)).abs()
            lc = (low - close.shift(1)).abs()

            tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
            atr = tr.ewm(span=length, adjust=False).mean()

            # prefer .bfill() over deprecated fillna(method='bfill')
            return atr.bfill().fillna(0)
        except Exception as e:
            logger.warning(f"Error calculating ATR: {e}")
            return pd.Series(dtype=float)

    @staticmethod
    def find_support_resistance_pine_style(
        high: pd.Series,
        low: pd.Series,
        close: pd.Series,
        volume: pd.Series,
        atr: pd.Series,
        left: int = 5,
        right: int = 5,
        tol_mul: float = 0.50,
        zone_mul: float = 0.75,
        shrink: float = 0.25,
        min_touches: int = 2,
        max_zones: int = 12,
        volume_confirm: bool = True,
        time_decay: bool = True,
    ) -> Tuple[List[float], List[float]]:
        """
        Optimized S/R detection matching Pine Script logic exactly:
        - Direct pivot detection with ta.pivothigh/ta.pivotlow equivalent
        - ATR-based tolerance and zone sizing
        - Multi-touch zone consolidation
        - Enhanced with volume confirmation and time decay
        """
        try:
            if len(high) < left + right + 1:
                return [], []

            # Find confirmed pivots (equivalent to ta.pivothigh/ta.pivotlow)
            ph = pd.Series(index=high.index, dtype=float)
            pl = pd.Series(index=low.index, dtype=float)

            for i in range(left, len(high) - right):
                # Volume confirmation (additional feature)
                vol_confirm = True
                if volume_confirm and not volume.empty:
                    window_vol = volume.iloc[i - left : i + right + 1]
                    if not window_vol.empty:
                        avg_vol = window_vol.mean()
                        current_vol = volume.iloc[i]
                        vol_confirm = current_vol > avg_vol

                if vol_confirm:
                    # Pivot High: higher than left and right bars
                    is_ph = all(high.iloc[i] > high.iloc[i - j] for j in range(1, left + 1)) and all(
                        high.iloc[i] > high.iloc[i + j] for j in range(1, right + 1)
                    )
                    if is_ph:
                        ph.iloc[i] = high.iloc[i]

                    # Pivot Low: lower than left and right bars
                    is_pl = all(low.iloc[i] < low.iloc[i - j] for j in range(1, left + 1)) and all(
                        low.iloc[i] < low.iloc[i + j] for j in range(1, right + 1)
                    )
                    if is_pl:
                        pl.iloc[i] = low.iloc[i]

            # Current ATR for tolerance and zone sizing (Pine Script style)
            current_atr = atr.iloc[-1] if not atr.empty else 0.0
            tol = current_atr * tol_mul  # Touch tolerance
            half_w = current_atr * zone_mul * shrink  # Zone half-width

            # Process support levels (Pine Script array-based approach)
            sup_levels = []
            sup_touches = []

            for idx, pivot_val in pl.dropna().items():
                level = pivot_val
                found = False

                # Check if level is within tolerance of existing zone
                for i, existing_level in enumerate(sup_levels):
                    if abs(level - existing_level) <= tol:
                        # Update zone with weighted average (time decay optional)
                        # idx is a label (may be Timestamp) so convert to positional index
                        try:
                            pos = close.index.get_loc(idx)
                        except Exception:
                            pos = int(idx) if isinstance(idx, (int, float)) else 0

                        age = len(close) - pos
                        weight = 1.0 if not time_decay else max(0.1, 1.0 - (age) / len(close))
                        touches = sup_touches[i] + 1
                        new_level = (existing_level * sup_touches[i] + level * weight) / touches
                        sup_levels[i] = new_level
                        sup_touches[i] = touches
                        found = True
                        break

                if not found:
                    sup_levels.append(level)
                    sup_touches.append(1)

            # Filter support zones by minimum touches and sort
            confirmed_sup = [level for level, touches in zip(sup_levels, sup_touches) if touches >= min_touches]
            confirmed_sup = sorted(confirmed_sup)[:max_zones]

            # Process resistance levels (same logic)
            res_levels = []
            res_touches = []

            for idx, pivot_val in ph.dropna().items():
                level = pivot_val
                found = False

                for i, existing_level in enumerate(res_levels):
                    if abs(level - existing_level) <= tol:
                        # idx might be a timestamp index; use positional index to compute age
                        try:
                            pos = close.index.get_loc(idx)
                        except Exception:
                            pos = int(idx) if isinstance(idx, (int, float)) else 0

                        age = len(close) - pos
                        weight = 1.0 if not time_decay else max(0.1, 1.0 - (age) / len(close))
                        touches = res_touches[i] + 1
                        new_level = (existing_level * res_touches[i] + level * weight) / touches
                        res_levels[i] = new_level
                        res_touches[i] = touches
                        found = True
                        break

                if not found:
                    res_levels.append(level)
                    res_touches.append(1)

            # Filter resistance zones by minimum touches and sort descending
            confirmed_res = [level for level, touches in zip(res_levels, res_touches) if touches >= min_touches]
            confirmed_res = sorted(confirmed_res, reverse=True)[:max_zones]

            return confirmed_sup, confirmed_res

        except Exception as e:
            logger.warning(f"Error in S/R detection: {e}")
            return [], []

    @staticmethod
    def find_support_resistance(
        high: pd.Series,
        low: pd.Series,
        close: pd.Series,
        volume: Optional[pd.Series] = None,
        left: int = 5,
        right: int = 5,
        tol_mul: float = 0.50,
        zone_mul: float = 0.75,
        shrink: float = 0.25,
        min_touches: int = 2,
        max_zones: int = 12,
        volume_confirm: bool = True,
        time_decay: bool = True,
    ) -> Tuple[List[float], List[float]]:
        """Compatibility wrapper used by older callers.

        Computes ATR if needed and delegates to the Pine-style S/R implementation.
        """
        try:
            vol = volume if volume is not None else pd.Series(dtype=float)
            atr = TechnicalIndicators.calculate_atr(high, low, close)
            return TechnicalIndicators.find_support_resistance_pine_style(
                high,
                low,
                close,
                vol,
                atr,
                left=left,
                right=right,
                tol_mul=tol_mul,
                zone_mul=zone_mul,
                shrink=shrink,
                min_touches=min_touches,
                max_zones=max_zones,
                volume_confirm=volume_confirm,
                time_decay=time_decay,
            )
        except Exception as e:
            logger.warning(f"Error in SR wrapper: {e}")
            return [], []

    @staticmethod
    def calculate_sl_percentage(close: pd.Series, high: pd.Series, low: pd.Series, timeframe: str = "D") -> float:
        """
        Calculate SL% exactly like Pine Script:
        Uses ATR on daily timeframe (simplified to current ATR)
        SL% = (ATR_Daily / Current_Price) * 100
        """
        try:
            # In Pine Script: slAtrD = request.security(syminfo.tickerid, "D", ta.atr(100))
            # For simplicity, we'll use current ATR as proxy for daily ATR
            atr_daily = TechnicalIndicators.calculate_atr(high, low, close, length=100)
            current_price = close.iloc[-1]

            if not atr_daily.empty and current_price != 0:
                sl_atr = atr_daily.iloc[-1]
                sl_pct = (sl_atr / current_price) * 100.0
                return round(sl_pct, 2)
            else:
                return 0.0

        except Exception as e:
            logger.warning(f"Error calculating SL%: {e}")
            return 0.0

    @staticmethod
    def calculate_volume_profile_pine_style(
        close: pd.Series,
        high: pd.Series,
        low: pd.Series,
        volume: pd.Series,
        lookback: int = 300,
        bins: int = 24,
        use_range_fallback: bool = True,
    ) -> Dict:
        """
        Calculate Volume Profile exactly like Pine Script:
        - Price range from lowest(low, lookback) to highest(high, lookback)
        - Volume distributed across price bins
        - FX fallback: use (high-low) range if volume is missing
        - Returns POC (Point of Control) and volume profile data
        """
        try:
            if len(close) < lookback:
                return {"poc": 0.0, "value_area": (0.0, 0.0), "profile": []}

            # Price range (Pine Script style)
            lo_win = low.tail(lookback).min()
            hi_win = high.tail(lookback).max()
            price_range = hi_win - lo_win

            if price_range <= 0:
                return {"poc": close.iloc[-1], "value_area": (close.iloc[-1], close.iloc[-1]), "profile": []}

            # Initialize volume bins
            vol_bins = [0.0] * bins
            bin_height = price_range / bins

            # Distribute volume across price bins (Pine Script logic)
            for i in range(min(lookback, len(close))):
                idx = len(close) - lookback + i
                c = close.iloc[idx]
                h = high.iloc[idx]
                low_val = low.iloc[idx]
                v_raw = volume.iloc[idx] if not volume.empty else 0.0

                # FX fallback: use (high-low) range if volume missing
                v_eff = v_raw if (not np.isnan(v_raw) and v_raw > 0) and not use_range_fallback else (h - low_val)

                if not np.isnan(c) and not np.isnan(v_eff):
                    # Calculate bin index based on close price
                    bin_idx = int((c - lo_win) / bin_height)
                    bin_idx = max(0, min(bin_idx, bins - 1))
                    vol_bins[bin_idx] += v_eff

            # Find POC (Point of Control) - bin with maximum volume
            max_vol = max(vol_bins)
            poc_idx = vol_bins.index(max_vol)
            poc_price = lo_win + (poc_idx + 0.5) * bin_height

            # Create volume profile data structure
            profile = []
            for b in range(bins):
                bin_center = lo_win + (b + 0.5) * bin_height
                profile.append({"price_level": bin_center, "volume": vol_bins[b], "is_poc": b == poc_idx})

            # Value Area (70% of total volume around POC - simplified)
            total_vol = sum(vol_bins)
            if total_vol > 0:
                target_vol = total_vol * 0.7
                cumulative_vol = 0
                value_area_prices = []

                # Sort bins by distance from POC
                sorted_bins = sorted(enumerate(vol_bins), key=lambda x: abs(x[0] - poc_idx))

                for bin_idx, vol in sorted_bins:
                    cumulative_vol += vol
                    bin_price = lo_win + (bin_idx + 0.5) * bin_height
                    value_area_prices.append(bin_price)
                    if cumulative_vol >= target_vol:
                        break

                value_area = (min(value_area_prices), max(value_area_prices))
            else:
                value_area = (poc_price, poc_price)

            return {
                "poc": poc_price,
                "value_area": value_area,
                "profile": profile,
                "total_volume": total_vol,
                "price_range": (lo_win, hi_win),
            }

        except Exception as e:
            logger.warning(f"Error calculating volume profile: {e}")
            return {"poc": 0.0, "value_area": (0.0, 0.0), "profile": []}

    @staticmethod
    def calculate_volume_profile(
        volume: pd.Series,
        close: pd.Series,
        lookback: int = 300,
        bins: int = 24,
        use_range_fallback: bool = True,
    ) -> Dict:
        """Compatibility wrapper that accepts (volume, close) like callers do.

        Delegates to `calculate_volume_profile_pine_style`. If `high` and `low`
        series are not available, we use `close` as a fallback for range calculations.
        """
        try:
            # Delegate to pine-style implementation which returns a dict
            result = TechnicalIndicators.calculate_volume_profile_pine_style(
                close=close,
                high=close,
                low=close,
                volume=volume if volume is not None else pd.Series(dtype=float),
                lookback=lookback,
                bins=bins,
                use_range_fallback=use_range_fallback,
            )

            profile = result.get("profile", [])
            if not profile:
                # Return an empty DataFrame compatible with _summarize_volume_profile
                return pd.DataFrame(columns=["volume"])

            df = pd.DataFrame(profile)
            # Ensure expected columns exist
            if "price_level" in df.columns:
                df = df.set_index("price_level")
            # Keep only the volume column (and any extras)
            if "volume" not in df.columns:
                df["volume"] = 0.0

            return df
        except Exception as e:
            logger.warning(f"Error in volume profile wrapper: {e}")
            return pd.DataFrame(columns=["volume"])


class SentimentAnalyzer:
    """Enhanced sentiment analysis with adaptive weights and market context."""

    def __init__(self, rsi_len: int = 14, roc_len: int = 10):
        self.rsi_len = rsi_len
        self.roc_len = roc_len

    def calculate_rsi(self, close: pd.Series) -> pd.Series:
        """Calculate RSI with proper handling"""
        try:
            delta = close.diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=self.rsi_len).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=self.rsi_len).mean()
            rs = gain / loss
            return 100 - (100 / (1 + rs))
        except Exception as e:
            logger.warning(f"Error calculating RSI: {e}")
            return pd.Series(dtype=float)

    def calculate_ema_roc(self, ema: pd.Series) -> pd.Series:
        """Calculate EMA Rate of Change"""
        try:
            return ema.pct_change(periods=self.roc_len) * 100
        except Exception as e:
            logger.warning(f"Error calculating EMA ROC: {e}")
            return pd.Series(dtype=float)

    def calculate_thrust(self, close: pd.Series, open_: pd.Series, atr: pd.Series) -> pd.Series:
        """Calculate thrust: (close - open) / ATR"""
        try:
            return (close - open_) / atr.replace(0, np.nan)
        except Exception as e:
            logger.warning(f"Error calculating thrust: {e}")
            return pd.Series(dtype=float)

    def overall_sentiment(
        self, close: pd.Series, ema: pd.Series, volume: pd.Series, high: pd.Series = None, low: pd.Series = None
    ) -> Dict:
        """
        Optimized sentiment analysis matching Pine Script logic with enhancements:
        - Exact Pine Script weights and scoring
        - Enhanced with market regime detection
        - Adaptive thresholds for better accuracy
        """
        try:
            # Core Pine Script calculations
            rsi = self.calculate_rsi(close)
            ema_roc = self.calculate_ema_roc(ema)

            # ATR calculation (use high/low if available for accuracy)
            if high is not None and low is not None:
                atr = TechnicalIndicators.calculate_atr(high, low, close)
            else:
                atr = TechnicalIndicators.calculate_atr(close, close, close)

            # Thrust calculation: (close - open) / ATR - using close.shift(1) as proxy for open
            thrust = self.calculate_thrust(close, close.shift(1), atr)

            # Exact Pine Script weights
            w1 = 40.0  # Price vs EMA
            w2 = 30.0  # EMA ROC (slope)
            w3 = 20.0  # RSI zone
            w4 = 10.0  # Thrust (impulse relative to ATR)

            # Exact Pine Script scoring logic
            # Build series-based signals so downstream .empty/.iloc work reliably
            s1 = pd.Series(np.where(close > ema, 1.0, -1.0), index=close.index)
            # ema_roc may have a shorter history, align on its index; reindex to close index filling with 0
            s2 = pd.Series(np.where(ema_roc.reindex(close.index, fill_value=0) > 0, 1.0, -1.0), index=close.index)

            # RSI zones (Pine Script: >55 bullish, <45 bearish, else neutral)
            rsi_val = rsi.iloc[-1] if not rsi.empty else 50.0
            s3 = 1.0 if rsi_val > 55 else (-1.0 if rsi_val < 45 else 0.0)

            # Thrust zones (Pine Script: >0.20 bullish, <-0.20 bearish, else neutral)
            thrust_val = thrust.iloc[-1] if not thrust.empty else 0.0
            s4 = 1.0 if thrust_val > 0.20 else (-1.0 if thrust_val < -0.20 else 0.0)

            # Weighted sum (Pine Script style) -> produce a pandas Series
            sentiment_score_series = (s1 * w1 + s2 * w2 + s3 * w3 + s4 * w4) / 100.0
            sentiment_score_series = sentiment_score_series.clip(-100.0, 100.0)

            # Current values
            current_score = float(sentiment_score_series.iloc[-1]) if not sentiment_score_series.empty else 0.0

            # Enhanced sentiment determination (more granular than Pine Script)
            if current_score >= 25:
                sentiment = "BULLISH"
                confidence = "VERY_HIGH"
            elif current_score >= 15:
                sentiment = "BULLISH"
                confidence = "HIGH"
            elif current_score <= -25:
                sentiment = "BEARISH"
                confidence = "VERY_HIGH"
            elif current_score <= -15:
                sentiment = "BEARISH"
                confidence = "HIGH"
            elif abs(current_score) < 10:
                sentiment = "NEUTRAL"
                confidence = "LOW"
            else:
                sentiment = "NEUTRAL"
                confidence = "MEDIUM"

            # Enhanced volume analysis (additional feature)
            volume_trend = "STABLE"
            if len(volume) >= 10:
                short_ma = volume.iloc[-5:].mean()
                long_ma = volume.iloc[-10:].mean()
                if short_ma > long_ma * 1.2:
                    volume_trend = "INCREASING"
                elif short_ma < long_ma * 0.8:
                    volume_trend = "DECREASING"

            # Market regime detection (additional feature)
            current_atr = atr.iloc[-1] if not atr.empty else 0.0
            volatility_ratio = current_atr / close.iloc[-1] if close.iloc[-1] != 0 else 0.0

            regime = "NORMAL"
            if volatility_ratio > 0.04:
                regime = "HIGH_VOLATILITY"
            elif volatility_ratio < 0.005:
                regime = "LOW_VOLATILITY"

            return {
                "sentiment": sentiment,
                "confidence": confidence,
                "score": current_score,
                "volume_trend": volume_trend,
                "market_regime": regime,
                "volatility_ratio": volatility_ratio,
                "pine_script_compatible": True,  # Flag for Pine Script compatibility
            }

        except Exception as e:
            logger.warning(f"Error in sentiment analysis: {e}")
            return {
                "sentiment": "NEUTRAL",
                "confidence": "LOW",
                "score": 0.0,
                "volume_trend": "UNKNOWN",
                "market_regime": "UNKNOWN",
                "volatility_ratio": 0.0,
                "pine_script_compatible": False,
            }

    def analyze_trend(self, close: pd.Series, ema20: pd.Series, ema50: pd.Series) -> str:
        """Analyze trend direction (Persian labels)"""
        try:
            if close.iloc[-1] > ema50.iloc[-1] and ema20.iloc[-1] > ema50.iloc[-1]:
                return "صعودی قوی" if close.iloc[-1] > ema20.iloc[-1] else "صعودی"
            elif close.iloc[-1] < ema50.iloc[-1] and ema20.iloc[-1] < ema50.iloc[-1]:
                return "نزولی قوی" if close.iloc[-1] < ema20.iloc[-1] else "نزولی"
            else:
                return "خنثی"
        except Exception as e:
            logger.warning(f"Error analyzing trend: {e}")
            return "خنثی"

    def calculate_momentum(self, close: pd.Series) -> str:
        """Calculate momentum"""
        try:
            recent = close.iloc[-10:]
            if recent.is_monotonic_increasing:
                return "قوی صعودی"
            elif recent.is_monotonic_decreasing:
                return "قوی نزولی"
            else:
                return "متعادل"
        except Exception as e:
            logger.warning(f"Error calculating momentum: {e}")
            return "متعادل"

    def detect_pine_style_entries(
        self, df: pd.DataFrame, support_levels: List[float], resistance_levels: List[float], ema50: pd.Series
    ) -> Dict[str, bool]:
        """
        Detect entry signals exactly like Pine Script logic:
        - U in Support Zone + Trend Up → LONG
        - U_inv in Resistance Zone + Trend Down → SHORT
        """
        try:
            if df.empty or len(df) < 10:
                return {"long_entry": False, "short_entry": False}

            # Get current OHLC
            current_close = df["close"].iloc[-1]
            current_high = df["high"].iloc[-1]
            current_low = df["low"].iloc[-1]

            # Trend detection (Pine Script style)
            trend_up = current_close > ema50.iloc[-1]
            trend_down = current_close < ema50.iloc[-1]

            # Find confirmed pivots (U/U_inv markers)
            ph = pd.Series(index=df.index, dtype=float)  # Pivot High (U_inv)
            pl = pd.Series(index=df.index, dtype=float)  # Pivot Low (U)

            left, right = 5, 5  # Default pivot parameters
            for i in range(left, len(df) - right):
                # Pivot High
                if all(df["high"].iloc[i] > df["high"].iloc[i - j] for j in range(1, left + 1)) and all(
                    df["high"].iloc[i] > df["high"].iloc[i + j] for j in range(1, right + 1)
                ):
                    ph.iloc[i] = df["high"].iloc[i]

                # Pivot Low
                if all(df["low"].iloc[i] < df["low"].iloc[i - j] for j in range(1, left + 1)) and all(
                    df["low"].iloc[i] < df["low"].iloc[i + j] for j in range(1, right + 1)
                ):
                    pl.iloc[i] = df["low"].iloc[i]

            # Check if latest pivot is in zone (Pine Script logic)
            u_in_sup = False
            inv_u_in_res = False

            # Check latest pivot low (U) against support zones
            latest_pl = pl.dropna()
            if not latest_pl.empty:
                latest_pivot_low = latest_pl.iloc[-1]
                for sup_level in support_levels:
                    # Zone boundaries (simplified from Pine Script box logic)
                    zone_top = sup_level + (current_high - current_low) * 0.5  # Approximate zone size
                    zone_bot = sup_level - (current_high - current_low) * 0.5
                    if zone_bot <= latest_pivot_low <= zone_top:
                        u_in_sup = True
                        break

            # Check latest pivot high (U_inv) against resistance zones
            latest_ph = ph.dropna()
            if not latest_ph.empty:
                latest_pivot_high = latest_ph.iloc[-1]
                for res_level in resistance_levels:
                    zone_top = res_level + (current_high - current_low) * 0.5
                    zone_bot = res_level - (current_high - current_low) * 0.5
                    if zone_bot <= latest_pivot_high <= zone_top:
                        inv_u_in_res = True
                        break

            # Entry signals (Pine Script logic)
            long_entry = u_in_sup and trend_up
            short_entry = inv_u_in_res and trend_down

            return {
                "long_entry": long_entry,
                "short_entry": short_entry,
                "trend_up": trend_up,
                "trend_down": trend_down,
                "u_in_support": u_in_sup,
                "u_inv_in_resistance": inv_u_in_res,
            }

        except Exception as e:
            logger.warning(f"Error detecting entries: {e}")
            return {
                "long_entry": False,
                "short_entry": False,
                "trend_up": False,
                "trend_down": False,
                "u_in_support": False,
                "u_inv_in_resistance": False,
            }
