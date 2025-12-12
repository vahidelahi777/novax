"""
Fair Value Gap (FVG) Detection Module

A Fair Value Gap (imbalance) occurs when price moves so quickly that
it leaves an unfilled zone - a gap between consecutive candles.

Institutional traders often target these gaps for re-entry.

FVG Rules:
- Bullish FVG: Current candle's low > previous 2nd candle's high (gap up)
- Bearish FVG: Current candle's high < previous 2nd candle's low (gap down)
"""

from typing import List, Optional, Tuple
from dataclasses import dataclass
from novax.core.types import Candle, OrderBlockType


@dataclass
class FairValueGap:
    """
    Represents a Fair Value Gap (FVG) / Imbalance
    
    Attributes:
        index: Candle index where FVG was created
        type: "bullish" or "bearish"
        gap_low: Lower bound of the gap
        gap_high: Upper bound of the gap
        gap_size: Size of the gap in price
        filled: Whether the gap has been filled
        filled_index: Candle index where gap was filled
    """
    index: int
    type: str  # "bullish" or "bearish"
    gap_low: float
    gap_high: float
    gap_size: float
    filled: bool = False
    filled_index: Optional[int] = None
    
    def is_price_in_gap(self, price: float) -> bool:
        """Check if price is within the FVG zone"""
        return self.gap_low <= price <= self.gap_high
    
    def __str__(self) -> str:
        status = "FILLED" if self.filled else "OPEN"
        return f"{self.type.upper()} FVG [{self.gap_low:.2f}-{self.gap_high:.2f}] {status}"


def detect_fvg(
    candles: List[Candle],
    lookback: int = 50,
    min_gap_size: float = 0.0  # Minimum gap size (0 = any gap)
) -> List[FairValueGap]:
    """
    Detect Fair Value Gaps in recent price action
    
    FVG = gap between candles indicating rapid price movement
    
    Args:
        candles: List of candles (most recent last)
        lookback: How many recent candles to analyze
        min_gap_size: Minimum gap size in price (filter small gaps)
        
    Returns:
        List of detected FVGs (most recent first)
    """
    if len(candles) < 3:
        return []
    
    if lookback > len(candles):
        lookback = len(candles)
    
    fvgs = []
    start_idx = len(candles) - lookback
    
    # Need at least 3 candles for FVG: [i-2, i-1, i]
    for i in range(max(start_idx, 2), len(candles)):
        current = candles[i]
        prev_1 = candles[i - 1]
        prev_2 = candles[i - 2]
        
        # Check for Bullish FVG
        # Current candle's low > 2 candles ago high (gap up)
        if current.low > prev_2.high:
            gap_size = current.low - prev_2.high
            
            if gap_size >= min_gap_size:
                fvg = FairValueGap(
                    index=i,
                    type="bullish",
                    gap_low=prev_2.high,
                    gap_high=current.low,
                    gap_size=gap_size
                )
                fvgs.append(fvg)
        
        # Check for Bearish FVG
        # Current candle's high < 2 candles ago low (gap down)
        elif current.high < prev_2.low:
            gap_size = prev_2.low - current.high
            
            if gap_size >= min_gap_size:
                fvg = FairValueGap(
                    index=i,
                    type="bearish",
                    gap_low=current.high,
                    gap_high=prev_2.low,
                    gap_size=gap_size
                )
                fvgs.append(fvg)
    
    # Return most recent first
    return list(reversed(fvgs))


def update_fvg_fill_status(
    fvgs: List[FairValueGap],
    candles: List[Candle]
) -> List[FairValueGap]:
    """
    Update FVG fill status based on current candles
    
    A gap is "filled" when price re-enters the gap zone
    
    Args:
        fvgs: List of FVGs to update
        candles: Current candle list
        
    Returns:
        Updated list of FVGs
    """
    for fvg in fvgs:
        if fvg.filled:
            continue  # Already filled
        
        # Check candles after FVG creation
        for i in range(fvg.index + 1, len(candles)):
            candle = candles[i]
            
            # Check if price entered the gap
            if (candle.low <= fvg.gap_high and candle.high >= fvg.gap_low):
                fvg.filled = True
                fvg.filled_index = i
                break
    
    return fvgs


def check_ob_fvg_alignment(
    ob_type: OrderBlockType,
    ob_low: float,
    ob_high: float,
    fvgs: List[FairValueGap],
    proximity_threshold: float = 0.002  # 0.2% proximity
) -> Tuple[bool, Optional[FairValueGap]]:
    """
    Check if an Order Block aligns with a Fair Value Gap
    
    Alignment = OB is inside or adjacent to an FVG of the same direction
    This increases OB quality (institutional confluence)
    
    Args:
        ob_type: OrderBlock type (bullish/bearish)
        ob_low: OB zone low
        ob_high: OB zone high
        fvgs: List of detected FVGs
        proximity_threshold: % distance to consider "adjacent"
        
    Returns:
        Tuple of (has_alignment: bool, aligned_fvg: Optional[FairValueGap])
    """
    ob_direction = "bullish" if ob_type == OrderBlockType.BULLISH else "bearish"
    
    for fvg in fvgs:
        # Skip if wrong direction or already filled
        if fvg.type != ob_direction or fvg.filled:
            continue
        
        # Check if OB is inside FVG
        ob_inside_fvg = (
            ob_low >= fvg.gap_low and ob_high <= fvg.gap_high
        )
        
        # Check if OB overlaps FVG
        ob_overlaps_fvg = (
            (ob_low <= fvg.gap_high and ob_high >= fvg.gap_low)
        )
        
        # Check if OB is adjacent to FVG (within threshold)
        ob_mid = (ob_low + ob_high) / 2
        fvg_mid = (fvg.gap_low + fvg.gap_high) / 2
        distance = abs(ob_mid - fvg_mid)
        max_distance = ob_mid * proximity_threshold
        
        ob_adjacent = distance <= max_distance
        
        if ob_inside_fvg or ob_overlaps_fvg or ob_adjacent:
            return True, fvg
    
    return False, None


def get_nearest_fvg(
    price: float,
    fvgs: List[FairValueGap],
    direction: str = "any"  # "bullish", "bearish", or "any"
) -> Optional[FairValueGap]:
    """
    Get the nearest unfilled FVG to a price level
    
    Args:
        price: Current price
        fvgs: List of FVGs
        direction: Filter by FVG type
        
    Returns:
        Nearest unfilled FVG or None
    """
    valid_fvgs = [
        fvg for fvg in fvgs 
        if not fvg.filled and (direction == "any" or fvg.type == direction)
    ]
    
    if not valid_fvgs:
        return None
    
    # Find nearest by midpoint distance
    nearest = min(
        valid_fvgs,
        key=lambda fvg: abs(price - (fvg.gap_low + fvg.gap_high) / 2)
    )
    
    return nearest


def filter_recent_fvgs(
    fvgs: List[FairValueGap],
    max_age_candles: int = 100
) -> List[FairValueGap]:
    """
    Filter FVGs to keep only recent ones
    
    Older FVGs lose relevance
    
    Args:
        fvgs: List of FVGs
        max_age_candles: Maximum age in candles
        
    Returns:
        Filtered list of recent FVGs
    """
    if not fvgs:
        return []
    
    most_recent_idx = max(fvg.index for fvg in fvgs)
    
    return [
        fvg for fvg in fvgs
        if most_recent_idx - fvg.index <= max_age_candles
    ]
