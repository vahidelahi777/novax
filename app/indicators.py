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
    def calculate_ema(series: pd.Series, length: int) -> pd.Series:
        """Calculate Exponential Moving Average with validation"""
        if series.empty or length <= 0:
            return pd.Series(dtype=float)

        try:
            return series.ewm(span=length, adjust=False).mean()
        except Exception as e:
            logger.warning(f"Error calculating EMA: {e}")
            return pd.Series(dtype=float)

    @staticmethod
    def calculate_atr(high: pd.Series, low: pd.Series, close: pd.Series, length: int = 14) -> pd.Series:
        """Calculate Average True Range with vectorized operations"""
        if any(s.empty for s in [high, low, close]):
            return pd.Series(dtype=float)

        try:
            # True Range calculation (vectorized)
            hl = high - low
            hc = (high - close.shift(1)).abs()
            lc = (low - close.shift(1)).abs()

            tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
            atr = tr.ewm(span=length, adjust=False).mean()

            return atr.fillna(method='bfill').fillna(0)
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
        time_decay: bool = True
    ) -> Tuple[List[float], List[float]]:
        """
        Enhanced S/R zones with volume confirmation and time decay:
        - Multi-touch pivots with ATR-based tolerance
        - Volume confirmation for stronger zones
        - Time decay for recent relevance
        - Dynamic zone sizing based on volatility
        """
        # Find pivots with volume filter
        ph = pd.Series(index=high.index, dtype=float)
        pl = pd.Series(index=low.index, dtype=float)

        for i in range(left, len(high) - right):
            # Volume confirmation: pivot must have above-average volume
            avg_vol = volume.iloc[i-left:i+right+1].mean()
            vol_confirm = volume.iloc[i] > avg_vol if volume_confirm else True

            if vol_confirm:
                # Pivot High
                if all(high.iloc[i] > high.iloc[i-j] for j in range(1, left+1)) and \
                   all(high.iloc[i] > high.iloc[i+j] for j in range(1, right+1)):
                    ph.iloc[i] = high.iloc[i]

                # Pivot Low
                if all(low.iloc[i] < low.iloc[i-j] for j in range(1, left+1)) and \
                   all(low.iloc[i] < low.iloc[i+j] for j in range(1, right+1)):
                    pl.iloc[i] = low.iloc[i]

        # Current ATR for tolerance and zone size
        current_atr = atr.iloc[-1]
        tol = current_atr * tol_mul
        half_w = current_atr * zone_mul * shrink

        # Support levels with time decay
        sup_zones = []  # List of dicts: {'level': float, 'touches': int, 'strength': float, 'last_touch': int}

        for idx, pivot in pl.dropna().items():
            level = pivot
            found = False
            for zone in sup_zones:
                if abs(level - zone['level']) <= tol:
                    # Update zone with weighted average and time decay
                    weight = 1.0 if not time_decay else max(0.1, 1.0 - (len(close) - idx) / len(close))
                    zone['touches'] += 1
                    zone['level'] = (zone['level'] * (zone['touches'] - 1) + level * weight) / zone['touches']
                    zone['strength'] = min(1.0, zone['strength'] + weight * 0.1)
                    zone['last_touch'] = max(zone['last_touch'], idx)
                    found = True
                    break
            if not found:
                sup_zones.append({
                    'level': level,
                    'touches': 1,
                    'strength': 0.5,
                    'last_touch': idx
                })

        # Filter and sort support zones
        confirmed_sup = [
            zone['level'] for zone in sup_zones
            if zone['touches'] >= min_touches and zone['strength'] >= 0.3
        ]
        confirmed_sup = sorted(confirmed_sup)[:max_zones]

        # Resistance levels with same logic
        res_zones = []

        for idx, pivot in ph.dropna().items():
            level = pivot
            found = False
            for zone in res_zones:
                if abs(level - zone['level']) <= tol:
                    weight = 1.0 if not time_decay else max(0.1, 1.0 - (len(close) - idx) / len(close))
                    zone['touches'] += 1
                    zone['level'] = (zone['level'] * (zone['touches'] - 1) + level * weight) / zone['touches']
                    zone['strength'] = min(1.0, zone['strength'] + weight * 0.1)
                    zone['last_touch'] = max(zone['last_touch'], idx)
                    found = True
                    break
            if not found:
                res_zones.append({
                    'level': level,
                    'touches': 1,
                    'strength': 0.5,
                    'last_touch': idx
                })

        confirmed_res = [
            zone['level'] for zone in res_zones
            if zone['touches'] >= min_touches and zone['strength'] >= 0.3
        ]
        confirmed_res = sorted(confirmed_res, reverse=True)[:max_zones]

        return confirmed_sup, confirmed_res

    @staticmethod
    def calculate_volume_profile(close: pd.Series, volume: pd.Series, bins: int = 20) -> Dict:
        """Calculate Volume Profile with Point of Control"""
        try:
            if close.empty or volume.empty:
                return {'poc': 0.0, 'value_area': (0.0, 0.0)}

            price_min, price_max = close.min(), close.max()
            price_bins = np.linspace(price_min, price_max, bins)

            # Calculate volume in each price bin
            vol_profile = []
            for i in range(len(price_bins) - 1):
                mask = (close >= price_bins[i]) & (close < price_bins[i + 1])
                bin_volume = volume[mask].sum()
                vol_profile.append({
                    'price_level': (price_bins[i] + price_bins[i + 1]) / 2,
                    'volume': bin_volume
                })

            # Find Point of Control (POC)
            poc_idx = max(vol_profile, key=lambda x: x['volume'])
            poc = poc_idx['price_level']

            # Value Area (70% of total volume around POC)
            total_volume = sum(x['volume'] for x in vol_profile)
            target_volume = total_volume * 0.7

            # Sort by distance from POC
            sorted_bins = sorted(vol_profile, key=lambda x: abs(x['price_level'] - poc))
            cumulative_vol = 0
            value_area_prices = []

            for bin_data in sorted_bins:
                cumulative_vol += bin_data['volume']
                value_area_prices.append(bin_data['price_level'])
                if cumulative_vol >= target_volume:
                    break

            value_area = (min(value_area_prices), max(value_area_prices))

            return {
                'poc': poc,
                'value_area': value_area,
                'profile': vol_profile
            }

        except Exception as e:
            logger.warning(f"Error calculating volume profile: {e}")
            return {'poc': 0.0, 'value_area': (0.0, 0.0)}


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

    def overall_sentiment(self, close: pd.Series, ema: pd.Series, volume: pd.Series, high: pd.Series = None, low: pd.Series = None) -> Dict:
        """Enhanced sentiment analysis with adaptive weights and market context"""
        rsi = self.calculate_rsi(close)
        ema_roc = self.calculate_ema_roc(ema)

        # Better ATR calculation if high/low available
        if high is not None and low is not None:
            atr = TechnicalIndicators.calculate_atr(high, low, close)
        else:
            atr = TechnicalIndicators.calculate_atr(close, close, close)

        thrust = self.calculate_thrust(close, close.shift(1), atr)

        # Adaptive weights based on market volatility
        current_atr = atr.iloc[-1] if not atr.empty else 0.0
        volatility_ratio = current_atr / close.iloc[-1] if close.iloc[-1] != 0 else 0.0

        # Adjust weights based on volatility regime
        if volatility_ratio > 0.03:  # High volatility
            w1, w2, w3, w4 = 35.0, 25.0, 25.0, 15.0  # More weight on RSI and thrust
        elif volatility_ratio < 0.01:  # Low volatility
            w1, w2, w3, w4 = 45.0, 35.0, 15.0, 5.0   # More weight on trend
        else:  # Normal volatility
            w1, w2, w3, w4 = 40.0, 30.0, 20.0, 10.0  # Original weights

        # Enhanced scoring with more nuanced thresholds
        s1 = np.where(close > ema, 1.0, -1.0)

        # EMA ROC with magnitude consideration
        roc_magnitude = abs(ema_roc.iloc[-1]) if not ema_roc.empty else 0.0
        s2 = np.where(ema_roc > 0, min(1.0, roc_magnitude / 2.0), -min(1.0, roc_magnitude / 2.0))

        # RSI with dynamic zones based on volatility
        rsi_overbought = 70 if volatility_ratio < 0.02 else 65
        rsi_oversold = 30 if volatility_ratio < 0.02 else 35

        rsi_val = rsi.iloc[-1] if not rsi.empty else 50
        if rsi_val > rsi_overbought:
            s3 = -1.0
        elif rsi_val < rsi_oversold:
            s3 = 1.0
        else:
            # Neutral zone with slight bias
            s3 = 0.0

        # Thrust with adaptive thresholds
        thrust_threshold = 0.15 if volatility_ratio > 0.02 else 0.25
        thrust_val = thrust.iloc[-1] if not thrust.empty else 0.0
        if abs(thrust_val) > thrust_threshold:
            s4 = 1.0 if thrust_val > 0 else -1.0
        else:
            s4 = 0.0

        # Weighted sum
        sentiment_score = (s1 * w1 + s2 * w2 + s3 * w3 + s4 * w4) / 100.0
        sentiment_score = np.clip(sentiment_score, -100.0, 100.0)

        # Current values
        current_score = float(sentiment_score.iloc[-1]) if not sentiment_score.empty else 0.0

        # Enhanced sentiment determination with more granularity
        if current_score >= 30:
            sentiment = "BULLISH"
            confidence = "VERY_HIGH"
        elif current_score >= 15:
            sentiment = "BULLISH"
            confidence = "HIGH"
        elif current_score <= -30:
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

        # Enhanced volume analysis
        volume_trend = "STABLE"
        if len(volume) >= 10:
            short_ma = volume.iloc[-5:].mean()
            long_ma = volume.iloc[-10:].mean()
            if short_ma > long_ma * 1.2:
                volume_trend = "INCREASING"
            elif short_ma < long_ma * 0.8:
                volume_trend = "DECREASING"

        # Market regime detection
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
            "volatility_ratio": volatility_ratio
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

    def detect_market_regime(self, high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series) -> str:
        """
        Detect market regime using multiple factors:
        - Volatility (ATR)
        - Trend strength (ADX-like)
        - Volume patterns
        """
        try:
            # ATR for volatility
            atr = TechnicalIndicators.calculate_atr(high, low, close)
            current_atr = atr.iloc[-1] if not atr.empty else 0.0
            avg_atr = atr.tail(20).mean() if len(atr) >= 20 else current_atr

            # Trend strength (simplified ADX)
            hl_diff = high - low
            hc_diff = (high - close.shift(1)).abs()
            lc_diff = (low - close.shift(1)).abs()

            tr = pd.concat([hl_diff, hc_diff, lc_diff], axis=1).max(axis=1)
            atr_smooth = tr.rolling(14).mean()

            plus_dm = np.where((high - high.shift(1)) > (low.shift(1) - low), high - high.shift(1), 0)
            minus_dm = np.where((low.shift(1) - low) > (high - high.shift(1)), low.shift(1) - low, 0)

            plus_di = 100 * (plus_dm.rolling(14).mean() / atr_smooth)
            minus_di = 100 * (minus_dm.rolling(14).mean() / atr_smooth)

            dx = 100 * ((plus_di - minus_di).abs() / (plus_di + minus_di))
            adx = dx.rolling(14).mean()

            trend_strength = adx.iloc[-1] if not adx.empty else 25

            # Volume relative to average
            vol_ma = volume.rolling(20).mean()
            vol_ratio = volume.iloc[-1] / vol_ma.iloc[-1] if not vol_ma.empty and vol_ma.iloc[-1] > 0 else 1.0

            # Regime classification
            if current_atr > avg_atr * 1.5 and trend_strength < 20:
                return "CHAOTIC"  # High vol, weak trend
            elif current_atr > avg_atr * 1.2 and trend_strength > 30:
                return "TRENDING_VOLATILE"  # Strong trend with high vol
            elif current_atr < avg_atr * 0.8 and trend_strength > 25:
                return "TRENDING_CALM"  # Strong trend, low vol
            elif current_atr < avg_atr * 0.7:
                return "RANGE_LOW_VOL"  # Low vol, ranging
            elif vol_ratio > 1.5:
                return "BREAKOUT"  # High volume breakout
            else:
                return "NORMAL"

        except Exception as e:
            logger.warning(f"Error detecting market regime: {e}")
            return "NORMAL"