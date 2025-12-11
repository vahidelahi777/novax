"""
SMC Signal Generator
Combines HTF trend analysis with LTF entry triggers for high-probability signals
"""

from typing import List, Optional, Dict, Tuple
import pandas as pd
from datetime import datetime, timedelta
import uuid

from .types import (
    TradingSignal, SignalSide, TrendType, Timeframe,
    OrderBlock, StructureBreak, MarketStructure, OrderBlockType
)
from .market_structure import StructureDetector
from .order_blocks import OrderBlockDetector
from ..config.settings import SMCConfig


class SMCSignalGenerator:
    """
    Multi-timeframe SMC signal generator
    
    Strategy Logic:
    1. HTF (1h): Identify overall trend direction
    2. LTF (5min): Find precise entry opportunities
    3. Confirmation: Look for OB taps + rejection + LTF BOS
    4. Risk Management: Calculate SL/TP based on structure
    """
    
    def __init__(self, config: SMCConfig):
        self.config = config
        self.structure_detector = StructureDetector(
            lookback=config.swing_lookback,
            strength=config.swing_strength
        )
        self.ob_detector = OrderBlockDetector(
            min_impulse_pips=config.ob_min_impulse_pips,
            max_age_candles=config.ob_max_age_candles,
            zone_buffer_percent=config.ob_buffer_percent
        )
        
    def generate_signals(
        self,
        htf_data: pd.DataFrame,
        ltf_data: pd.DataFrame,
        symbol: str = "XAU/USD",
        htf_timeframe: Timeframe = Timeframe.H1,
        ltf_timeframe: Timeframe = Timeframe.M5,
        current_price: Optional[float] = None
    ) -> List[TradingSignal]:
        """
        Generate trading signals from multi-timeframe analysis
        
        Args:
            htf_data: Higher timeframe candle data
            ltf_data: Lower timeframe candle data
            htf_timeframe: HTF timeframe enum
            ltf_timeframe: LTF timeframe enum
            current_price: Current market price (uses latest close if not provided)
            
        Returns:
            List of generated trading signals
        """
        signals = []
        
        if htf_data.empty or ltf_data.empty:
            return signals
            
        # Use latest close as current price if not provided
        if current_price is None:
            current_price = float(ltf_data['close'].iloc[-1])
        
        # Step 1: Analyze HTF structure for bias
        htf_structure = self.structure_detector.analyze_full_structure(htf_data, htf_timeframe)
        
        # Step 2: Analyze LTF structure for entries
        ltf_structure = self.structure_detector.analyze_full_structure(ltf_data, ltf_timeframe)
        
        # Step 3: Get HTF order blocks for key zones
        htf_bos_events = htf_structure.metadata.get('bos_events', [])
        htf_obs = self.ob_detector.detect_all_obs(
            htf_data, 
            htf_bos_events,  # Pass BOS events list, not structure
            htf_timeframe
        )
        active_htf_obs = self.ob_detector.get_active_obs(htf_obs, current_price)
        
        # Step 4: Check for signal opportunities
        if htf_structure.is_bullish:
            # Look for long opportunities
            signal = self._check_long_opportunity(
                htf_structure, ltf_structure,
                active_htf_obs, ltf_data,
                current_price, symbol, htf_timeframe, ltf_timeframe
            )
            if signal:
                signals.append(signal)
                
        elif htf_structure.is_bearish:
            # Look for short opportunities
            signal = self._check_short_opportunity(
                htf_structure, ltf_structure,
                active_htf_obs, ltf_data,
                current_price, symbol, htf_timeframe, ltf_timeframe
            )
            if signal:
                signals.append(signal)
        
        return signals
    
    def _check_long_opportunity(
        self,
        htf_structure: MarketStructure,
        ltf_structure: MarketStructure,
        htf_obs: List[OrderBlock],
        ltf_data: pd.DataFrame,
        current_price: float,
        symbol: str,
        htf_timeframe: Timeframe,
        ltf_timeframe: Timeframe
    ) -> Optional[TradingSignal]:
        """Check for valid long signal opportunity"""
        
        # Find bullish OBs below current price
        bullish_obs = [ob for ob in htf_obs if ob.type == OrderBlockType.BULLISH]
        
        if not bullish_obs:
            return None
        
        # Sort by distance to current price (closest first)
        bullish_obs.sort(key=lambda ob: abs(current_price - ob.zone_high))
        
        for ob in bullish_obs:
            # Check if price is near OB zone
            if self._is_price_near_ob(current_price, ob, 'long'):
                
                # Check for rejection candle pattern
                rejection = self._check_rejection_pattern(ltf_data, 'long', ob)
                
                if rejection:
                    # Look for LTF BOS confirmation
                    ltf_bos = self._check_ltf_bos_confirmation(ltf_structure, 'long')
                    
                    if ltf_bos:
                        # Generate the signal
                        signal = self._create_long_signal(
                            ob, ltf_structure, htf_structure,
                            current_price, ltf_bos,
                            htf_timeframe, ltf_timeframe
                        )
                        return signal
        
        return None
    
    def _check_short_opportunity(
        self,
        htf_structure: MarketStructure,
        ltf_structure: MarketStructure,
        htf_obs: List[OrderBlock],
        ltf_data: pd.DataFrame,
        current_price: float,
        symbol: str,
        htf_timeframe: Timeframe,
        ltf_timeframe: Timeframe
    ) -> Optional[TradingSignal]:
        """Check for valid short signal opportunity"""
        
        # Find bearish OBs above current price
        bearish_obs = [ob for ob in htf_obs if ob.type == OrderBlockType.BEARISH]
        
        if not bearish_obs:
            return None
        
        # Sort by distance to current price (closest first)
        bearish_obs.sort(key=lambda ob: abs(current_price - ob.zone_low))
        
        for ob in bearish_obs:
            # Check if price is near OB zone
            if self._is_price_near_ob(current_price, ob, 'short'):
                
                # Check for rejection candle pattern
                rejection = self._check_rejection_pattern(ltf_data, 'short', ob)
                
                if rejection:
                    # Look for LTF BOS confirmation
                    ltf_bos = self._check_ltf_bos_confirmation(ltf_structure, 'short')
                    
                    if ltf_bos:
                        # Generate the signal
                        signal = self._create_short_signal(
                            ob, ltf_structure, htf_structure,
                            current_price, ltf_bos,
                            htf_timeframe, ltf_timeframe
                        )
                        return signal
        
        return None
    
    def _is_price_near_ob(
        self,
        current_price: float,
        ob: OrderBlock,
        direction: str
    ) -> bool:
        """Check if price is within or near OB zone"""
        
        if direction == 'long':
            # For long, price should be at or below OB high
            return ob.zone_low <= current_price <= ob.zone_high * 1.001  # Small buffer
        else:
            # For short, price should be at or above OB low
            return ob.zone_high >= current_price >= ob.zone_low * 0.999  # Small buffer
    
    def _check_rejection_pattern(
        self,
        ltf_data: pd.DataFrame,
        direction: str,
        ob: OrderBlock
    ) -> bool:
        """
        Check for rejection candle pattern at OB
        
        Rejection criteria:
        - For long: Bullish candle with wick into OB zone
        - For short: Bearish candle with wick into OB zone
        - Body should be strong (>50% of range)
        """
        
        if len(ltf_data) < 3:
            return False
        
        # Check last 3 candles for rejection
        for i in range(-3, 0):
            candle = ltf_data.iloc[i]
            
            open_price = float(candle['open'])
            close_price = float(candle['close'])
            high_price = float(candle['high'])
            low_price = float(candle['low'])
            
            candle_range = high_price - low_price
            if candle_range == 0:
                continue
            
            body_size = abs(close_price - open_price)
            body_pct = body_size / candle_range
            
            if direction == 'long':
                # Bullish rejection: close > open, wick touched OB
                if close_price > open_price and body_pct > 0.5:
                    # Check if low touched OB zone
                    if ob.zone_low <= low_price <= ob.zone_high:
                        return True
            else:
                # Bearish rejection: close < open, wick touched OB
                if close_price < open_price and body_pct > 0.5:
                    # Check if high touched OB zone
                    if ob.zone_low <= high_price <= ob.zone_high:
                        return True
        
        return False
    
    def _check_ltf_bos_confirmation(
        self,
        ltf_structure: MarketStructure,
        direction: str
    ) -> Optional[StructureBreak]:
        """Check for recent LTF BOS in signal direction"""
        
        bos_events = ltf_structure.metadata.get('bos_events', [])
        
        if not bos_events:
            return None
        
        # Check most recent BOS events (last 3)
        for bos in bos_events[-3:]:
            if direction == 'long' and bos.direction == SignalSide.BUY:
                return bos
            elif direction == 'short' and bos.direction == SignalSide.SELL:
                return bos
        
        return None
    
    def _create_long_signal(
        self,
        ob: OrderBlock,
        ltf_structure: MarketStructure,
        htf_structure: MarketStructure,
        current_price: float,
        ltf_bos: StructureBreak,
        htf_timeframe: Timeframe,
        ltf_timeframe: Timeframe
    ) -> TradingSignal:
        """Create a long trading signal"""
        
        # Entry: At or near OB high
        entry_price = ob.zone_high
        
        # Stop Loss: Below OB low with buffer
        sl_buffer = (ob.zone_high - ob.zone_low) * 0.1
        stop_loss = ob.zone_low - sl_buffer
        
        # Take Profit levels based on structure
        risk = entry_price - stop_loss
        tp_levels = self._calculate_tp_levels(
            entry_price, risk, 'long',
            htf_structure, ltf_structure
        )
        
        # Calculate confidence score
        confidence = self._calculate_confidence(
            ob, ltf_structure, htf_structure,
            ltf_bos, 'long'
        )
        
        # Calculate risk metrics
        risk_pips = abs(entry_price - stop_loss) * 10000  # Assuming forex
        rr_ratio = (tp_levels[0] - entry_price) / risk if risk > 0 else 0
        
        signal = TradingSignal(
            signal_id=str(uuid.uuid4()),
            side=SignalSide.BUY,
            symbol=symbol,
            entry_price=entry_price,
            stop_loss=stop_loss,
            take_profits=tp_levels,
            htf_trend=htf_structure.trend,
            ltf_trend=ltf_structure.trend,
            generated_at=datetime.utcnow(),
            valid_until=datetime.utcnow() + timedelta(hours=4),
            confidence_score=confidence,
            order_block=ob,
            structure_break=ltf_bos,
            htf_structure=htf_structure,
            ltf_structure=ltf_structure,
            risk_reward_ratio=rr_ratio,
            risk_amount_pips=risk_pips
        )
        
        return signal
    
    def _create_short_signal(
        self,
        ob: OrderBlock,
        ltf_structure: MarketStructure,
        htf_structure: MarketStructure,
        current_price: float,
        ltf_bos: StructureBreak,
        htf_timeframe: Timeframe,
        ltf_timeframe: Timeframe
    ) -> TradingSignal:
        """Create a short trading signal"""
        
        # Entry: At or near OB low
        entry_price = ob.zone_low
        
        # Stop Loss: Above OB high with buffer
        sl_buffer = (ob.zone_high - ob.zone_low) * 0.1
        stop_loss = ob.zone_high + sl_buffer
        
        # Take Profit levels based on structure
        risk = stop_loss - entry_price
        tp_levels = self._calculate_tp_levels(
            entry_price, risk, 'short',
            htf_structure, ltf_structure
        )
        
        # Calculate confidence score
        confidence = self._calculate_confidence(
            ob, ltf_structure, htf_structure,
            ltf_bos, 'short'
        )
        
        # Calculate risk metrics
        risk_pips = abs(stop_loss - entry_price) * 10000  # Assuming forex
        rr_ratio = (entry_price - tp_levels[0]) / risk if risk > 0 else 0
        
        signal = TradingSignal(
            signal_id=str(uuid.uuid4()),
            side=SignalSide.SELL,
            symbol="XAU/USD",  # TODO: Make dynamic
            entry_price=entry_price,
            stop_loss=stop_loss,
            take_profits=tp_levels,
            htf_trend=htf_structure.trend,
            ltf_trend=ltf_structure.trend,
            generated_at=datetime.utcnow(),
            valid_until=datetime.utcnow() + timedelta(hours=4),
            confidence_score=confidence,
            order_block=ob,
            structure_break=ltf_bos,
            htf_structure=htf_structure,
            ltf_structure=ltf_structure,
            risk_reward_ratio=rr_ratio,
            risk_amount_pips=risk_pips
        )
        
        return signal
    
    def _calculate_tp_levels(
        self,
        entry: float,
        risk: float,
        direction: str,
        htf_structure: MarketStructure,
        ltf_structure: MarketStructure
    ) -> List[float]:
        """
        Calculate multiple TP levels based on:
        1. Risk:Reward ratios (2R, 3R, 5R)
        2. Structure levels (swing highs/lows)
        """
        
        tp_levels = []
        
        if direction == 'long':
            # TP1: 2R
            tp_levels.append(entry + (risk * 2))
            
            # TP2: 3R or next swing high
            tp2 = entry + (risk * 3)
            if htf_structure.swing_highs:
                recent_high = max([sh.price for sh in htf_structure.swing_highs[-3:]])
                if recent_high > entry:
                    tp2 = min(tp2, recent_high)
            tp_levels.append(tp2)
            
            # TP3: 5R
            tp_levels.append(entry + (risk * 5))
        else:
            # TP1: 2R
            tp_levels.append(entry - (risk * 2))
            
            # TP2: 3R or next swing low
            tp2 = entry - (risk * 3)
            if htf_structure.swing_lows:
                recent_low = min([sl.price for sl in htf_structure.swing_lows[-3:]])
                if recent_low < entry:
                    tp2 = max(tp2, recent_low)
            tp_levels.append(tp2)
            
            # TP3: 5R
            tp_levels.append(entry - (risk * 5))
        
        return tp_levels
    
    def _calculate_confidence(
        self,
        ob: OrderBlock,
        ltf_structure: MarketStructure,
        htf_structure: MarketStructure,
        ltf_bos: StructureBreak,
        direction: str
    ) -> float:
        """
        Calculate signal confidence score (0-100)
        
        Factors:
        - HTF and LTF alignment: +30
        - OB quality (impulse strength): +20
        - Fresh OB (low touches): +20
        - Recent BOS: +15
        - Strong structure: +15
        """
        
        confidence = 0.0
        
        # HTF and LTF trend alignment
        if htf_structure.trend == ltf_structure.trend:
            confidence += 30.0
        elif not ltf_structure.is_ranging:
            confidence += 15.0
        
        # OB quality based on impulse strength
        if ob.impulse_strength > 50000:  # Strong impulse
            confidence += 20.0
        elif ob.impulse_strength > 30000:  # Medium impulse
            confidence += 15.0
        else:
            confidence += 10.0
        
        # Fresh OB (fewer touches = higher confidence)
        if ob.touch_count == 0:
            confidence += 20.0
        elif ob.touch_count == 1:
            confidence += 15.0
        elif ob.touch_count == 2:
            confidence += 10.0
        
        # Recent BOS confirmation
        if ltf_bos:
            confidence += 15.0
        
        # Strong market structure (multiple swing points)
        if direction == 'long':
            if len(htf_structure.swing_lows) >= 3:
                confidence += 15.0
        else:
            if len(htf_structure.swing_highs) >= 3:
                confidence += 15.0
        
        return min(confidence, 100.0)
    
    def filter_signals_by_confidence(
        self,
        signals: List[TradingSignal],
        min_confidence: float = 60.0
    ) -> List[TradingSignal]:
        """Filter signals by minimum confidence threshold"""
        return [s for s in signals if s.confidence_score >= min_confidence]
    
    def filter_signals_by_rr(
        self,
        signals: List[TradingSignal],
        min_rr: float = 2.0
    ) -> List[TradingSignal]:
        """Filter signals by minimum risk:reward ratio"""
        return [s for s in signals if s.risk_reward_ratio >= min_rr]
