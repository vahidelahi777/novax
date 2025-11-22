"""
Technical Indicators Module
Implements various technical analysis indicators using pandas and numpy
"""

import pandas as pd
import numpy as np
from typing import Tuple, List, Optional
import logging

logger = logging.getLogger(__name__)


class TechnicalIndicators:
    """Collection of technical analysis indicators"""
    
    @staticmethod
    def calculate_ema(data: pd.Series, period: int = 50) -> pd.Series:
        """
        Calculate Exponential Moving Average
        
        Args:
            data: Price series (typically close prices)
            period: EMA period (default: 50)
            
        Returns:
            EMA series
        """
        ema = data.ewm(span=period, adjust=False).mean()
        logger.debug(f"Calculated EMA{period}")
        return ema
    
    @staticmethod
    def calculate_atr(high: pd.Series, low: pd.Series, close: pd.Series, 
                     period: int = 14) -> pd.Series:
        """
        Calculate Average True Range
        
        Args:
            high: High price series
            low: Low price series
            close: Close price series
            period: ATR period (default: 14)
            
        Returns:
            ATR series
        """
        # True Range calculation
        tr1 = high - low
        tr2 = abs(high - close.shift(1))
        tr3 = abs(low - close.shift(1))
        
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=period).mean()
        
        logger.debug(f"Calculated ATR{period}")
        return atr
    
    @staticmethod
    def find_support_resistance(high: pd.Series, low: pd.Series, close: pd.Series,
                                lookback: int = 20, num_levels: int = 5) -> Tuple[List[float], List[float]]:
        """
        Identify Support and Resistance levels (SR Boxes)
        
        Args:
            high: High price series
            low: Low price series
            close: Close price series
            lookback: Number of periods to look back
            num_levels: Number of SR levels to identify
            
        Returns:
            Tuple of (support_levels, resistance_levels)
        """
        recent_high = high.tail(lookback)
        recent_low = low.tail(lookback)
        recent_close = close.tail(lookback)
        
        # Find local maxima for resistance
        resistance_candidates = []
        for i in range(2, len(recent_high) - 2):
            if (recent_high.iloc[i] > recent_high.iloc[i-1] and 
                recent_high.iloc[i] > recent_high.iloc[i-2] and
                recent_high.iloc[i] > recent_high.iloc[i+1] and 
                recent_high.iloc[i] > recent_high.iloc[i+2]):
                resistance_candidates.append(recent_high.iloc[i])
        
        # Find local minima for support
        support_candidates = []
        for i in range(2, len(recent_low) - 2):
            if (recent_low.iloc[i] < recent_low.iloc[i-1] and 
                recent_low.iloc[i] < recent_low.iloc[i-2] and
                recent_low.iloc[i] < recent_low.iloc[i+1] and 
                recent_low.iloc[i] < recent_low.iloc[i+2]):
                support_candidates.append(recent_low.iloc[i])
        
        # Get strongest levels
        current_price = close.iloc[-1]
        
        resistance_levels = sorted(set(resistance_candidates), reverse=True)[:num_levels]
        resistance_levels = [r for r in resistance_levels if r > current_price]
        
        support_levels = sorted(set(support_candidates), reverse=True)[:num_levels]
        support_levels = [s for s in support_levels if s < current_price]
        
        logger.debug(f"Found {len(support_levels)} support and {len(resistance_levels)} resistance levels")
        return support_levels, resistance_levels
    
    @staticmethod
    def calculate_volume_profile(volume: pd.Series, close: pd.Series, 
                                 bins: int = 20) -> pd.DataFrame:
        """
        Calculate Volume Profile (VP Right)
        
        Args:
            volume: Volume series
            close: Close price series
            bins: Number of price bins
            
        Returns:
            DataFrame with price levels and volume distribution
        """
        df = pd.DataFrame({'close': close, 'volume': volume})
        df = df.dropna()
        
        # Create price bins
        df['price_bin'] = pd.cut(df['close'], bins=bins)
        
        # Aggregate volume by price bin
        volume_profile = df.groupby('price_bin')['volume'].sum().sort_values(ascending=False)
        
        logger.debug(f"Calculated Volume Profile with {bins} bins")
        return volume_profile.to_frame()
    
    @staticmethod
    def calculate_stop_loss(entry_price: float, atr_value: float, 
                           multiplier: float = 2.0, 
                           direction: str = 'long') -> Tuple[float, float]:
        """
        Calculate Stop Loss and Take Profit levels
        
        Args:
            entry_price: Entry price
            atr_value: Current ATR value
            multiplier: ATR multiplier for SL (default: 2.0)
            direction: 'long' or 'short'
            
        Returns:
            Tuple of (stop_loss, take_profit)
        """
        if direction.lower() == 'long':
            stop_loss = entry_price - (atr_value * multiplier)
            take_profit = entry_price + (atr_value * multiplier * 2)  # 2:1 reward/risk
        else:  # short
            stop_loss = entry_price + (atr_value * multiplier)
            take_profit = entry_price - (atr_value * multiplier * 2)
        
        sl_percentage = abs((stop_loss - entry_price) / entry_price * 100)
        
        logger.debug(f"{direction.upper()} - SL: {stop_loss:.2f} ({sl_percentage:.2f}%), TP: {take_profit:.2f}")
        return stop_loss, take_profit
    
    @staticmethod
    def identify_entry_points(close: pd.Series, ema: pd.Series, 
                             support_levels: List[float], 
                             resistance_levels: List[float],
                             atr: pd.Series) -> dict:
        """
        Identify potential entry points for trades
        
        Args:
            close: Close price series
            ema: EMA series
            support_levels: List of support levels
            resistance_levels: List of resistance levels
            atr: ATR series
            
        Returns:
            Dictionary with entry signals
        """
        current_price = close.iloc[-1]
        current_ema = ema.iloc[-1]
        current_atr = atr.iloc[-1]
        
        signals = {
            'long_entry': False,
            'short_entry': False,
            'entry_type': None,
            'reason': []
        }
        
        # Long entry conditions
        if current_price > current_ema:
            signals['reason'].append('Price above EMA50')
            
            # Check if near support
            for support in support_levels:
                if abs(current_price - support) < current_atr:
                    signals['long_entry'] = True
                    signals['entry_type'] = 'LONG'
                    signals['reason'].append(f'Near support level: {support:.2f}')
                    break
        
        # Short entry conditions
        elif current_price < current_ema:
            signals['reason'].append('Price below EMA50')
            
            # Check if near resistance
            for resistance in resistance_levels:
                if abs(current_price - resistance) < current_atr:
                    signals['short_entry'] = True
                    signals['entry_type'] = 'SHORT'
                    signals['reason'].append(f'Near resistance level: {resistance:.2f}')
                    break
        
        logger.debug(f"Entry signals: {signals}")
        return signals


