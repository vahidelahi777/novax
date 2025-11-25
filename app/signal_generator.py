"""
Trading Signal Generator - Optimized Version
- Uses best practices
- More robust trading logic
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Optional, Tuple, Literal, List

import pandas as pd

from app.indicators import TechnicalIndicators, SentimentAnalyzer

logger = logging.getLogger(__name__)

SignalSide = Literal["LONG", "SHORT", None]


@dataclass
class RiskConfig:
    atr_sl_multiplier: float = 1.5       # چند برابر ATR برای SL
    atr_tp1_multiplier: float = 2.0      # چند برابر ATR برای TP1
    atr_tp2_multiplier: float = 3.0      # چند برابر ATR برای TP2
    min_rr: float = 1.5                  # حداقل ریسک به ریوارد قابل قبول
    min_bars: int = 80                   # حداقل کندل برای تحلیل
    use_percent_targets: bool = False    # اگر True باشد از درصد استفاده می‌کند نه ATR
    tp1_percent: float = 1.5             # در حالت درصدی
    tp2_percent: float = 2.5


class SignalGenerator:
    """Generates trading signals based on technical analysis."""

    def __init__(self, risk_config: Optional[RiskConfig] = None) -> None:
        self.indicators = TechnicalIndicators()
        self.sentiment_analyzer = SentimentAnalyzer()
        self.risk_config = risk_config or RiskConfig()

    # ─────────────────────────── Core Analysis ─────────────────────────── #

    def analyze_symbol(self, df: pd.DataFrame, symbol: str) -> Optional[Dict]:
        """
        Perform complete technical analysis on a symbol.

        Args:
            df: DataFrame with OHLCV data (columns: open, high, low, close, volume)
            symbol: Trading symbol

        Returns:
            Dictionary with complete analysis or None if failed
        """
        try:
            if len(df) < self.risk_config.min_bars:
                logger.warning(
                    "Insufficient data for %s: %d bars (need at least %d)",
                    symbol, len(df), self.risk_config.min_bars
                )
                return None

            # Work on a copy to avoid mutating external data
            df_local = df.copy()
            df_local.columns = df_local.columns.str.lower()

            required_columns = {"open", "high", "low", "close"}
            missing_columns = required_columns.difference(df_local.columns)
            if missing_columns:
                logger.error(
                    "%s missing required columns: %s",
                    symbol,
                    ", ".join(sorted(missing_columns)),
                )
                return None

            if "volume" not in df_local.columns:
                logger.warning("%s has no volume data, using dummy volume", symbol)
                df_local["volume"] = 1_000_000  # dummy volume

            # --- Indicators ---
            close = df_local["close"]
            high = df_local["high"]
            low = df_local["low"]
            volume = df_local["volume"]

            ema_50 = self.indicators.calculate_ema(close, period=50)
            ema_20 = self.indicators.calculate_ema(close, period=20)
            atr = self.indicators.calculate_atr(high, low, close)

            support_levels, resistance_levels = self.indicators.find_support_resistance(
                high, low, close
            )
            volume_profile_df = self.indicators.calculate_volume_profile(volume, close)
            volume_profile_summary = self._summarize_volume_profile(volume_profile_df)

            current_price = float(close.iloc[-1])
            current_ema_50 = float(ema_50.iloc[-1])
            current_ema_20 = float(ema_20.iloc[-1])
            current_atr = float(atr.iloc[-1])

            # --- Sentiment & Trend ---
            trend_label = self.sentiment_analyzer.analyze_trend(close, ema_20, ema_50)
            momentum = self.sentiment_analyzer.calculate_momentum(close)
            sentiment_raw = self.sentiment_analyzer.overall_sentiment(close, ema_50, volume)
            confidence_label = self._normalize_confidence_label(
                sentiment_raw.get("confidence")
            )
            sentiment = {**sentiment_raw, "confidence": confidence_label}

            # --- Trend structure object ---
            trend_info = self._build_trend_info(
                current_price, current_ema_20, current_ema_50, trend_label
            )

            # --- Entry & risk setup (our optimized logic) ---
            signal_block = self._build_trading_signal(
                symbol=symbol,
                current_price=current_price,
                atr_value=current_atr,
                support_levels=support_levels,
                resistance_levels=resistance_levels,
                trend_info=trend_info,
                sentiment=sentiment,
                poc_price=volume_profile_summary["poc"],
            )

            # Compile analysis dictionary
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

    # ─────────────────────────── Trend & Logic ─────────────────────────── #

    @staticmethod
    def _build_trend_info(
        current_price: float,
        ema20: float,
        ema50: float,
        trend_label: str,
    ) -> Dict:
        """Combine EMAs + label into a structured trend object."""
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

        levels: List[Dict[str, float | str]] = []
        for bucket, vol in volume_profile["volume"].items():
            if isinstance(bucket, pd.Interval):
                midpoint = float((bucket.left + bucket.right) / 2)
                label = f"{bucket.left:.2f}-{bucket.right:.2f}"
            else:
                midpoint = float(bucket)
                label = f"{midpoint:.2f}"

            levels.append(
                {
                    "range": label,
                    "price": midpoint,
                    "volume": float(vol),
                }
            )

            if len(levels) >= top_n:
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
        mapping = {"MODERATE": "MEDIUM"}
        normalized = mapping.get(normalized, normalized)

        if normalized not in {"LOW", "MEDIUM", "HIGH"}:
            return "LOW"

        return normalized

    def _build_trading_signal(
        self,
        symbol: str,
        current_price: float,
        atr_value: float,
        support_levels: List[float],
        resistance_levels: List[float],
        trend_info: Dict,
        sentiment: Dict,
        poc_price: Optional[float],
    ) -> Dict:
        logger = logging.getLogger(__name__)
        """
        Construct a trading signal block using robust logic.
        Returns a dict with keys:
        - type: "LONG" | "SHORT" | None
        - entry: float | None
        - reason: str
        - stop_loss: float | None
        - take_profit: tuple(TP1, TP2) | None  (internally)
        - risk_reward: str | None
        """
        cfg = self.risk_config

        # Default: no trade
        empty_signal = {
            "type": None,
            "entry": None,
            "reason": "NO_SETUP",
            "stop_loss": None,
            "take_profit": None,
            "risk_reward": None,
        }

        if atr_value <= 0:
            logger.debug(f"{symbol}: ATR value invalid or zero: {atr_value}")
            return {**empty_signal, "reason": "INVALID_ATR"}

        # --- Check sentiment strength ---
        confidence = sentiment.get("confidence", "LOW")
        if confidence == "LOW":
            logger.debug(f"{symbol}: Confidence too low: {confidence}")
            return {**empty_signal, "reason": "LOW_CONFIDENCE"}

        # --- Determine directional bias ---
        bias = trend_info["bias"]
        if bias not in ("BULLISH", "BEARISH"):
            logger.debug(f"{symbol}: No clear trend: {bias}")
            return {**empty_signal, "reason": "NO_CLEAR_TREND"}

        # Find nearest structure levels
        nearest_support = self._nearest_level_below(current_price, support_levels)
        nearest_resistance = self._nearest_level_above(current_price, resistance_levels)

        # Basic sanity: if we have no structure, skip
        if nearest_support is None and nearest_resistance is None:
            logger.debug(f"{symbol}: No structure levels found. Support: {support_levels}, Resistance: {resistance_levels}")
            return {**empty_signal, "reason": "NO_STRUCTURE_LEVELS"}

        # --- Volume Profile (optional filter) ---
        # اگر POC خیلی نزدیک و در خلاف جهت ریسک باشد، ترید را رد کن
        if poc_price is not None:
            distance_to_poc = abs(current_price - poc_price)
            if distance_to_poc < atr_value * 0.3:
                logger.debug(f"{symbol}: Too close to POC. Price: {current_price}, POC: {poc_price}, ATR: {atr_value}")
                return {**empty_signal, "reason": "TOO_CLOSE_TO_POC"}

        # --- Build directional setup ---
        if bias == "BULLISH":
            signal_type: SignalSide = "LONG"
            if nearest_support is None:
                logger.debug(f"{symbol}: No support for LONG. Support levels: {support_levels}")
                return {**empty_signal, "reason": "NO_SUPPORT_FOR_LONG"}

            # Entry: نزدیک حمایت، اگر فعلاً بالای آن هستیم
            if current_price < nearest_support:
                logger.debug(f"{symbol}: Price below support for LONG. Price: {current_price}, Support: {nearest_support}")
                return {**empty_signal, "reason": "PRICE_BELOW_SUPPORT_FOR_LONG"}

            entry_price = current_price
            sl = min(
                nearest_support - atr_value * 0.3,
                entry_price - cfg.atr_sl_multiplier * atr_value,
            )
        else:  # BEARISH
            signal_type = "SHORT"
            if nearest_resistance is None:
                logger.debug(f"{symbol}: No resistance for SHORT. Resistance levels: {resistance_levels}")
                return {**empty_signal, "reason": "NO_RESISTANCE_FOR_SHORT"}

            if current_price > nearest_resistance:
                logger.debug(f"{symbol}: Price above resistance for SHORT. Price: {current_price}, Resistance: {nearest_resistance}")
                return {**empty_signal, "reason": "PRICE_ABOVE_RESISTANCE_FOR_SHORT"}

            entry_price = current_price
            sl = max(
                nearest_resistance + atr_value * 0.3,
                entry_price + cfg.atr_sl_multiplier * atr_value,
            )

        # --- TP Calculation ---
        if cfg.use_percent_targets:
            if signal_type == "LONG":
                tp1 = entry_price * (1 + cfg.tp1_percent / 100)
                tp2 = entry_price * (1 + cfg.tp2_percent / 100)
            else:
                tp1 = entry_price * (1 - cfg.tp1_percent / 100)
                tp2 = entry_price * (1 - cfg.tp2_percent / 100)
        else:
            if signal_type == "LONG":
                tp1 = entry_price + cfg.atr_tp1_multiplier * atr_value
                tp2 = entry_price + cfg.atr_tp2_multiplier * atr_value
            else:
                tp1 = entry_price - cfg.atr_tp1_multiplier * atr_value
                tp2 = entry_price - cfg.atr_tp2_multiplier * atr_value

        # --- Risk/Reward check ---
        risk = abs(entry_price - sl)
        reward = abs(tp1 - entry_price)
        if risk <= 0:
            logger.debug(f"{symbol}: Invalid risk calculation. Entry: {entry_price}, SL: {sl}")
            return {**empty_signal, "reason": "INVALID_RISK"}

        rr = reward / risk
        if rr < cfg.min_rr:
            logger.debug(f"{symbol}: RR too low. RR: {rr:.2f}, Min RR: {cfg.min_rr}")
            return {**empty_signal, "reason": f"RR_TOO_LOW_{rr:.2f}"}

        reason = f"{signal_type}_SETUP_{bias}_CONF_{confidence}"
        return {
            "type": signal_type,
            "entry": round(entry_price, 2),
            "reason": reason,
            "stop_loss": round(sl, 2),
            "take_profit": (round(tp1, 2), round(tp2, 2)),
            "risk_reward": f"1:{rr:.2f}",
        }

    @staticmethod
    def _nearest_level_below(price: float, levels: List[float]) -> Optional[float]:
        below = [lvl for lvl in levels if lvl < price]
        return max(below) if below else None

    @staticmethod
    def _nearest_level_above(price: float, levels: List[float]) -> Optional[float]:
        above = [lvl for lvl in levels if lvl > price]
        return min(above) if above else None

    # ─────────────────────── Message Formatting ─────────────────────── #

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
        signal_color = {"LONG": "🔷", "SHORT": "🔻", None: "⚪️"}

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
            trend_desc = (
                trend_desc.replace("صعودی قوی", "Strong Bullish")
                .replace("صعودی", "Bullish")
            )
        elif "نزولی" in trend_desc:
            trend_desc = (
                trend_desc.replace("نزولی قوی", "Strong Bearish")
                .replace("نزولی", "Bearish")
            )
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
            tp1, tp2 = (
                signal["take_profit"] if isinstance(signal["take_profit"], tuple) else (None, None)
            )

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
        if entry == 0:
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
        signal = analysis.get("signal", {})
        sentiment = analysis.get("sentiment", {})

        if not signal.get("type"):
            return False

        if sentiment.get("confidence") not in ("HIGH", "MEDIUM"):
            return False

        return True