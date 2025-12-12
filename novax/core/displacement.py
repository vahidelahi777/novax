"""
Displacement & Impulse Detection Module

This module identifies strong directional moves (displacement) that qualify
for Order Block formation according to ICT/SMC principles.

A displacement is a rapid price movement that breaks structure and creates
institutional footprints in the form of Order Blocks.
"""

from typing import List, Optional, Tuple
from dataclasses import dataclass
import numpy as np
from novax.core.types import Candle


@dataclass
class Displacement:
    """
    Represents a displacement move in the market
    
    Attributes:
        start_idx: Starting candle index
        end_idx: Ending candle index
        direction: 1 for bullish, -1 for bearish
        size: Absolute price movement
        atr_multiple: Size relative to ATR
        consecutive_candles: Number of same-direction candles
        high: Highest point reached
        low: Lowest point reached
        broke_structure: Whether it broke previous swing
    """
    start_idx: int
    end_idx: int
    direction: int  # 1 = bullish, -1 = bearish
    size: float
    atr_multiple: float
    consecutive_candles: int
    high: float
    low: float
    broke_structure: bool


def calculate_atr(candles: List[Candle], period: int = 14) -> float:
    """
    Calculate Average True Range
    
    Args:
        candles: List of candles (most recent last)
        period: ATR period
        
    Returns:
        ATR value
    """
    if len(candles) < period + 1:
        return 0.0
    
    true_ranges = []
    for i in range(1, len(candles)):
        high = candles[i].high
        low = candles[i].low
        prev_close = candles[i-1].close
        
        tr = max(
            high - low,
            abs(high - prev_close),
            abs(low - prev_close)
        )
        true_ranges.append(tr)
    
    if len(true_ranges) < period:
        return 0.0
        
    return sum(true_ranges[-period:]) / period


def detect_displacement(
    candles: List[Candle],
    swing_high: Optional[float] = None,
    swing_low: Optional[float] = None,
    atr_threshold: float = 1.5,
    min_consecutive: int = 2,
    atr_period: int = 14
) -> Optional[Displacement]:
    """
    Detect displacement move from recent candles
    
    A valid displacement must:
    1. Have consecutive candles in same direction
    2. Move >= ATR × threshold
    3. Break previous swing high/low (if provided)
    
    Args:
        candles: List of candles (most recent last)
        swing_high: Previous swing high to break
        swing_low: Previous swing low to break
        atr_threshold: Minimum ATR multiple for displacement
        min_consecutive: Minimum consecutive same-direction candles
        atr_period: ATR calculation period
        
    Returns:
        Displacement object if found, None otherwise
    """
    if len(candles) < min_consecutive + atr_period:
        return None
    
    atr = calculate_atr(candles, atr_period)
    if atr == 0:
        return None
    
    # Check for bullish displacement
    bullish_displacement = _check_bullish_displacement(
        candles, swing_high, atr, atr_threshold, min_consecutive
    )
    if bullish_displacement:
        return bullish_displacement
    
    # Check for bearish displacement
    bearish_displacement = _check_bearish_displacement(
        candles, swing_low, atr, atr_threshold, min_consecutive
    )
    if bearish_displacement:
        return bearish_displacement
    
    return None


def _check_bullish_displacement(
    candles: List[Candle],
    swing_high: Optional[float],
    atr: float,
    atr_threshold: float,
    min_consecutive: int
) -> Optional[Displacement]:
    """Check for bullish displacement"""
    
    # Look for consecutive bullish candles
    consecutive = 0
    start_idx = None
    
    for i in range(len(candles) - 1, len(candles) - 10, -1):  # Check last 10 candles
        if i < 0:
            break
            
        candle = candles[i]
        
        if candle.close > candle.open:  # Bullish candle
            consecutive += 1
            if consecutive == 1:
                start_idx = i
        else:
            if consecutive >= min_consecutive:
                break
            consecutive = 0
            start_idx = None
    
    if consecutive < min_consecutive or start_idx is None:
        return None
    
    end_idx = start_idx + consecutive - 1
    
    # Calculate displacement metrics
    start_price = candles[start_idx].open
    end_price = candles[end_idx].close
    size = end_price - start_price
    
    if size < atr * atr_threshold:
        return None
    
    # Check if broke structure
    broke_structure = False
    high_reached = max(c.high for c in candles[start_idx:end_idx+1])
    
    if swing_high is not None:
        broke_structure = end_price > swing_high
    
    return Displacement(
        start_idx=start_idx,
        end_idx=end_idx,
        direction=1,
        size=size,
        atr_multiple=size / atr,
        consecutive_candles=consecutive,
        high=high_reached,
        low=min(c.low for c in candles[start_idx:end_idx+1]),
        broke_structure=broke_structure
    )


def _check_bearish_displacement(
    candles: List[Candle],
    swing_low: Optional[float],
    atr: float,
    atr_threshold: float,
    min_consecutive: int
) -> Optional[Displacement]:
    """Check for bearish displacement"""
    
    # Look for consecutive bearish candles
    consecutive = 0
    start_idx = None
    
    for i in range(len(candles) - 1, len(candles) - 10, -1):  # Check last 10 candles
        if i < 0:
            break
            
        candle = candles[i]
        
        if candle.close < candle.open:  # Bearish candle
            consecutive += 1
            if consecutive == 1:
                start_idx = i
        else:
            if consecutive >= min_consecutive:
                break
            consecutive = 0
            start_idx = None
    
    if consecutive < min_consecutive or start_idx is None:
        return None
    
    end_idx = start_idx + consecutive - 1
    
    # Calculate displacement metrics
    start_price = candles[start_idx].open
    end_price = candles[end_idx].close
    size = start_price - end_price
    
    if size < atr * atr_threshold:
        return None
    
    # Check if broke structure
    broke_structure = False
    low_reached = min(c.low for c in candles[start_idx:end_idx+1])
    
    if swing_low is not None:
        broke_structure = end_price < swing_low
    
    return Displacement(
        start_idx=start_idx,
        end_idx=end_idx,
        direction=-1,
        size=size,
        atr_multiple=size / atr,
        consecutive_candles=consecutive,
        high=max(c.high for c in candles[start_idx:end_idx+1]),
        low=low_reached,
        broke_structure=broke_structure
    )


def get_last_opposite_candle(
    candles: List[Candle],
    displacement: Displacement
) -> Optional[Candle]:
    """
    Get the last opposite candle before displacement
    This is the Order Block candidate
    
    Args:
        candles: List of candles
        displacement: Detected displacement
        
    Returns:
        The last opposite candle (OB candidate)
    """
    if displacement.start_idx == 0:
        return None
    
    # Look backwards from displacement start
    for i in range(displacement.start_idx - 1, max(0, displacement.start_idx - 5), -1):
        candle = candles[i]
        
        if displacement.direction == 1:  # Bullish displacement
            # Look for bearish candle
            if candle.close < candle.open:
                return candle
        else:  # Bearish displacement
            # Look for bullish candle
            if candle.close > candle.open:
                return candle
    
    return None