class SentimentAnalyzer:
    """Analyzes market sentiment based on price action and indicators"""
    
    @staticmethod
    def analyze_trend(close: pd.Series, ema_short: pd.Series, 
                     ema_long: pd.Series) -> str:
        """
        Analyze overall trend
        
        Args:
            close: Close price series
            ema_short: Short-term EMA
            ema_long: Long-term EMA
            
        Returns:
            Trend direction: 'BULLISH', 'BEARISH', or 'NEUTRAL'
        """
        current_price = close.iloc[-1]
        current_ema_short = ema_short.iloc[-1]
        current_ema_long = ema_long.iloc[-1]
        
        if current_price > current_ema_short > current_ema_long:
            return 'BULLISH'
        elif current_price < current_ema_short < current_ema_long:
            return 'BEARISH'
        else:
            return 'NEUTRAL'
    
    @staticmethod
    def calculate_momentum(close: pd.Series, period: int = 14) -> str:
        """
        Calculate price momentum
        
        Args:
            close: Close price series
            period: Period for momentum calculation
            
        Returns:
            Momentum strength: 'STRONG', 'MODERATE', or 'WEAK'
        """
        returns = close.pct_change(period).iloc[-1] * 100
        
        if abs(returns) > 5:
            return 'STRONG'
        elif abs(returns) > 2:
            return 'MODERATE'
        else:
            return 'WEAK'
    
    @staticmethod
    def overall_sentiment(close: pd.Series, ema: pd.Series, 
                         volume: pd.Series) -> dict:
        """
        Calculate overall market sentiment
        
        Args:
            close: Close price series
            ema: EMA series
            volume: Volume series
            
        Returns:
            Dictionary with sentiment analysis
        """
        # Price vs EMA
        price_above_ema = close.iloc[-1] > ema.iloc[-1]
        
        # Volume trend
        avg_volume = volume.tail(20).mean()
        current_volume = volume.iloc[-1]
        volume_increasing = current_volume > avg_volume
        
        # Price momentum
        price_change = ((close.iloc[-1] - close.iloc[-5]) / close.iloc[-5]) * 100
        
        # Calculate sentiment score
        score = 0
        if price_above_ema:
            score += 3
        if volume_increasing:
            score += 2
        if price_change > 0:
            score += 3
        
        # Determine sentiment
        if score >= 6:
            sentiment = 'BULLISH'
            confidence = 'HIGH'
        elif score >= 4:
            sentiment = 'BULLISH'
            confidence = 'MODERATE'
        elif score <= 2:
            sentiment = 'BEARISH'
            confidence = 'HIGH'
        elif score <= 3:
            sentiment = 'BEARISH'
            confidence = 'MODERATE'
        else:
            sentiment = 'NEUTRAL'
            confidence = 'LOW'
        
        return {
            'sentiment': sentiment,
            'confidence': confidence,
            'score': score,
            'price_above_ema': price_above_ema,
            'volume_increasing': volume_increasing,
            'price_change': round(price_change, 2)
        }
