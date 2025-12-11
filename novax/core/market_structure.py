"""
Market Structure Detection Engine
Implements swing detection, trend classification, and BOS/CHoCH detection
"""

import pandas as pd
import numpy as np
from typing import List, Optional, Tuple
from datetime import datetime
import logging

from .types import (
    SwingPoint, SwingType, MarketStructure, TrendType,
    StructureBreak, StructureBreakType, SignalSide, Timeframe
)

logger = logging.getLogger(__name__)


class StructureDetector:
    """
    Detects market structure elements:
    - Swing Highs and Swing Lows
    - Higher Highs / Higher Lows (bullish trend)
    - Lower Highs / Lower Lows (bearish trend)
    - Break of Structure (BOS)
    - Change of Character (CHoCH)
    """
    
    def __init__(
        self,
        lookback: int = 5,
        strength: int = 2
    ):
        """
        Args:
            lookback: Number of candles to check on each side
            strength: Minimum number of candles that must be lower/higher
        """
        self.lookback = lookback
        self.strength = strength
        
    def detect_swings(
        self,
        df: pd.DataFrame,
        timeframe: Timeframe
    ) -> Tuple[List[SwingPoint], List[SwingPoint]]:
        """
        Detect swing highs and swing lows in the DataFrame
        
        Args:
            df: DataFrame with OHLC data (must have 'high', 'low' columns)
            timeframe: The timeframe of the data
            
        Returns:
            Tuple of (swing_highs, swing_lows)
        """
        swing_highs = []
        swing_lows = []
        
        # Need enough data
        if len(df) < self.lookback * 2 + 1:
            return swing_highs, swing_lows
        
        # Ensure timestamp column exists
        if 'timestamp' not in df.columns:
            df = df.reset_index()
        
        # Detect swing highs
        for i in range(self.lookback, len(df) - self.lookback):
            current_high = df.iloc[i]['high']
            
            # Check if current candle is higher than lookback candles on both sides
            is_swing_high = True
            
            # Check left side
            for j in range(i - self.lookback, i):
                if df.iloc[j]['high'] >= current_high:
                    is_swing_high = False
                    break
            
            # Check right side
            if is_swing_high:
                for j in range(i + 1, min(i + self.lookback + 1, len(df))):
                    if df.iloc[j]['high'] >= current_high:
                        is_swing_high = False
                        break
            
            if is_swing_high:
                swing_highs.append(SwingPoint(
                    type=SwingType.SWING_HIGH,
                    price=current_high,
                    index=i,
                    timestamp=pd.to_datetime(df.iloc[i]['timestamp']),
                    timeframe=timeframe
                ))
        
        # Detect swing lows
        for i in range(self.lookback, len(df) - self.lookback):
            current_low = df.iloc[i]['low']
            
            # Check if current candle is lower than lookback candles on both sides
            is_swing_low = True
            
            # Check left side
            for j in range(i - self.lookback, i):
                if df.iloc[j]['low'] <= current_low:
                    is_swing_low = False
                    break
            
            # Check right side
            if is_swing_low:
                for j in range(i + 1, min(i + self.lookback + 1, len(df))):
                    if df.iloc[j]['low'] <= current_low:
                        is_swing_low = False
                        break
            
            if is_swing_low:
                swing_lows.append(SwingPoint(
                    type=SwingType.SWING_LOW,
                    price=current_low,
                    index=i,
                    timestamp=pd.to_datetime(df.iloc[i]['timestamp']),
                    timeframe=timeframe
                ))
        
        logger.debug(f"Detected {len(swing_highs)} swing highs and {len(swing_lows)} swing lows")
        return swing_highs, swing_lows
    
    def classify_trend(
        self,
        swing_highs: List[SwingPoint],
        swing_lows: List[SwingPoint],
        min_swings: int = 3
    ) -> MarketStructure:
        """
        Classify market trend based on swing points
        
        Bullish: Series of Higher Highs (HH) and Higher Lows (HL)
        Bearish: Series of Lower Highs (LH) and Lower Lows (LL)
        Ranging: Mixed or insufficient structure
        
        Args:
            swing_highs: List of swing high points
            swing_lows: List of swing low points
            min_swings: Minimum swings needed for trend classification
            
        Returns:
            MarketStructure object with trend classification
        """
        structure = MarketStructure(
            trend=TrendType.UNKNOWN,
            timeframe=swing_highs[0].timeframe if swing_highs else Timeframe.M5,
            swing_highs=swing_highs,
            swing_lows=swing_lows
        )
        
        # Need minimum swings
        if len(swing_highs) < min_swings or len(swing_lows) < min_swings:
            structure.trend = TrendType.RANGING
            return structure
        
        # Analyze recent swing highs (last 3)
        recent_highs = swing_highs[-min_swings:]
        hh_count = 0
        for i in range(1, len(recent_highs)):
            if recent_highs[i].price > recent_highs[i-1].price:
                hh_count += 1
        
        # Analyze recent swing lows (last 3)
        recent_lows = swing_lows[-min_swings:]
        hl_count = 0
        for i in range(1, len(recent_lows)):
            if recent_lows[i].price > recent_lows[i-1].price:
                hl_count += 1
        
        ll_count = 0
        for i in range(1, len(recent_lows)):
            if recent_lows[i].price < recent_lows[i-1].price:
                ll_count += 1
        
        lh_count = 0
        for i in range(1, len(recent_highs)):
            if recent_highs[i].price < recent_highs[i-1].price:
                lh_count += 1
        
        # Classify trend
        bullish_score = hh_count + hl_count
        bearish_score = lh_count + ll_count
        
        if bullish_score >= min_swings:
            structure.trend = TrendType.BULLISH
            structure.last_hh = recent_highs[-1] if recent_highs else None
            structure.last_hl = recent_lows[-1] if recent_lows else None
        elif bearish_score >= min_swings:
            structure.trend = TrendType.BEARISH
            structure.last_lh = recent_highs[-1] if recent_highs else None
            structure.last_ll = recent_lows[-1] if recent_lows else None
        else:
            structure.trend = TrendType.RANGING
        
        logger.info(f"Trend classified as: {structure.trend.value}")
        return structure
    
    def detect_bos(
        self,
        df: pd.DataFrame,
        structure: MarketStructure,
        min_strength_pips: float = 10.0
    ) -> List[StructureBreak]:
        """
        Detect Break of Structure (BOS) events
        
        Bullish BOS: Price breaks above the last significant high
        Bearish BOS: Price breaks below the last significant low
        
        Args:
            df: DataFrame with OHLC data
            structure: Current market structure
            min_strength_pips: Minimum pip strength for valid BOS
            
        Returns:
            List of StructureBreak objects
        """
        bos_events = []
        
        if 'timestamp' not in df.columns:
            df = df.reset_index()
        
        # For bullish BOS, we need to break the last HH
        if structure.trend == TrendType.BULLISH and structure.last_hh:
            hh_price = structure.last_hh.price
            hh_index = structure.last_hh.index
            
            # Look for breaks after the HH
            for i in range(hh_index + 1, len(df)):
                if df.iloc[i]['high'] > hh_price + (min_strength_pips * 0.0001):  # Convert pips to price
                    bos_events.append(StructureBreak(
                        type=StructureBreakType.BOS,
                        direction=SignalSide.BUY,
                        price=df.iloc[i]['high'],
                        index=i,
                        timestamp=pd.to_datetime(df.iloc[i]['timestamp']),
                        timeframe=structure.timeframe,
                        previous_structure=structure.last_hh,
                        impulsive_move=self._is_impulsive_move(df, hh_index, i)
                    ))
                    break  # Only detect the first BOS
        
        # For bearish BOS, we need to break the last LL
        if structure.trend == TrendType.BEARISH and structure.last_ll:
            ll_price = structure.last_ll.price
            ll_index = structure.last_ll.index
            
            # Look for breaks after the LL
            for i in range(ll_index + 1, len(df)):
                if df.iloc[i]['low'] < ll_price - (min_strength_pips * 0.0001):
                    bos_events.append(StructureBreak(
                        type=StructureBreakType.BOS,
                        direction=SignalSide.SELL,
                        price=df.iloc[i]['low'],
                        index=i,
                        timestamp=pd.to_datetime(df.iloc[i]['timestamp']),
                        timeframe=structure.timeframe,
                        previous_structure=structure.last_ll,
                        impulsive_move=self._is_impulsive_move(df, ll_index, i)
                    ))
                    break
        
        logger.debug(f"Detected {len(bos_events)} BOS events")
        return bos_events
    
    def detect_choch(
        self,
        df: pd.DataFrame,
        structure: MarketStructure
    ) -> List[StructureBreak]:
        """
        Detect Change of Character (CHoCH) - trend reversal signal
        
        CHoCH occurs when:
        - In uptrend: price breaks below the last HL
        - In downtrend: price breaks above the last LH
        
        Args:
            df: DataFrame with OHLC data
            structure: Current market structure
            
        Returns:
            List of StructureBreak objects (CHoCH events)
        """
        choch_events = []
        
        if 'timestamp' not in df.columns:
            df = df.reset_index()
        
        # Bullish to bearish CHoCH: break of last HL
        if structure.trend == TrendType.BULLISH and structure.last_hl:
            hl_price = structure.last_hl.price
            hl_index = structure.last_hl.index
            
            for i in range(hl_index + 1, len(df)):
                if df.iloc[i]['low'] < hl_price:
                    choch_events.append(StructureBreak(
                        type=StructureBreakType.CHOCH,
                        direction=SignalSide.SELL,
                        price=df.iloc[i]['low'],
                        index=i,
                        timestamp=pd.to_datetime(df.iloc[i]['timestamp']),
                        timeframe=structure.timeframe,
                        previous_structure=structure.last_hl
                    ))
                    break
        
        # Bearish to bullish CHoCH: break of last LH
        if structure.trend == TrendType.BEARISH and structure.last_lh:
            lh_price = structure.last_lh.price
            lh_index = structure.last_lh.index
            
            for i in range(lh_index + 1, len(df)):
                if df.iloc[i]['high'] > lh_price:
                    choch_events.append(StructureBreak(
                        type=StructureBreakType.CHOCH,
                        direction=SignalSide.BUY,
                        price=df.iloc[i]['high'],
                        index=i,
                        timestamp=pd.to_datetime(df.iloc[i]['timestamp']),
                        timeframe=structure.timeframe,
                        previous_structure=structure.last_lh
                    ))
                    break
        
        logger.debug(f"Detected {len(choch_events)} CHoCH events")
        return choch_events
    
    def _is_impulsive_move(
        self,
        df: pd.DataFrame,
        start_idx: int,
        end_idx: int,
        threshold: float = 2.0
    ) -> bool:
        """
        Check if the move from start to end is impulsive
        
        Impulsive move criteria:
        - Fast price movement
        - Large candle bodies
        - Minimal retracements
        
        Args:
            df: DataFrame with OHLC data
            start_idx: Start index
            end_idx: End index
            threshold: Strength threshold multiplier
            
        Returns:
            True if move is impulsive
        """
        if end_idx <= start_idx:
            return False
        
        move_candles = end_idx - start_idx
        if move_candles < 2:
            return False
        
        # Calculate average candle range in the move
        total_range = 0
        for i in range(start_idx, end_idx + 1):
            total_range += df.iloc[i]['high'] - df.iloc[i]['low']
        
        avg_range = total_range / move_candles
        
        # Calculate overall move size
        move_size = abs(df.iloc[end_idx]['close'] - df.iloc[start_idx]['close'])
        
        # Impulsive if move size is significantly larger than average candle range
        return move_size > (avg_range * threshold * move_candles * 0.6)
    
    def analyze_full_structure(
        self,
        df: pd.DataFrame,
        timeframe: Timeframe
    ) -> MarketStructure:
        """
        Perform complete structure analysis on dataframe
        
        This is the main entry point for structure detection
        
        Args:
            df: DataFrame with OHLC data
            timeframe: Timeframe of the data
            
        Returns:
            Complete MarketStructure object with all detected elements
        """
        # Step 1: Detect swings
        swing_highs, swing_lows = self.detect_swings(df, timeframe)
        
        # Step 2: Classify trend
        structure = self.classify_trend(swing_highs, swing_lows)
        
        # Step 3: Detect BOS and CHoCH
        bos_events = self.detect_bos(df, structure)
        choch_events = self.detect_choch(df, structure)
        
        # Attach events to metadata
        structure.metadata['bos_events'] = bos_events
        structure.metadata['choch_events'] = choch_events
        
        logger.info(
            f"Structure analysis complete: {structure.trend.value} trend, "
            f"{len(swing_highs)} SHs, {len(swing_lows)} SLs, "
            f"{len(bos_events)} BOS, {len(choch_events)} CHoCH"
        )
        
        return structure
