"""
PRO Signal Generator
Refactored to use StrategyManager for multi-strategy execution.
"""

from __future__ import annotations

import logging
from typing import Dict, Optional, List

import pandas as pd

from app.strategies.strategy_manager import StrategyManager
from app.config import StrategyConfig

logger = logging.getLogger(__name__)

class SignalGenerator:
    """
    Orchestrates the execution of multiple trading strategies via StrategyManager.
    """

    def __init__(self):
        """
        Initializes the SignalGenerator with StrategyManager.
        """
        # Load strategy configuration
        self.config = StrategyConfig.from_env().strategies
        self.strategy_manager = StrategyManager({'strategies': self.config})
        logger.info("SignalGenerator initialized with StrategyManager")

    def analyze_symbol(self, data: pd.DataFrame, symbol: str) -> List[Dict]:
        """
        Analyzes the given market data using all enabled strategies.

        :param data: DataFrame containing OHLCV data.
        :param symbol: The trading pair symbol (e.g., 'XAU/USD').
        :return: A list of signal dictionaries.
        """
        if data is None or data.empty:
            logger.warning(f"No data provided for analysis of {symbol}")
            return []

        try:
            # Delegate analysis to StrategyManager
            signals = self.strategy_manager.analyze_all(data, symbol)
            
            if signals:
                logger.info(f"Generated {len(signals)} signals for {symbol}")
                for signal in signals:
                    logger.info(f"Signal: {signal['type']} | Strategy: {signal['strategy']} | Price: {signal['price']}")
            
            return signals

        except Exception as e:
            logger.error(f"Error during analysis of {symbol}: {e}", exc_info=True)
            return []


    def __init__(self, risk_config: Optional[RiskConfig] = None) -> None:
        self.indicators = TechnicalIndicators()
        self.sentiment_analyzer = SentimentAnalyzer()
        self.risk_config = risk_config or RiskConfig()
        # Feature toggles from env to stepwise enable checks for debugging
        import os
        self.check_rejection = os.getenv("NOVAX_CHECK_REJECTION", "1") in ("1", "true", "True")
        self.check_bos = os.getenv("NOVAX_CHECK_BOS", "1") in ("1", "true", "True")
        self.check_ssl = os.getenv("NOVAX_CHECK_SSL", "1") in ("1", "true", "True")
        self.check_volume = os.getenv("NOVAX_CHECK_VOLUME", "1") in ("1", "true", "True")

    # ─────────────────────────── Core Analysis ─────────────────────────── #

    def analyze_symbol(self, df: pd.DataFrame, symbol: str) -> Optional[Dict]:
        """
        Main analysis:
        - returns full analysis dict شامل signal بلوک
        """
        try:
            if len(df) < self.risk_config.min_bars:
                logger.warning(
                    "Insufficient data for %s: %d bars (need at least %d)", symbol, len(df), self.risk_config.min_bars
                )
                return None

            df_local = df.copy()
            df_local.columns = df_local.columns.str.lower()

            required = {"open", "high", "low", "close"}
            missing = required.difference(df_local.columns)
            if missing:
                logger.error("%s missing required columns: %s", symbol, ", ".join(sorted(missing)))
                return None

            logger.info(f"DataFrame columns: {list(df_local.columns)}")
            logger.info(f"DataFrame shape: {df_local.shape}")

            if "volume" not in df_local.columns:
                logger.warning("%s has no volume data, using dummy volume", symbol)
                df_local["volume"] = 1_000_000
            else:
                logger.info(f"Volume data available: {df_local['volume'].iloc[0]}")

            close = df_local["close"]
            high = df_local["high"]
            low = df_local["low"]
            volume = df_local["volume"]

            ema_50 = self.indicators.calculate_ema(close, period=50)
            ema_20 = self.indicators.calculate_ema(close, period=20)
            atr = self.indicators.calculate_atr(high, low, close)

            support_levels, resistance_levels = self.indicators.find_support_resistance(high, low, close)
            volume_profile_df = self.indicators.calculate_volume_profile(volume, close)
            volume_profile_summary = self._summarize_volume_profile(volume_profile_df)

            current_price = float(close.iloc[-1])
            current_ema_50 = float(ema_50.iloc[-1])
            current_ema_20 = float(ema_20.iloc[-1])
            current_atr = float(atr.iloc[-1])

            # Sentiment (برای فیلتر و پیام)
            trend_label = self.sentiment_analyzer.analyze_trend(close, ema_20, ema_50)
            momentum = self.sentiment_analyzer.calculate_momentum(close)
            sentiment_raw = self.sentiment_analyzer.overall_sentiment(close, ema_50, volume)
            confidence_label = self._normalize_confidence_label(sentiment_raw.get("confidence"))
            sentiment = {**sentiment_raw, "confidence": confidence_label}
            # Backwards-compatible boolean flag used in other parts of the code
            # Map the verbose `volume_trend` returned by SentimentAnalyzer to a boolean
            try:
                sentiment["volume_increasing"] = True if sentiment.get("volume_trend", "").upper() == "INCREASING" else False
            except Exception:
                sentiment["volume_increasing"] = False

            # Trend info (برای UI)
            trend_info = self._build_trend_info(current_price, current_ema_20, current_ema_50, trend_label)

            # ── PRO STRATEGY ────────────────────────────────────────────── #

            # 1) EMA bias
            trend_side = self._trend_bias(close, ema_20, ema_50)
            logger.info(f"Trend analysis: {trend_side}")

            if trend_side is None:
                signal_block = self._empty_signal_block("NO_TREND")

            else:
                # 2) liquidity sweep (swing-based)
                liquidity = self._detect_liquidity_swings(df_local, trend_side)
                logger.info(f"Liquidity sweep: {liquidity['sweep']}")

                if not liquidity["sweep"]:
                    signal_block = self._empty_signal_block("NO_LIQUIDITY_GRAB")
                else:
                    # 3) EMA50 pullback + rejection
                    pullback = self._check_ema_pullback(
                        df=df_local,
                        trend=trend_side,
                        liquidity=liquidity,
                        ema50=ema_50,
                        atr=atr,
                    )
                    logger.info(f"EMA pullback: {pullback['valid']}")

                    if not pullback["valid"]:
                        signal_block = self._empty_signal_block("NO_EMA_PULLBACK_REJECTION")
                    else:
                        # 4) BOS (optional)
                        if self.check_bos:
                            bos = self._detect_bos(df_local, trend_side, pullback)
                            logger.info(f"BOS: {bos['valid']}")
                        else:
                            bos = {"valid": True, "bos_level": None}
                            logger.info("BOS disabled via NOVAX_CHECK_BOS")

                        if not bos["valid"]:
                            signal_block = self._empty_signal_block("NO_BOS_CONFIRMATION")
                        else:
                            # 5) SSL flip (optional)
                            if self.check_ssl:
                                ssl_flip = self._detect_ssl_flip(df_local, trend_side)
                                logger.info(f"SSL flip: {ssl_flip['valid']}")
                            else:
                                ssl_flip = {"valid": True}
                                logger.info("SSL flip disabled via NOVAX_CHECK_SSL")

                            if not ssl_flip["valid"]:
                                signal_block = self._empty_signal_block("NO_SSL_FLIP")
                            else:
                                # 6) Volume / POC (optional)
                                if self.check_volume:
                                    volume_conf = self._volume_confluence(df_local, trend_side, atr, volume_profile_df)
                                else:
                                    volume_conf = {"valid": True, "poc": None, "pullback_vol": None, "breakout_vol": None}
                                    logger.info("Volume confluence disabled via NOVAX_CHECK_VOLUME")

                                if not volume_conf["valid"]:
                                    signal_block = self._empty_signal_block(
                                        volume_conf.get("reason", "VOLUME_PROFILE_BLOCKED")
                                    )
                                else:
                                    # 7) Final RR / SL / TP
                                    signal_block = self._build_trading_signal_pro(
                                        symbol=symbol,
                                        df=df_local,
                                        trend=trend_side,
                                        liquidity=liquidity,
                                        atr=atr,
                                        volume_conf=volume_conf,
                                        sentiment=sentiment,
                                    )

            analysis: Dict = {
                "symbol": symbol,
                "timestamp": datetime.now().isoformat(),
                "price": {
                    "current": round(current_price, 2),
                    "ema_20": round(current_ema_20, 2),
                    "ema_50": round(current_ema_50, 2),
                    "atr": round(current_atr, 2),
                },
                "levels": {
                    "support": [round(s, 2) for s in support_levels[:3]],
                    "resistance": [round(r, 2) for r in resistance_levels[:3]],
                },
                "signal": signal_block,
                "sentiment": {
                    "overall": sentiment["sentiment"],
                    "confidence": sentiment["confidence"],
                    "trend": trend_label,
                    "momentum": momentum,
                    "score": sentiment["score"],
                },
                "indicators": {
                    "price_above_ema50": current_price > current_ema_50,
                    "price_above_ema20": current_price > current_ema_20,
                    "ema20_above_ema50": current_ema_20 > current_ema_50,
                    "volume_increasing": sentiment["volume_increasing"],
                },
                "volume_profile": volume_profile_summary,
                "trend_info": trend_info,
            }

            logger.info(
                "Analysis complete for %s: Signal=%s, Confidence=%s",
                symbol,
                analysis["signal"]["type"],
                analysis["sentiment"]["confidence"],
            )
            return analysis

        except Exception as exc:  # noqa: BLE001
            logger.error("Error analyzing %s: %s", symbol, exc, exc_info=True)
            return None

    # ─────────────────────────── Pine Script Style Analysis ─────────────────────────── #

    def analyze_symbol_pine_style(self, df: pd.DataFrame, symbol: str) -> Optional[Dict]:
        """
        Analyze symbol using Pine Script logic:
        EMA50 + S/R Boxes + Volume Profile + ATR + SL% + Sentiment + Entries
        """
        try:
            if len(df) < 100:  # Need more data for pivots
                logger.warning("Insufficient data for Pine analysis %s: %d bars", symbol, len(df))
                return None

            df_local = df.copy()
            df_local.columns = df_local.columns.str.lower()

            required = {"open", "high", "low", "close"}
            missing = required.difference(df_local.columns)
            if missing:
                logger.error("%s missing required columns: %s", symbol, ", ".join(sorted(missing)))
                return None

            if "volume" not in df_local.columns:
                df_local["volume"] = 1_000_000

            close = df_local["close"]
            high = df_local["high"]
            low = df_local["low"]
            volume = df_local["volume"]

            # Core indicators
            ema50 = self.indicators.calculate_ema(close, period=50)
            atr = self.indicators.calculate_atr(high, low, close, period=14)

            # S/R zones (Pine style)
            support_levels, resistance_levels = self.indicators.find_support_resistance_pine_style(
                high, low, close, atr, left=5, right=5, tol_mul=0.50, zone_mul=0.75, shrink=0.25, min_touches=2, max_zones=12
            )

            # Volume Profile
            volume_profile_df = self.indicators.calculate_volume_profile(volume, close, lookback=300, bins=24)
            volume_profile_summary = self._summarize_volume_profile(volume_profile_df)

            # Sentiment (Pine style)
            sentiment_raw = self.sentiment_analyzer.overall_sentiment(close, ema50, volume)
            confidence_label = self._normalize_confidence_label(sentiment_raw.get("confidence"))

            current_price = float(close.iloc[-1])
            current_ema50 = float(ema50.iloc[-1])
            current_atr = float(atr.iloc[-1])

            # Trend
            trend_up = current_price > current_ema50
            trend_down = current_price < current_ema50

            # Entry detection
            entry_long = self._detect_pine_entry(df_local, support_levels, trend_up, "LONG")
            entry_short = self._detect_pine_entry(df_local, resistance_levels, trend_down, "SHORT")

            # SL% calculation
            # Use ATR on daily timeframe (simplified: use current ATR)
            sl_atr_daily = current_atr  # In real implementation, get daily ATR
            sl_pct = (sl_atr_daily / current_price) * 100.0

            # Signal decision
            signal_type = None
            if entry_long:
                signal_type = "LONG"
            elif entry_short:
                signal_type = "SHORT"

            # Build signal block
            if signal_type:
                # Simple SL/TP for demo
                if signal_type == "LONG":
                    sl = min(support_levels) if support_levels else current_price - current_atr * 1.5
                    tp1 = current_price + current_atr * 2.0
                    tp2 = current_price + current_atr * 3.0
                else:
                    sl = max(resistance_levels) if resistance_levels else current_price + current_atr * 1.5
                    tp1 = current_price - current_atr * 2.0
                    tp2 = current_price - current_atr * 3.0

                risk = abs(current_price - sl)
                reward = abs(tp1 - current_price)
                rr = reward / risk if risk > 0 else 0

                signal_block = {
                    "type": signal_type,
                    "entry": round(current_price, 2),
                    "reason": f"PINE_STYLE_{signal_type}_EMA50_SR",
                    "stop_loss": round(sl, 2),
                    "take_profit": (round(tp1, 2), round(tp2, 2)),
                    "target1": round(tp1, 2),
                    "target2": round(tp2, 2),
                    "risk_reward": f"1:{rr:.2f}",
                    "sl_percent": round(sl_pct, 2),
                }
            else:
                signal_block = self._empty_signal_block("NO_PINE_ENTRY")

            analysis = {
                "symbol": symbol,
                "timestamp": datetime.now().isoformat(),
                "price": {
                    "current": round(current_price, 2),
                    "ema_50": round(current_ema50, 2),
                    "atr": round(current_atr, 2),
                    "sl_percent": round(sl_pct, 2),
                },
                "levels": {
                    "support": [round(s, 2) for s in support_levels[:3]],
                    "resistance": [round(r, 2) for r in resistance_levels[:3]],
                },
                "signal": signal_block,
                "sentiment": {
                    "overall": sentiment_raw["sentiment"],
                    "confidence": confidence_label,
                    "score": sentiment_raw["score"],
                },
                "volume_profile": volume_profile_summary,
                "pine_indicators": {
                    "trend_up": trend_up,
                    "trend_down": trend_down,
                    "entry_long": entry_long,
                    "entry_short": entry_short,
                },
            }

            logger.info("Pine analysis complete for %s: Signal=%s", symbol, signal_block["type"])
            return analysis

        except Exception as exc:
            logger.error("Error in Pine analysis %s: %s", symbol, exc, exc_info=True)
            return None

    def _detect_pine_entry(self, df: pd.DataFrame, levels: List[float], trend_condition: bool, direction: str) -> bool:
        """Detect entry based on U in zone + trend"""
        if not trend_condition or not levels:
            return False

        # Check if recent pivot is within a confirmed zone
        # Simplified: check if current close is near a level
        current_close = df["close"].iloc[-1]
        tolerance = 0.005  # 0.5% tolerance

        for level in levels:
            if abs(current_close - level) / current_close < tolerance:
                return True

        return False

    # ─────────────────────────── Trend & Liquidity ─────────────────────────── #

    @staticmethod
    def _trend_bias(
        close: pd.Series,
        ema20: pd.Series,
        ema50: pd.Series,
    ) -> Optional[SignalSide]:
        price = float(close.iloc[-1])
        ema50_val = float(ema50.iloc[-1])
        ema20_val = float(ema20.iloc[-1])

        if price > ema50_val and ema20_val > ema50_val:
            return "LONG"
        if price < ema50_val and ema20_val < ema50_val:
            return "SHORT"
        return None

    def _detect_liquidity_swings(self, df: pd.DataFrame, trend: str) -> Dict:
        """
        سویینگ های واقعی را پیدا می‌کند و بررسی می‌کند:
        LONG → sweep زیر آخرین swing low
        SHORT → sweep بالای آخرین swing high
        """
        lookback = self.risk_config.liquidity_lookback
        sub = df.iloc[-lookback:]
        highs = sub["high"].values
        lows = sub["low"].values
        idxs = sub.index

        swing_highs: List[Tuple[int, float]] = []
        swing_lows: List[Tuple[int, float]] = []

        for i in range(1, len(sub) - 1):
            if lows[i] < lows[i - 1] and lows[i] < lows[i + 1]:
                swing_lows.append((i, lows[i]))
            if highs[i] > highs[i - 1] and highs[i] > highs[i + 1]:
                swing_highs.append((i, highs[i]))

        current_low = float(sub["low"].iloc[-1])
        current_high = float(sub["high"].iloc[-1])
        current_close = float(sub["close"].iloc[-1])

        if trend == "LONG" and swing_lows:
            last_i, last_low = swing_lows[-1]
            # Relaxed: allow touching or approaching the swing low within 0.3%
            swept = current_low <= last_low * 1.003
            logger.info(f"LONG liquidity sweep: current_low={current_low:.2f}, swing_low={last_low:.2f}, swept={swept}")
            return {
                "sweep": bool(swept),
                "level": float(last_low),
                "index": idxs[last_i],
                "type": "LOW",
            }

        if trend == "SHORT" and swing_highs:
            last_i, last_high = swing_highs[-1]
            # Relaxed: allow touching or approaching the swing high within 0.3%
            swept = current_high >= last_high * 0.997
            logger.info(f"SHORT liquidity sweep: current_high={current_high:.2f}, swing_high={last_high:.2f}, swept={swept}")
            return {
                "sweep": bool(swept),
                "level": float(last_high),
                "index": idxs[last_i],
                "type": "HIGH",
            }

        return {"sweep": False, "level": None, "index": None, "type": None}

    # ─────────────────────────── EMA Pullback + Rejection ─────────────────────────── #

    def _check_ema_pullback(
        self,
        df: pd.DataFrame,
        trend: str,
        liquidity: Dict,
        ema50: pd.Series,
        atr: pd.Series,
    ) -> Dict:
        if not liquidity["sweep"]:
            return {"valid": False, "rejection_idx": None}

        price = float(df["close"].iloc[-1])
        ema50_val = float(ema50.iloc[-1])
        atr_val = float(atr.iloc[-1])

        # قیمت باید نزدیک EMA50 (بر اساس ATR) باشد
        price_distance = abs(price - ema50_val)
        max_allowed = self.risk_config.ema_pullback_atr_factor * atr_val
        logger.info(
            f"EMA pullback check: price={price:.2f}, ema50={ema50_val:.2f}, distance={price_distance:.2f}, max_allowed={max_allowed:.2f}"
        )

        if abs(price - ema50_val) > self.risk_config.ema_pullback_atr_factor * atr_val:
            logger.info("EMA pullback failed: price too far from EMA50")
            return {"valid": False, "rejection_idx": None}

        # Re-enable rejection checks depending on environment toggle. This helps stepwise debugging.
        if self.check_rejection:
            if trend == "LONG":
                # برای LONG باید bearish rejection داشته باشیم (قیمت از بالا برگشته)
                valid = self._is_bearish_rejection(df)
                logger.info(f"LONG setup needs bearish rejection at EMA: {valid}")
            else:
                # برای SHORT باید bullish rejection داشته باشیم (قیمت از پایین برگشته)
                valid = self._is_bullish_rejection(df)
                logger.info(f"SHORT setup needs bullish rejection at EMA: {valid}")
        else:
            valid = True
            logger.info("Rejection check disabled via NOVAX_CHECK_REJECTION")

        return {
            "valid": valid,  # FIX: باید valid واقعی برگردد نه همیشه True
            "rejection_idx": df.index[-1] if valid else None,
        }

    @staticmethod
    def _is_bullish_rejection(df: pd.DataFrame) -> bool:
        """
        Bullish rejection detector for LONG signals (price rejecting from support/EMA).
        این تابع برای تشخیص rejection از پایین به بالا است (برای SHORT setup).
        پترن‌های bullish:
        1. کندل سبز (close > open)
        2. Hammer pattern (سایه بلند پایین)
        3. Bullish engulfing
        4. Doji با بسته شدن بالاتر
        """
        if len(df) < 2:
            return False

        c2 = float(df["close"].iloc[-1])
        o2 = float(df["open"].iloc[-1])
        h2 = float(df["high"].iloc[-1])
        l2 = float(df["low"].iloc[-1])
        vol2 = float(df["volume"].iloc[-1]) if "volume" in df.columns else 0.0

        c1 = float(df["close"].iloc[-2])
        o1 = float(df["open"].iloc[-2])
        h1 = float(df["high"].iloc[-2])
        l1 = float(df["low"].iloc[-2])
        vol1 = float(df["volume"].iloc[-2]) if "volume" in df.columns else 0.0

        body = abs(c2 - o2)
        total_range = max(h2 - l2, 1e-9)
        prev_body = abs(c1 - o1)

        # Volume confirmation (relaxed)
        vol_ok = (vol1 > 0 and vol2 >= 0.8 * vol1) or vol1 == 0

        logger.info(
            f"Bullish rejection debug: prev_o={o1:.2f}, prev_c={c1:.2f}, o={o2:.2f}, c={c2:.2f}, h={h2:.2f}, l={l2:.2f}"
        )

        # 1) Simple green candle (bullish close)
        if c2 > o2 and vol_ok:
            logger.info("✓ Bullish rejection: simple green candle")
            return True

        # 2) Bullish engulfing or close above previous high
        if c1 < o1 and c2 >= o1 and vol_ok:
            logger.info("✓ Bullish rejection: bullish engulfing / close above prev open")
            return True

        # 3) Hammer pattern (long lower shadow)
        lower_shadow = min(c2, o2) - l2
        if body < 0.2 * total_range and lower_shadow > 1.5 * body and c2 >= o2 and vol_ok:
            logger.info("✓ Bullish rejection: hammer-like lower shadow")
            return True

        # 4) Small body but bullish close (doji-ish)
        if body < 0.15 * total_range and c2 >= o2 and vol_ok:
            logger.info("✓ Bullish rejection: small body but bullish close")
            return True

        # 5) Two-candle bullish confirmation
        prev_lower_wick = min(c1, o1) - l1
        prev_body_ratio = prev_body / max(h1 - l1, 1e-9)
        if prev_lower_wick > 2 * prev_body and c2 > o1 and vol_ok:
            logger.info("✓ Bullish rejection: prev lower wick + current close above prev open")
            return True

        logger.info("✗ Bullish rejection: no pattern matched")
        return False

    @staticmethod
    def _is_bearish_rejection(df: pd.DataFrame) -> bool:
        """
        Bearish rejection detector for SHORT signals (price rejecting from resistance/EMA).
        Checks multiple candlestick patterns:
        1. Simple red candle
        2. Weak engulfing
        3. Shooting star (long upper wick)
        4. Doji-like with bearish close
        5. Multi-candle bearish confirmation
        """
        # Require at least 2 bars; if we want multi-candle patterns we may need 3
        if len(df) < 2:
            return False

        # Latest and previous candles
        c2 = float(df["close"].iloc[-1])
        o2 = float(df["open"].iloc[-1])
        h2 = float(df["high"].iloc[-1])
        l2 = float(df["low"].iloc[-1])
        vol2 = float(df["volume"].iloc[-1]) if "volume" in df.columns else 0

        c1 = float(df["close"].iloc[-2])
        o1 = float(df["open"].iloc[-2])
        h1 = float(df["high"].iloc[-2])
        l1 = float(df["low"].iloc[-2])
        vol1 = float(df["volume"].iloc[-2]) if "volume" in df.columns else 0

        # Basic logging for debugging
        logger.info(
            f"Bearish rejection debug: prev_open={o1:.2f}, prev_close={c1:.2f}, open={o2:.2f}, close={c2:.2f}, high={h2:.2f}, low={l2:.2f}"
        )

        # Condition 1: simple red candle (close < open)
        if c2 < o2:
            logger.info("✓ Bearish rejection: simple red candle")
            return True

        # Condition 2: weak engulfing (prev candle bullish, current closes at or below prev open)
        if c1 > o1 and c2 <= o1:
            logger.info("✓ Bearish rejection: weak engulfing / closes below prev open")
            return True

        # Condition 3: long upper wick (shooting-star like) with close below or near open
        body = abs(c2 - o2)
        total_range = max(h2 - l2, 1e-6)
        upper_shadow = h2 - max(c2, o2)
        # If body is small, upper shadow is big and it closes below or near open, accept
        if body < 0.2 * total_range and upper_shadow > 1.5 * body and c2 <= o2:
            logger.info("✓ Bearish rejection: long upper wick (shooting-star) detected")
            return True

        # Condition 4: small body (doji-like) but bearish close with some volume confirmation
        body_ratio = body / total_range if total_range > 0 else 0
        avg_vol = df["volume"].iloc[-20:].mean() if ("volume" in df.columns and len(df) >= 20) else None
        vol_ok = True if avg_vol is None else vol2 >= 0.8 * avg_vol
        if body_ratio < 0.15 and c2 <= o2 and vol_ok:
            logger.info("✓ Bearish rejection: small body but bearish and volume check passed (dojiish)")
            return True

        # Condition 5: multi-candle confirmation - if previous candle was strong bullish spike and current is bearish-sized
        if len(df) >= 3:
            c0 = float(df["close"].iloc[-3])
            o0 = float(df["open"].iloc[-3])
            if (c0 > o0 and c1 < o1 and c2 <= o1):
                logger.info("✓ Bearish rejection: multi-candle setup detected (bullish then bearish then close below)")
                return True

        logger.info("✗ Bearish rejection: no pattern matched")
        return False

    # ─────────────────────────── BOS ─────────────────────────── #

    def _detect_bos(self, df: pd.DataFrame, trend: str, pullback: Dict) -> Dict:
        r_idx = pullback.get("rejection_idx")
        if r_idx is None:
            logger.info("BOS: No rejection index found")
            return {"valid": False, "bos_level": None}

        loc = df.index.get_loc(r_idx)
        lookback = self.risk_config.bos_lookback
        start = max(0, loc - lookback)
        sub = df.iloc[start:loc]

        if len(sub) < 2:
            logger.info(f"BOS: Insufficient data for lookback (len={len(sub)})")
            return {"valid": False, "bos_level": None}

        current_price = float(df["close"].iloc[-1])

        if trend == "LONG":
            bos_level = float(sub["high"].max())
            valid = current_price > bos_level
            logger.info(f"BOS LONG: current_price={current_price:.2f}, bos_level={bos_level:.2f}, valid={valid}")
        else:
            bos_level = float(sub["low"].min())
            valid = current_price < bos_level
            logger.info(f"BOS SHORT: current_price={current_price:.2f}, bos_level={bos_level:.2f}, valid={valid}")

        return {"valid": bool(valid), "bos_level": bos_level}

    # ─────────────────────────── SSL Flip (داخلی) ─────────────────────────── #

    def _calculate_ssl(self, df: pd.DataFrame) -> pd.Series:
        """
        SSL ساده داخلی:
        - HMA = SMA(high, n)
        - LMA = SMA(low, n)
        - اگر close بالای HMA → 1 (GREEN)
        - اگر close زیر LMA → -1 (RED)
        """
        n = self.risk_config.ssl_period
        high = df["high"]
        low = df["low"]
        close = df["close"]

        hma = high.rolling(n).mean()
        lma = low.rolling(n).mean()

        signal = pd.Series(index=df.index, dtype="float64")
        signal[:] = 0

        signal[close > hma] = 1
        signal[close < lma] = -1

        # فوروارد fill برای داشتن سیگنال پایدار
        signal = signal.replace(0, pd.NA).ffill().fillna(0)
        return signal

    def _detect_ssl_flip(self, df: pd.DataFrame, trend: str) -> Dict:
        ssl_signal = self._calculate_ssl(df)
        last = ssl_signal.iloc[-1]

        if trend == "LONG":
            valid = last == 1
            logger.info(f"SSL LONG: ssl_signal={last}, valid={valid}")
        else:
            valid = last == -1
            logger.info(f"SSL SHORT: ssl_signal={last}, valid={valid}")

        return {"valid": bool(valid)}

    # ─────────────────────────── Volume / POC ─────────────────────────── #

    def _volume_confluence(
        self,
        df: pd.DataFrame,
        trend: str,
        atr: pd.Series,
        volume_profile: Optional[pd.DataFrame],
    ) -> Dict:
        close = df["close"]
        volume = df["volume"]
        atr_val = float(atr.iloc[-1])

        poc_price = None
        if volume_profile is not None and not volume_profile.empty:
            vp = volume_profile.copy()
            if "volume" in vp.columns:
                vp_sorted = vp.sort_values("volume", ascending=False)
                poc_row = vp_sorted.iloc[0]
                idx0 = poc_row.name
                if isinstance(idx0, pd.Interval):
                    poc_price = float((idx0.left + idx0.right) / 2)
                else:
                    try:
                        poc_price = float(idx0)
                    except Exception:
                        poc_price = float(close.mean())

        price = float(close.iloc[-1])

        if poc_price is not None and abs(price - poc_price) < 0.3 * atr_val:
            logger.info(f"Volume confluence: Too close to POC (price={price:.2f}, poc={poc_price:.2f})")
            return {"valid": False, "poc": poc_price, "reason": "TOO_CLOSE_TO_POC"}

        # Pullback: 3 کندل قبل، Breakout: کندل آخر
        if len(volume) < 4:
            logger.info("Volume confluence: Insufficient data, allowing signal")
            return {"valid": True, "poc": poc_price}

        pullback_vol = float(volume.iloc[-4:-1].mean())
        breakout_vol = float(volume.iloc[-1])

        valid = breakout_vol > pullback_vol
        logger.info(f"Volume confluence: breakout_vol={breakout_vol:.0f}, pullback_vol={pullback_vol:.0f}, valid={valid}")
        return {
            "valid": bool(valid),
            "poc": poc_price,
            "pullback_vol": pullback_vol,
            "breakout_vol": breakout_vol,
        }

    # ─────────────────────────── Trend Info + VP Summary ─────────────────────────── #

    @staticmethod
    def _build_trend_info(
        current_price: float,
        ema20: float,
        ema50: float,
        trend_label: str,
    ) -> Dict:
        bullish_structure = current_price > ema50 and ema20 > ema50
        bearish_structure = current_price < ema50 and ema20 < ema50

        if bullish_structure:
            bias: Literal["BULLISH", "BEARISH", "NEUTRAL"] = "BULLISH"
        elif bearish_structure:
            bias = "BEARISH"
        else:
            bias = "NEUTRAL"

        return {
            "bias": bias,
            "label": trend_label,
            "price_above_ema50": current_price > ema50,
            "price_above_ema20": current_price > ema20,
            "ema20_above_ema50": ema20 > ema50,
        }

    @staticmethod
    def _summarize_volume_profile(
        volume_profile: Optional[pd.DataFrame],
        top_n: int = 3,
    ) -> Dict:
        summary = {"poc": None, "levels": []}

        if volume_profile is None or volume_profile.empty:
            return summary

        vp = volume_profile.copy()
        if "volume" not in vp.columns:
            return summary

        vp_sorted = vp.sort_values("volume", ascending=False)

        levels: List[Dict[str, float | str]] = []
        for idx, (bucket, row) in enumerate(vp_sorted.iterrows()):
            vol = float(row["volume"])
            if isinstance(bucket, pd.Interval):
                midpoint = float((bucket.left + bucket.right) / 2)
                label = f"{bucket.left:.2f}-{bucket.right:.2f}"
            else:
                try:
                    midpoint = float(bucket)
                    label = f"{midpoint:.2f}"
                except Exception:
                    midpoint = float(row.get("price", 0.0))
                    label = str(bucket)

            levels.append(
                {
                    "range": label,
                    "price": midpoint,
                    "volume": vol,
                }
            )

            if idx + 1 >= top_n:
                break

        if levels:
            summary["poc"] = levels[0]["price"]
        summary["levels"] = levels
        return summary

    @staticmethod
    def _normalize_confidence_label(confidence: Optional[str]) -> str:
        if not confidence:
            return "LOW"
        normalized = confidence.strip().upper()
        # Map some verbose or alternate labels into the expected set
        mapping = {
            "MODERATE": "MEDIUM",
            # SentimentAnalyzer may return VERY_HIGH — treat it as HIGH for downstream checks
            "VERY_HIGH": "HIGH",
        }
        normalized = mapping.get(normalized, normalized)

        # Only allow the canonical labels used by should_send_signal
        if normalized in {"LOW", "MEDIUM", "HIGH"}:
            return normalized
        # Fallback to LOW for any unknown/unsupported label
        return "LOW"

    # ─────────────────────────── Final Signal Builder ─────────────────────────── #

    def _build_trading_signal_pro(
        self,
        symbol: str,
        df: pd.DataFrame,
        trend: str,
        liquidity: Dict,
        atr: pd.Series,
        volume_conf: Dict,
        sentiment: Dict,
    ) -> Dict:
        cfg = self.risk_config
        atr_val = float(atr.iloc[-1])
        if atr_val <= 0:
            return self._empty_signal_block("INVALID_ATR")

        current_price = float(df["close"].iloc[-1])
        lvl = liquidity.get("level")
        if lvl is None:
            return self._empty_signal_block("NO_LIQUIDITY_LEVEL")

        # SL پشت سطح نقدینگی
        if trend == "LONG":
            sl = lvl - cfg.atr_sl_multiplier * atr_val
        else:
            sl = lvl + cfg.atr_sl_multiplier * atr_val

        entry_price = current_price

        # TP
        if cfg.use_percent_targets:
            if trend == "LONG":
                tp1 = entry_price * (1 + cfg.tp1_percent / 100)
                tp2 = entry_price * (1 + cfg.tp2_percent / 100)
            else:
                tp1 = entry_price * (1 - cfg.tp1_percent / 100)
                tp2 = entry_price * (1 - cfg.tp2_percent / 100)
        else:
            if trend == "LONG":
                tp1 = entry_price + cfg.atr_tp1_multiplier * atr_val
                tp2 = entry_price + cfg.atr_tp2_multiplier * atr_val
            else:
                tp1 = entry_price - cfg.atr_tp1_multiplier * atr_val
                tp2 = entry_price - cfg.atr_tp2_multiplier * atr_val

        if trend == "LONG":
            risk = entry_price - sl
            reward = tp1 - entry_price
        else:
            risk = sl - entry_price
            reward = entry_price - tp1

        if risk <= 0:
            return self._empty_signal_block("INVALID_RISK")

        rr = reward / risk
        if rr < cfg.min_rr:
            return self._empty_signal_block(f"RR_TOO_LOW_{rr:.2f}")

        confidence = sentiment.get("confidence", "LOW")
        reason = f"{trend}_SETUP_LIQUIDITY_CONF_{confidence}"

        return {
            "type": trend,
            "entry": round(entry_price, 2),
            "reason": reason,
            "stop_loss": round(sl, 2),
            "take_profit": (round(tp1, 2), round(tp2, 2)),
            # این دو تا برای OutcomeMonitor و Journal
            "target1": round(tp1, 2),
            "target2": round(tp2, 2),
            "risk_reward": f"1:{rr:.2f}",
            "volume": {
                "poc": volume_conf.get("poc"),
                "pullback_vol": volume_conf.get("pullback_vol"),
                "breakout_vol": volume_conf.get("breakout_vol"),
            },
        }

    @staticmethod
    def _empty_signal_block(reason: str) -> Dict:
        return {
            "type": None,
            "entry": None,
            "reason": reason,
            "stop_loss": None,
            "take_profit": None,
            "target1": None,
            "target2": None,
            "risk_reward": None,
        }

    # ─────────────────────── Message Formatting (Telegram) ─────────────────────── #

    def generate_signal_message(self, analysis: Dict) -> str:
        """
        Generate formatted signal message for Telegram (English).
        Uses analysis dict from analyze_symbol().
        """
        symbol = analysis["symbol"]
        price = analysis["price"]
        signal = analysis["signal"]
        sentiment = analysis["sentiment"]

        # Emojis
        trend_emoji = {"BULLISH": "🟢", "BEARISH": "🔴", "NEUTRAL": "🟡"}
        signal_emoji = {"LONG": "BUY", "SHORT": "SELL", None: "WAIT"}
        signal_color = {"LONG": "��", "SHORT": "🔻", None: "⚪️"}

        symbol_info = {
            "XAU/USD": {"name": "Gold", "logo": "🥇"},
            "BTC/USD": {"name": "Bitcoin", "logo": "₿"},
            "ETH/USD": {"name": "Ethereum", "logo": "Ξ"},
        }
        symbol_data = symbol_info.get(symbol, {"name": symbol, "logo": "💱"})
        symbol_name = symbol_data["name"]
        symbol_logo = symbol_data["logo"]

        signal_type = signal_emoji.get(signal["type"], "WAIT")
        color = signal_color.get(signal["type"], "⚪️")

        confidence_map = {"HIGH": 4, "MEDIUM": 3, "LOW": 2}
        confidence_pct_map = {"HIGH": "85%", "MEDIUM": "70%", "LOW": "55%"}
        stars = "⭐" * confidence_map.get(sentiment["confidence"], 2)
        conf_pct = confidence_pct_map.get(sentiment["confidence"], "65%")

        # Trend description (fallback to label)
        trend_desc = sentiment["trend"]
        if "صعودی" in trend_desc:
            trend_desc = trend_desc.replace("صعودی قوی", "Strong Bullish").replace("صعودی", "Bullish")
        elif "نزولی" in trend_desc:
            trend_desc = trend_desc.replace("نزولی قوی", "Strong Bearish").replace("نزولی", "Bearish")
        elif not trend_desc:
            trend_desc = "Neutral"

        lines = [
            f"{color} *{signal_type}*",
            "",
            f"{symbol_logo} *{symbol}* {symbol_name}",
            f"Price: *${price['current']}*",
            "",
            "__________________________________________________",
            "",
            "📊 *Market Analysis*",
            f"• Trend: {trend_emoji.get(sentiment['overall'], '🟡')} {trend_desc}",
            f"• Confidence: {conf_pct} {stars}",
        ]

        # Market Insight
        if signal["type"]:
            insights = self._generate_market_insight(analysis)
            lines.extend(
                [
                    "",
                    "💡 *Market Insight*",
                    f"{insights}",
                ]
            )

        # Trading Setup
        if signal["type"]:
            entry_price = signal["entry"]
            stop_loss = signal["stop_loss"]
            tp1, tp2 = signal["take_profit"] if isinstance(signal["take_profit"], tuple) else (None, None)

            lines.extend(
                [
                    "",
                    "__________________________________________________",
                    "",
                    "🎯 *Entry Point*",
                    f"${entry_price:.2f}",
                    "",
                    "🛡️  *Stop Loss*",
                    f"${stop_loss:.2f} `{self._calculate_percentage(entry_price, stop_loss)}%`",
                ]
            )

            if tp1 is not None and tp2 is not None:
                lines.extend(
                    [
                        "",
                        "🚀 *Take Profit*",
                        f"• TP1: ${tp1:.2f} `{self._calculate_percentage(entry_price, tp1)}%`",
                        f"• TP2: ${tp2:.2f} `{self._calculate_percentage(entry_price, tp2)}%`",
                    ]
                )

        lines.append("")
        lines.append("__________________________________________________")
        lines.append("⚡️ *NOVAX*")

        return "\n".join(lines)

    def _generate_market_insight(self, analysis: Dict) -> str:
        """Generate market insight without revealing the exact method."""
        signal_type: SignalSide = analysis["signal"]["type"]
        confidence = analysis["sentiment"]["confidence"]

        insights: List[str]
        if signal_type == "LONG":
            if confidence == "HIGH":
                insights = [
                    "Strong bullish momentum detected with price holding above key support. Multiple confluences align for a high-quality long setup.",
                    "Buyers are defending critical levels and momentum supports continuation. Structure favors upside with defined invalidation.",
                    "Bullish sentiment dominates as price respects EMA support. Pullbacks may offer attractive entries in direction of the trend.",
                ]
            else:
                insights = [
                    "Early bullish signs are emerging. Market shows constructive behavior but requires disciplined risk management.",
                    "Moderate buying interest developing from support zones. Upside potential exists, but confirmation is key.",
                ]
        elif signal_type == "SHORT":
            if confidence == "HIGH":
                insights = [
                    "Strong bearish pressure with price rejecting major resistance. Conditions favor continuation to the downside.",
                    "Sellers are in control near structural ceilings. Breakdown scenarios present attractive risk/reward for short setups.",
                    "Bearish sentiment and weakening structure point toward lower prices, with rallies likely to face supply.",
                ]
            else:
                insights = [
                    "Bearish signals are building but not yet extreme. A cautious short bias is reasonable with tight risk levels.",
                    "Market shows signs of exhaustion near resistance. Downside potential exists if sellers maintain control.",
                ]
        else:
            insights = [
                "Market is currently balanced with no clear directional edge. Patience is recommended until a stronger trend emerges."
            ]

        import hashlib

        symbol_hash = int(hashlib.md5(analysis["symbol"].encode()).hexdigest(), 16)
        return insights[symbol_hash % len(insights)]

    @staticmethod
    def _calculate_percentage(entry: float, target: float) -> str:
        """Calculate percentage difference between entry and target."""
        if entry == 0 or target is None:
            return "+0.00"
        pct = ((target - entry) / entry) * 100
        return f"{pct:+.2f}%"

    # ───────────────────────── Signal Filter ───────────────────────── #

    def should_send_signal(self, analysis: Dict) -> bool:
        """
        Decide whether to send signal to Telegram.

        Rules (safer):
        - Must have a valid signal type (LONG/SHORT)
        - Sentiment confidence must be at least MEDIUM
        """
        import os

        signal = analysis.get("signal", {})
        sentiment = analysis.get("sentiment", {})

        # Debug logging for why a signal would be blocked
        conf = sentiment.get("confidence")

        if not signal.get("type"):
            logger.debug("should_send_signal: blocked - no signal type")
            return False

        # Allow overriding confidence threshold via environment for testing
        allow_low = os.getenv("NOVAX_ALLOW_LOW_CONFIDENCE", "0") in ("1", "true", "True")

        if conf in ("HIGH", "MEDIUM"):
            logger.debug(f"should_send_signal: allowed - confidence={conf}")
            return True
        if conf == "LOW" and allow_low:
            logger.debug("should_send_signal: allowed - LOW confidence override enabled")
            return True

        logger.debug(f"should_send_signal: blocked - confidence={conf}")
        return False
