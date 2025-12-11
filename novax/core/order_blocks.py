"""
Order Block Detection System
Identifies institutional order blocks based on SMC principles
"""

import pandas as pd
import numpy as np
from typing import List, Optional
from datetime import datetime
import logging

from .types import (
    OrderBlock, OrderBlockType, StructureBreak,
    StructureBreakType, SignalSide, Timeframe
)

logger = logging.getLogger(__name__)


class OrderBlockDetector:
    """
    Detects institutional Order Blocks (OB) based on Smart Money Concepts
    
    Order Block Definition:
    - Bullish OB: Last bearish candle before a strong bullish impulsive move (BOS)
    - Bearish OB: Last bullish candle before a strong bearish impulsive move (BOS)
    
    The OB represents the zone where smart money placed their orders
    """
    
    def __init__(
        self,
        min_impulse_pips: float = 20.0,
        max_age_candles: int = 100,
        zone_buffer_percent: float = 0.1
    ):
        """
        Args:
            min_impulse_pips: Minimum pip movement for valid OB
            max_age_candles: Maximum age before OB expires
            zone_buffer_percent: Buffer percentage for zone boundaries
        """
        self.min_impulse_pips = min_impulse_pips
        self.max_age_candles = max_age_candles
        self.zone_buffer_percent = zone_buffer_percent
    
    def detect_bullish_ob(
        self,
        df: pd.DataFrame,
        bos_events: List[StructureBreak],
        timeframe: Timeframe,
        lookback: int = 50
    ) -> List[OrderBlock]:
        """
        Detect bullish order blocks
        
        Logic:
        1. Find a bullish BOS
        2. Look back to find the last bearish candle before the impulse
        3. That candle's range is the bullish OB zone
        
        Args:
            df: DataFrame with OHLC data
            bos_events: List of detected BOS events
            timeframe: Timeframe of the data
            lookback: How many candles to look back
            
        Returns:
            List of bullish OrderBlock objects
        """
        order_blocks = []
        
        if 'timestamp' not in df.columns:
            df = df.reset_index()
        
        # Process each bullish BOS
        for bos in bos_events:
            if bos.direction != SignalSide.BUY:
                continue
            
            bos_index = bos.index
            
            # Search backwards from BOS for the last bearish candle
            ob_candle_idx = None
            for i in range(bos_index - 1, max(0, bos_index - lookback), -1):
                candle = df.iloc[i]
                
                # Find last bearish candle (close < open)
                if candle['close'] < candle['open']:
                    ob_candle_idx = i
                    break
            
            if ob_candle_idx is None:
                continue
            
            ob_candle = df.iloc[ob_candle_idx]
            
            # Calculate impulse strength
            impulse_size = df.iloc[bos_index]['high'] - df.iloc[ob_candle_idx]['low']
            impulse_pips = impulse_size * 10000  # Convert to pips
            
            # Must meet minimum impulse requirement
            if impulse_pips < self.min_impulse_pips:
                continue
            
            # Define OB zone (use full candle range with buffer)
            zone_low = ob_candle['low'] * (1 - self.zone_buffer_percent / 100)
            zone_high = ob_candle['high'] * (1 + self.zone_buffer_percent / 100)
            
            # Calculate distance from previous swing low (quality metric)
            distance_from_structure = self._calculate_structure_distance(
                ob_candle['low'],
                df,
                ob_candle_idx,
                direction="low"
            )
            
            order_block = OrderBlock(
                type=OrderBlockType.BULLISH,
                zone_low=zone_low,
                zone_high=zone_high,
                creation_price=ob_candle['close'],
                creation_index=ob_candle_idx,
                creation_time=pd.to_datetime(ob_candle['timestamp']),
                timeframe=timeframe,
                impulse_strength=impulse_pips,
                distance_from_structure=distance_from_structure,
                associated_bos=bos
            )
            
            order_blocks.append(order_block)
            logger.debug(f"Detected {order_block}")
        
        return order_blocks
    
    def detect_bearish_ob(
        self,
        df: pd.DataFrame,
        bos_events: List[StructureBreak],
        timeframe: Timeframe,
        lookback: int = 50
    ) -> List[OrderBlock]:
        """
        Detect bearish order blocks
        
        Logic:
        1. Find a bearish BOS
        2. Look back to find the last bullish candle before the impulse
        3. That candle's range is the bearish OB zone
        
        Args:
            df: DataFrame with OHLC data
            bos_events: List of detected BOS events
            timeframe: Timeframe of the data
            lookback: How many candles to look back
            
        Returns:
            List of bearish OrderBlock objects
        """
        order_blocks = []
        
        if 'timestamp' not in df.columns:
            df = df.reset_index()
        
        # Process each bearish BOS
        for bos in bos_events:
            if bos.direction != SignalSide.SELL:
                continue
            
            bos_index = bos.index
            
            # Search backwards from BOS for the last bullish candle
            ob_candle_idx = None
            for i in range(bos_index - 1, max(0, bos_index - lookback), -1):
                candle = df.iloc[i]
                
                # Find last bullish candle (close > open)
                if candle['close'] > candle['open']:
                    ob_candle_idx = i
                    break
            
            if ob_candle_idx is None:
                continue
            
            ob_candle = df.iloc[ob_candle_idx]
            
            # Calculate impulse strength
            impulse_size = df.iloc[ob_candle_idx]['high'] - df.iloc[bos_index]['low']
            impulse_pips = impulse_size * 10000
            
            # Must meet minimum impulse requirement
            if impulse_pips < self.min_impulse_pips:
                continue
            
            # Define OB zone
            zone_low = ob_candle['low'] * (1 - self.zone_buffer_percent / 100)
            zone_high = ob_candle['high'] * (1 + self.zone_buffer_percent / 100)
            
            # Calculate distance from previous swing high
            distance_from_structure = self._calculate_structure_distance(
                ob_candle['high'],
                df,
                ob_candle_idx,
                direction="high"
            )
            
            order_block = OrderBlock(
                type=OrderBlockType.BEARISH,
                zone_low=zone_low,
                zone_high=zone_high,
                creation_price=ob_candle['close'],
                creation_index=ob_candle_idx,
                creation_time=pd.to_datetime(ob_candle['timestamp']),
                timeframe=timeframe,
                impulse_strength=impulse_pips,
                distance_from_structure=distance_from_structure,
                associated_bos=bos
            )
            
            order_blocks.append(order_block)
            logger.debug(f"Detected {order_block}")
        
        return order_blocks
    
    def update_ob_status(
        self,
        order_blocks: List[OrderBlock],
        df: pd.DataFrame,
        current_index: int
    ) -> List[OrderBlock]:
        """
        Update order block statuses (mitigation, age, touch count)
        
        Args:
            order_blocks: List of OrderBlock objects
            df: DataFrame with current price data
            current_index: Current candle index
            
        Returns:
            Updated list of OrderBlock objects
        """
        updated_obs = []
        
        for ob in order_blocks:
            # Skip already mitigated OBs
            if ob.mitigated:
                updated_obs.append(ob)
                continue
            
            # Check age
            age = current_index - ob.creation_index
            if age > self.max_age_candles:
                ob.mitigated = True
                ob.mitigation_time = datetime.utcnow()
                logger.debug(f"OB expired due to age: {ob}")
                updated_obs.append(ob)
                continue
            
            # Check for mitigation (price completely through the zone)
            current_candle = df.iloc[current_index]
            
            if ob.type == OrderBlockType.BULLISH:
                # Bullish OB mitigated if price closes below zone_low
                if current_candle['close'] < ob.zone_low:
                    ob.mitigated = True
                    ob.mitigation_time = pd.to_datetime(current_candle['timestamp'])
                    logger.info(f"Bullish OB mitigated: {ob}")
                # Check for touch
                elif ob.is_price_in_zone(current_candle['low']):
                    ob.touch_count += 1
                    ob.last_touch_time = pd.to_datetime(current_candle['timestamp'])
                    logger.debug(f"OB touched ({ob.touch_count} times): {ob}")
            
            elif ob.type == OrderBlockType.BEARISH:
                # Bearish OB mitigated if price closes above zone_high
                if current_candle['close'] > ob.zone_high:
                    ob.mitigated = True
                    ob.mitigation_time = pd.to_datetime(current_candle['timestamp'])
                    logger.info(f"Bearish OB mitigated: {ob}")
                # Check for touch
                elif ob.is_price_in_zone(current_candle['high']):
                    ob.touch_count += 1
                    ob.last_touch_time = pd.to_datetime(current_candle['timestamp'])
                    logger.debug(f"OB touched ({ob.touch_count} times): {ob}")
            
            updated_obs.append(ob)
        
        return updated_obs
    
    def get_active_obs(
        self,
        order_blocks: List[OrderBlock],
        ob_type: Optional[OrderBlockType] = None
    ) -> List[OrderBlock]:
        """
        Filter for active (unmitigated) order blocks
        
        Args:
            order_blocks: List of all OrderBlock objects
            ob_type: Optional filter by type (bullish/bearish)
            
        Returns:
            List of active OrderBlock objects
        """
        active = [ob for ob in order_blocks if ob.is_valid]
        
        if ob_type:
            active = [ob for ob in active if ob.type == ob_type]
        
        # Sort by creation time (most recent first)
        active.sort(key=lambda x: x.creation_time, reverse=True)
        
        return active
    
    def _calculate_structure_distance(
        self,
        price: float,
        df: pd.DataFrame,
        from_index: int,
        direction: str = "low",
        lookback: int = 20
    ) -> float:
        """
        Calculate distance from nearest swing structure
        
        This is a quality metric - OBs close to swing points are stronger
        
        Args:
            price: Price to measure from
            df: DataFrame
            from_index: Index to start looking back from
            direction: "low" or "high"
            lookback: How far to look back
            
        Returns:
            Distance in pips
        """
        start_idx = max(0, from_index - lookback)
        
        if direction == "low":
            # Find nearest swing low
            min_low = df.iloc[start_idx:from_index]['low'].min()
            distance = abs(price - min_low) * 10000
        else:
            # Find nearest swing high
            max_high = df.iloc[start_idx:from_index]['high'].max()
            distance = abs(price - max_high) * 10000
        
        return distance
    
    def detect_all_obs(
        self,
        df: pd.DataFrame,
        bos_events: List[StructureBreak],
        timeframe: Timeframe,
        lookback: int = 50
    ) -> List[OrderBlock]:
        """
        Detect all order blocks (both bullish and bearish)
        
        This is the main entry point for OB detection
        
        Args:
            df: DataFrame with OHLC data
            bos_events: List of BOS events
            timeframe: Timeframe of data
            lookback: Lookback period for OB search
            
        Returns:
            Combined list of all OrderBlock objects
        """
        bullish_obs = self.detect_bullish_ob(df, bos_events, timeframe, lookback)
        bearish_obs = self.detect_bearish_ob(df, bos_events, timeframe, lookback)
        
        all_obs = bullish_obs + bearish_obs
        
        # Sort by creation time
        all_obs.sort(key=lambda x: x.creation_time)
        
        logger.info(
            f"Detected {len(bullish_obs)} bullish OBs and "
            f"{len(bearish_obs)} bearish OBs"
        )
        
        return all_obs
