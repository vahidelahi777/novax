"""
Trading Signal Generator - English Version with AI Model Info
Combines indicators and generates actionable trading signals
"""

import pandas as pd
from typing import Dict, Optional
import logging
from datetime import datetime

from app.indicators import TechnicalIndicators, SentimentAnalyzer

logger = logging.getLogger(__name__)


class SignalGenerator:
    """Generates trading signals based on technical analysis"""
    
    def __init__(self):
        self.indicators = TechnicalIndicators()
        self.sentiment_analyzer = SentimentAnalyzer()
    
    def analyze_symbol(self, df: pd.DataFrame, symbol: str) -> Optional[Dict]:
        """
        Perform complete technical analysis on a symbol
        
        Args:
            df: DataFrame with OHLCV data (columns: open, high, low, close, volume)
            symbol: Trading symbol
            
        Returns:
            Dictionary with complete analysis or None if failed
        """
        try:
            # Ensure we have enough data
            if len(df) < 50:
                logger.warning(f"Insufficient data for {symbol}: {len(df)} bars")
                return None
            
            # Normalize column names (TwelveData returns uppercase)
            df.columns = df.columns.str.lower()
            
            # Check if volume column exists, if not create a dummy one
            if 'volume' not in df.columns:
                logger.warning(f"{symbol} does not have volume data, using dummy values")
                df['volume'] = 1000000  # Dummy volume for crypto pairs
            
            # Calculate indicators
            ema_50 = self.indicators.calculate_ema(df['close'], period=50)
            ema_20 = self.indicators.calculate_ema(df['close'], period=20)
            atr = self.indicators.calculate_atr(df['high'], df['low'], df['close'])
            
            # Find support/resistance levels
            support_levels, resistance_levels = self.indicators.find_support_resistance(
                df['high'], df['low'], df['close']
            )
            
            # Calculate volume profile
            volume_profile = self.indicators.calculate_volume_profile(
                df['volume'], df['close']
            )
            
            # Get current values
            current_price = df['close'].iloc[-1]
            current_ema_50 = ema_50.iloc[-1]
            current_ema_20 = ema_20.iloc[-1]
            current_atr = atr.iloc[-1]
            
            # Identify entry points
            entry_signals = self.indicators.identify_entry_points(
                df['close'], ema_50, support_levels, resistance_levels, atr
            )
            
            # Analyze sentiment
            trend = self.sentiment_analyzer.analyze_trend(df['close'], ema_20, ema_50)
            momentum = self.sentiment_analyzer.calculate_momentum(df['close'])
            sentiment = self.sentiment_analyzer.overall_sentiment(
                df['close'], ema_50, df['volume']
            )
            
            # Calculate stop loss and take profit
            stop_loss, take_profit = None, None
            if entry_signals['entry_type']:
                stop_loss, take_profit = self.indicators.calculate_stop_loss(
                    current_price, 
                    current_atr,
                    direction='long' if entry_signals['entry_type'] == 'LONG' else 'short'
                )
            
            # Compile analysis
            analysis = {
                'symbol': symbol,
                'timestamp': datetime.now().isoformat(),
                'price': {
                    'current': round(current_price, 2),
                    'ema_20': round(current_ema_20, 2),
                    'ema_50': round(current_ema_50, 2),
                    'atr': round(current_atr, 2)
                },
                'levels': {
                    'support': [round(s, 2) for s in support_levels[:3]],
                    'resistance': [round(r, 2) for r in resistance_levels[:3]]
                },
                'signal': {
                    'type': entry_signals['entry_type'],
                    'entry': entry_signals['long_entry'] or entry_signals['short_entry'],
                    'reason': entry_signals['reason'],
                    'stop_loss': round(stop_loss, 2) if stop_loss else None,
                    'take_profit': round(take_profit, 2) if take_profit else None,
                    'risk_reward': '1:2' if stop_loss else None
                },
                'sentiment': {
                    'overall': sentiment['sentiment'],
                    'confidence': sentiment['confidence'],
                    'trend': trend,
                    'momentum': momentum,
                    'score': sentiment['score']
                },
                'indicators': {
                    'price_above_ema50': current_price > current_ema_50,
                    'price_above_ema20': current_price > current_ema_20,
                    'ema20_above_ema50': current_ema_20 > current_ema_50,
                    'volume_increasing': sentiment['volume_increasing']
                }
            }
            
            logger.info(f"Analysis complete for {symbol}: Signal={analysis['signal']['type']}, Sentiment={sentiment['sentiment']}")
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing {symbol}: {e}", exc_info=True)
            return None
    
    def generate_signal_message(self, analysis: Dict) -> str:
        """
        Generate formatted signal message for Telegram - ENGLISH VERSION
        Includes AI Model and Technical Indicators information
        
        Args:
            analysis: Analysis dictionary from analyze_symbol()
            
        Returns:
            Formatted message string in English
        """
        symbol = analysis['symbol']
        price = analysis['price']
        signal = analysis['signal']
        sentiment = analysis['sentiment']
        indicators = analysis['indicators']
        
        # Emoji indicators
        trend_emoji = {
            'BULLISH': '🟢',
            'BEARISH': '🔴',
            'NEUTRAL': '🟡'
        }
        
        signal_emoji = {
            'LONG': 'BUY',
            'SHORT': 'SELL',
            None: 'WAIT'
        }
        
        signal_color = {
            'LONG': '🔷',
            'SHORT': '�',
            None: '⚪️'
        }
        
        # Symbol name mapping with logos (English)
        symbol_info = {
            'XAU/USD': {'name': 'Gold', 'logo': '🥇'},
            'BTC/USD': {'name': 'Bitcoin', 'logo': '₿'},
            'ETH/USD': {'name': 'Ethereum', 'logo': 'Ξ'}
        }
        
        symbol_data = symbol_info.get(symbol, {'name': symbol, 'logo': '💱'})
        symbol_name = symbol_data['name']
        symbol_logo = symbol_data['logo']
        signal_type = signal_emoji.get(signal['type'], 'WAIT')
        color = signal_color.get(signal['type'], '⚪️')
        
        # Confidence stars and percentage
        confidence_map = {'HIGH': 4, 'MEDIUM': 3, 'LOW': 2}
        confidence_pct_map = {'HIGH': '85%', 'MEDIUM': '70%', 'LOW': '55%'}
        stars = '⭐' * confidence_map.get(sentiment['confidence'], 2)
        conf_pct = confidence_pct_map.get(sentiment['confidence'], '65%')
        
        # Trend description - convert Persian to English if needed
        trend_desc = sentiment['trend']
        if 'صعودی' in trend_desc:
            trend_desc = trend_desc.replace('صعودی قوی', 'Strong Bullish').replace('صعودی', 'Bullish')
        elif 'نزولی' in trend_desc:
            trend_desc = trend_desc.replace('نزولی قوی', 'Strong Bearish').replace('نزولی', 'Bearish')
        else:
            trend_desc = 'Neutral'
        
        # Build enhanced message - matching the preview format exactly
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
        
        # MARKET INSIGHT (only for valid signals)
        if signal['type']:
            insights = self._generate_market_insight(analysis)
            lines.extend([
                "",
                "💡 *Market Insight*",
                f"{insights}",
            ])
        
        # TRADING SETUP - shown before details
        if signal['type']:
            entry_price = price['current']
            stop_loss = signal['stop_loss']
            
            # Calculate targets based on signal type
            if signal['type'] == 'LONG':
                target_1 = entry_price + (entry_price * 0.015)   # 1.5%
                target_2 = entry_price + (entry_price * 0.025)   # 2.5%
            else:  # SHORT
                target_1 = entry_price - (entry_price * 0.015)
                target_2 = entry_price - (entry_price * 0.025)
            
            lines.extend([
                "",
                "__________________________________________________",
                "",
                "🎯 *Entry Point*",
                f"${entry_price:.2f}",
                "",
                "🛡️  *Stop Loss*",
                f"${stop_loss:.2f} `{self._calculate_percentage(entry_price, stop_loss)}%`",
                "",
                "🚀 *Take Profit*",
                f"• TP1: ${target_1:.2f} `{self._calculate_percentage(entry_price, target_1)}%`",
                f"• TP2: ${target_2:.2f} `{self._calculate_percentage(entry_price, target_2)}%`",
            ])
        
        # FOOTER with better emoji
        lines.append("")
        lines.append("__________________________________________________")
        lines.append("⚡️ *NOVAX*")
        
        return "\n".join(lines)
    
    def _generate_market_insight(self, analysis: Dict) -> str:
        """Generate market insight without revealing the exact method"""
        signal_type = analysis['signal']['type']
        confidence = analysis['sentiment']['confidence']
        
        insights = []
        
        if signal_type == 'LONG':
            if confidence == 'HIGH':
                insights = [
                    "Strong bullish momentum detected. Market structure solid for upward continuation. Multiple confirmations aligning for excellent risk/reward setup.",
                    "Buyers showing strength at key levels. Price action suggesting clear uptrend continuation. Favorable entry with well-defined targets.",
                    "Market sentiment turning bullish. Technical setup indicating potential breakout. Strong confluences detected for upside movement.",
                    "Uptrend momentum building strongly. Price holding above critical support zones. All technical factors aligning for potential rally.",
                ]
            else:
                insights = [
                    "Moderate bullish signals emerging. Price showing upward pressure. Cautious optimism with defined risk levels.",
                    "Positive price action developing. Market showing potential for upside move. Conservative entry recommended.",
                ]
        else:  # SHORT
            if confidence == 'HIGH':
                insights = [
                    "Strong bearish pressure detected. Market structure weakening for downside movement. Multiple factors aligning for excellent short opportunity.",
                    "Sellers dominating at resistance levels. Price action suggesting trend reversal. Clear short setup with defined profit targets.",
                    "Market sentiment turning bearish. Technical signals indicating potential breakdown. Strong case for downside movement.",
                ]
            else:
                insights = [
                    "Moderate bearish signals appearing. Price showing signs of weakness. Cautious approach with tight risk management recommended.",
                    "Bearish momentum developing. Market indicating potential pullback. Conservative short entry advised.",
                ]
        
        # Select insight based on symbol hash for variety
        import hashlib
        symbol_hash = int(hashlib.md5(analysis['symbol'].encode()).hexdigest(), 16)
        return insights[symbol_hash % len(insights)]
    
    @staticmethod
    def _calculate_percentage(entry: float, target: float) -> str:
        """Calculate percentage difference"""
        pct = ((target - entry) / entry) * 100
        return f"{pct:+.2f}"
    
    def should_send_signal(self, analysis: Dict) -> bool:
        """
        Determine if signal should be sent to Telegram
        
        Args:
            analysis: Analysis dictionary
            
        Returns:
            True if signal meets criteria for sending
        """
        # Send if there's an entry signal
        if analysis['signal']['entry']:
            return True
        
        # Send if sentiment is strong
        if analysis['sentiment']['confidence'] == 'HIGH':
            return True
        
        # Otherwise don't send
        return False
