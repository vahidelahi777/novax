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
        roc_percent: Rate of Change % (Sonarlab-style impulse metric)
        volume_spike: Whether volume spiked during displacement
        volume_ratio: Volume / SMA(volume) ratio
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
    roc_percent: float = 0.0  # Rate of Change %
    volume_spike: bool = False
    volume_ratio: float = 1.0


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


def calculate_roc(candles: List[Candle], period: int) -> float:
    """
    Calculate Rate of Change (ROC) percentage - Sonarlab style
    
    ROC = (close - close[n]) / close[n] * 100
    
    Args:
        candles: List of candles (most recent last)
        period: Number of candles to look back
        
    Returns:
        ROC percentage (positive = bullish, negative = bearish)
    """
    if len(candles) < period + 1:
        return 0.0
    
    current_close = candles[-1].close
    previous_close = candles[-(period + 1)].close
    
    if previous_close == 0:
        return 0.0
    
    roc = ((current_close - previous_close) / previous_close) * 100
    return roc


def calculate_volume_spike(
    candles: List[Candle],
    sma_period: int = 20,
    spike_multiplier: float = 1.5
) -> tuple[bool, float]:
    """
    Detect volume spike (optional feature)
    
    Volume spike = current volume > SMA(volume, N) × multiplier
    
    Args:
        candles: List of candles (most recent last)
        sma_period: Period for volume SMA
        spike_multiplier: Threshold multiplier (e.g., 1.5 = 150% of average)
        
    Returns:
        Tuple of (is_spike: bool, ratio: float)
    """
    if len(candles) < sma_period + 1:
        return False, 1.0
    
    # Get recent volumes
    volumes = [c.volume for c in candles[-sma_period:]]
    avg_volume = sum(volumes) / len(volumes)
    
    if avg_volume == 0:
        return False, 1.0
    
    current_volume = candles[-1].volume
    ratio = current_volume / avg_volume
    
    is_spike = ratio >= spike_multiplier
    
    return is_spike, ratio


def detect_displacement(
    candles: List[Candle],
    swing_high: Optional[float] = None,
    swing_low: Optional[float] = None,
    atr_threshold: float = 1.5,
    min_consecutive: int = 2,
    atr_period: int = 14,
    roc_period: int = 5,
    enable_volume_spike: bool = False,
    volume_spike_multiplier: float = 1.5
) -> Optional[Displacement]:
    """
    Detect displacement move from recent candles
    
    A valid displacement must:
    1. Have consecutive candles in same direction
    2. Move >= ATR × threshold
    3. Break previous swing high/low (if provided)
    
    ENHANCED with:
    - ROC % calculation (Sonarlab-style impulse metric)
    - Optional volume spike detection
    
    Args:
        candles: List of candles (most recent last)
        swing_high: Previous swing high to break
        swing_low: Previous swing low to break
        atr_threshold: Minimum ATR multiple for displacement
        min_consecutive: Minimum consecutive same-direction candles
        atr_period: ATR calculation period
        roc_period: Period for ROC calculation (default: 5)
        enable_volume_spike: Enable volume spike detection
        volume_spike_multiplier: Volume spike threshold (e.g., 1.5 = 150%)
        
    Returns:
        Displacement object if found, None otherwise
    """
    if len(candles) < min_consecutive + atr_period:
        return None
    
    atr = calculate_atr(candles, atr_period)
    if atr == 0:
        return None
    
    # Calculate ROC for impulse strength (Sonarlab-style)
    roc = calculate_roc(candles, roc_period)
    
    # Calculate volume spike (optional)
    volume_spike = False
    volume_ratio = 1.0
    if enable_volume_spike:
        volume_spike, volume_ratio = calculate_volume_spike(
            candles, 
            spike_multiplier=volume_spike_multiplier
        )
    
    # Check for bullish displacement
    bullish_displacement = _check_bullish_displacement(
        candles, swing_high, atr, atr_threshold, min_consecutive,
        roc, volume_spike, volume_ratio
    )
    if bullish_displacement:
        return bullish_displacement
    
    # Check for bearish displacement
    bearish_displacement = _check_bearish_displacement(
        candles, swing_low, atr, atr_threshold, min_consecutive,
        roc, volume_spike, volume_ratio
    )
    if bearish_displacement:
        return bearish_displacement
    
    return None


def _check_bullish_displacement(
    candles: List[Candle],
    swing_high: Optional[float],
    atr: float,
    atr_threshold: float,
    min_consecutive: int,
    roc: float,
    volume_spike: bool,
    volume_ratio: float
) -> Optional[Displacement]:
    """Check for bullish displacement with enhanced metrics"""
    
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
        broke_structure=broke_structure,
        roc_percent=roc if roc > 0 else 0.0,  # Only positive ROC for bullish
        volume_spike=volume_spike,
        volume_ratio=volume_ratio
    )


def _check_bearish_displacement(
    candles: List[Candle],
    swing_low: Optional[float],
    atr: float,
    atr_threshold: float,
    min_consecutive: int,
    roc: float,
    volume_spike: bool,
    volume_ratio: float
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
        broke_structure=broke_structure,
        roc_percent=abs(roc) if roc < 0 else 0.0,  # Only negative ROC for bearish (as positive)
        volume_spike=volume_spike,
        volume_ratio=volume_ratio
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
