"""
Liquidity Sweep Detection Module

Detects institutional liquidity sweeps - when price wicks through
equal highs/lows to grab liquidity before reversing.

This is a key concept in ICT/SMC: institutions hunt stop losses
at obvious levels before making their real move.
"""

from typing import List, Optional, Tuple
from dataclasses import dataclass
from novax.core.types import Candle


@dataclass
class LiquiditySweep:
    """
    Represents a detected liquidity sweep
    
    Attributes:
        index: Candle index where sweep occurred
        direction: "buy_side" (swept highs) or "sell_side" (swept lows)
        swept_level: Price level that was swept
        wick_high: Highest point of the sweep wick
        wick_low: Lowest point of the sweep wick
        close_inside: Whether price closed back inside range
        liquidity_zone: Range of equal highs/lows that were swept
    """
    index: int
    direction: str  # "buy_side" or "sell_side"
    swept_level: float
    wick_high: float
    wick_low: float
    close_inside: bool
    liquidity_zone: Tuple[float, float]  # (low, high) of equal highs/lows zone


def detect_equal_highs_lows(
    candles: List[Candle],
    lookback: int = 20,
    tolerance: float = 0.0005  # 0.05% tolerance for "equal"
) -> Tuple[List[float], List[float]]:
    """
    Detect zones of equal highs and equal lows
    
    Equal highs/lows = clusters of swing points at similar levels
    These represent liquidity pools that price may sweep
    
    Args:
        candles: List of candles
        lookback: Number of candles to analyze
        tolerance: % tolerance for considering levels "equal"
        
    Returns:
        Tuple of (equal_highs, equal_lows) price levels
    """
    if len(candles) < lookback:
        lookback = len(candles)
    
    recent_candles = candles[-lookback:]
    
    # Extract swing highs and lows (simplified - peaks and valleys)
    swing_highs = []
    swing_lows = []
    
    for i in range(1, len(recent_candles) - 1):
        current = recent_candles[i]
        prev = recent_candles[i - 1]
        next_candle = recent_candles[i + 1]
        
        # Swing high: higher than neighbors
        if current.high > prev.high and current.high > next_candle.high:
            swing_highs.append(current.high)
        
        # Swing low: lower than neighbors
        if current.low < prev.low and current.low < next_candle.low:
            swing_lows.append(current.low)
    
    # Find equal levels (cluster similar prices)
    equal_highs = _cluster_equal_levels(swing_highs, tolerance)
    equal_lows = _cluster_equal_levels(swing_lows, tolerance)
    
    return equal_highs, equal_lows


def _cluster_equal_levels(levels: List[float], tolerance: float) -> List[float]:
    """
    Cluster price levels that are within tolerance of each other
    
    Returns the average of each cluster
    """
    if len(levels) < 2:
        return levels
    
    sorted_levels = sorted(levels)
    clusters = []
    current_cluster = [sorted_levels[0]]
    
    for i in range(1, len(sorted_levels)):
        level = sorted_levels[i]
        cluster_avg = sum(current_cluster) / len(current_cluster)
        
        # Check if within tolerance
        if abs(level - cluster_avg) / cluster_avg <= tolerance:
            current_cluster.append(level)
        else:
            # Finalize current cluster if it has multiple levels
            if len(current_cluster) >= 2:
                clusters.append(sum(current_cluster) / len(current_cluster))
            current_cluster = [level]
    
    # Don't forget the last cluster
    if len(current_cluster) >= 2:
        clusters.append(sum(current_cluster) / len(current_cluster))
    
    return clusters


def detect_liquidity_sweep(
    candles: List[Candle],
    equal_highs: List[float],
    equal_lows: List[float],
    lookback: int = 5,
    sweep_tolerance: float = 0.001  # 0.1% above/below for sweep
) -> Optional[LiquiditySweep]:
    """
    Detect if recent candles swept liquidity
    
    Sweep = price wicks through equal highs/lows but closes back inside
    
    Args:
        candles: List of candles (most recent last)
        equal_highs: List of equal high levels
        equal_lows: List of equal low levels
        lookback: How many recent candles to check
        sweep_tolerance: % above/below level to count as sweep
        
    Returns:
        LiquiditySweep object if sweep detected, None otherwise
    """
    if len(candles) < lookback:
        lookback = len(candles)
    
    recent_candles = candles[-lookback:]
    
    # Check each recent candle for sweeps
    for i in range(len(recent_candles)):
        candle = recent_candles[i]
        candle_idx = len(candles) - lookback + i
        
        # Check for buy-side liquidity sweep (sweep of highs)
        for eq_high in equal_highs:
            sweep_level = eq_high * (1 + sweep_tolerance)
            
            # Did wick go above equal high?
            if candle.high >= sweep_level:
                # Did close back inside (below the equal high)?
                if candle.close < eq_high:
                    return LiquiditySweep(
                        index=candle_idx,
                        direction="buy_side",
                        swept_level=eq_high,
                        wick_high=candle.high,
                        wick_low=candle.low,
                        close_inside=True,
                        liquidity_zone=(eq_high * 0.999, eq_high * 1.001)
                    )
        
        # Check for sell-side liquidity sweep (sweep of lows)
        for eq_low in equal_lows:
            sweep_level = eq_low * (1 - sweep_tolerance)
            
            # Did wick go below equal low?
            if candle.low <= sweep_level:
                # Did close back inside (above the equal low)?
                if candle.close > eq_low:
                    return LiquiditySweep(
                        index=candle_idx,
                        direction="sell_side",
                        swept_level=eq_low,
                        wick_high=candle.high,
                        wick_low=candle.low,
                        close_inside=True,
                        liquidity_zone=(eq_low * 0.999, eq_low * 1.001)
                    )
    
    return None


def check_ob_after_sweep(
    ob_creation_index: int,
    sweep: Optional[LiquiditySweep],
    max_candles_after_sweep: int = 10
) -> bool:
    """
    Check if an Order Block was formed shortly after a liquidity sweep
    
    OBs formed after sweeps are higher quality (institutional footprint)
    
    Args:
        ob_creation_index: Index where OB was created
        sweep: Detected sweep (or None)
        max_candles_after_sweep: Max candles between sweep and OB
        
    Returns:
        True if OB formed within N candles after sweep
    """
    if sweep is None:
        return False
    
    candles_after_sweep = ob_creation_index - sweep.index
    
    return 0 <= candles_after_sweep <= max_candles_after_sweep


def get_recent_sweep(
    candles: List[Candle],
    lookback: int = 50,
    equal_level_lookback: int = 30
) -> Optional[LiquiditySweep]:
    """
    Convenience function to detect recent liquidity sweep
    
    Args:
        candles: List of candles
        lookback: How far back to check for sweeps
        equal_level_lookback: Lookback for detecting equal levels
        
    Returns:
        Most recent LiquiditySweep or None
    """
    # First detect equal highs/lows
    equal_highs, equal_lows = detect_equal_highs_lows(
        candles, 
        lookback=equal_level_lookback
    )
    
    if not equal_highs and not equal_lows:
        return None
    
    # Then check for sweeps
    sweep = detect_liquidity_sweep(
        candles,
        equal_highs=equal_highs,
        equal_lows=equal_lows,
        lookback=lookback
    )
    
    return sweep
