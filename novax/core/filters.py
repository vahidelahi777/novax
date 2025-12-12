"""
Order Block Scoring & Filtering System

This module implements quality scoring for Order Blocks based on:
- Freshness (touch count, mitigation status)
- Impulse strength (displacement size, ATR multiple)
- Location (premium/discount zones)
- HTF bias alignment
- Liquidity context (optional)

Quality > Quantity principle
"""

from typing import List, Optional
from dataclasses import dataclass
from novax.core.types import OrderBlock, Candle
from novax.core.displacement import calculate_atr


@dataclass
class OrderBlockScore:
    """
    Score breakdown for an Order Block
    
    Attributes:
        total: Total score (0-100)
        freshness: Freshness score (0-30)
        impulse: Impulse strength score (0-30)
        location: Location score (0-20)
        htf_alignment: HTF bias alignment score (0-20)
        passed: Whether OB passes minimum threshold
    """
    total: float
    freshness: float
    impulse: float
    location: float
    htf_alignment: float
    passed: bool


def score_order_block(
    ob: OrderBlock,
    candles: List[Candle],
    current_price: float,
    htf_bias: Optional[str] = None,
    min_score: float = 50.0
) -> OrderBlockScore:
    """
    Calculate comprehensive score for an Order Block
    
    Args:
        ob: Order Block to score
        candles: Historical candles for context
        current_price: Current market price
        htf_bias: Higher timeframe bias ('bullish', 'bearish', 'ranging')
        min_score: Minimum passing score
        
    Returns:
        OrderBlockScore with breakdown
    """
    
    # Calculate individual scores
    freshness = _score_freshness(ob)
    impulse = _score_impulse(ob, candles)
    location = _score_location(ob, current_price, candles)
    htf = _score_htf_alignment(ob, htf_bias)
    
    # Total score (weighted)
    total = freshness + impulse + location + htf
    
    # Determine if passes
    passed = total >= min_score and freshness > 10
    
    return OrderBlockScore(
        total=total,
        freshness=freshness,
        impulse=impulse,
        location=location,
        htf_alignment=htf,
        passed=passed
    )


def _score_freshness(ob: OrderBlock) -> float:
    """
    Score based on freshness (max 30 points)
    
    Rules:
    - 0 touches: 30 points
    - 1 touch: 20 points
    - 2 touches: 10 points
    - 3+ touches: 5 points
    - Mitigated: 0 points
    """
    if ob.mitigated:
        return 0.0
    
    touches = ob.touch_count
    
    if touches == 0:
        return 30.0
    elif touches == 1:
        return 20.0
    elif touches == 2:
        return 10.0
    else:
        return 5.0


def _score_impulse(ob: OrderBlock, candles: List[Candle]) -> float:
    """
    Score based on impulse strength (max 30 points)
    
    Rules:
    - ATR multiple >= 3.0: 30 points
    - ATR multiple >= 2.5: 25 points
    - ATR multiple >= 2.0: 20 points
    - ATR multiple >= 1.5: 15 points
    - ATR multiple < 1.5: 10 points
    """
    if not hasattr(ob, 'atr_multiple') or ob.atr_multiple is None:
        # Fallback: calculate from stored data
        if len(candles) < 14:
            return 15.0  # Default mid-range
        
        atr = calculate_atr(candles, 14)
        if atr == 0:
            return 15.0
        
        size = abs(ob.high - ob.low)
        atr_multiple = size / atr
    else:
        atr_multiple = ob.atr_multiple
    
    if atr_multiple >= 3.0:
        return 30.0
    elif atr_multiple >= 2.5:
        return 25.0
    elif atr_multiple >= 2.0:
        return 20.0
    elif atr_multiple >= 1.5:
        return 15.0
    else:
        return 10.0


def _score_location(
    ob: OrderBlock,
    current_price: float,
    candles: List[Candle]
) -> float:
    """
    Score based on location relative to price structure (max 20 points)
    
    Rules:
    - Bullish OB in discount zone: 20 points
    - Bearish OB in premium zone: 20 points
    - Bullish OB in premium zone: 5 points
    - Bearish OB in discount zone: 5 points
    - In equilibrium: 10 points
    """
    if len(candles) < 50:
        return 10.0
    
    # Calculate recent range (last 50 candles)
    recent = candles[-50:]
    range_high = max(c.high for c in recent)
    range_low = min(c.low for c in recent)
    range_mid = (range_high + range_low) / 2
    
    ob_mid = (ob.high + ob.low) / 2
    
    # Determine if premium, discount, or equilibrium
    threshold = (range_high - range_low) * 0.15  # 15% buffer
    
    is_premium = ob_mid > (range_mid + threshold)
    is_discount = ob_mid < (range_mid - threshold)
    
    if ob.type == "bullish":
        if is_discount:
            return 20.0
        elif is_premium:
            return 5.0
        else:
            return 10.0
    else:  # bearish
        if is_premium:
            return 20.0
        elif is_discount:
            return 5.0
        else:
            return 10.0


def _score_htf_alignment(ob: OrderBlock, htf_bias: Optional[str]) -> float:
    """
    Score based on HTF bias alignment (max 20 points)
    
    Rules:
    - Bullish OB + bullish HTF: 20 points
    - Bearish OB + bearish HTF: 20 points
    - Opposite bias: 0 points
    - No HTF bias / ranging: 10 points
    """
    if not htf_bias or htf_bias.lower() == "ranging":
        return 10.0
    
    if ob.type == "bullish" and htf_bias.lower() == "bullish":
        return 20.0
    elif ob.type == "bearish" and htf_bias.lower() == "bearish":
        return 20.0
    else:
        return 0.0


def filter_order_blocks(
    order_blocks: List[OrderBlock],
    candles: List[Candle],
    current_price: float,
    htf_bias: Optional[str] = None,
    min_score: float = 50.0,
    max_results: int = 5
) -> List[tuple[OrderBlock, OrderBlockScore]]:
    """
    Filter and rank Order Blocks by quality
    
    Args:
        order_blocks: List of detected OBs
        candles: Historical candles
        current_price: Current price
        htf_bias: HTF bias direction
        min_score: Minimum passing score
        max_results: Maximum OBs to return
        
    Returns:
        List of (OrderBlock, Score) tuples, sorted by score descending
    """
    scored = []
    
    for ob in order_blocks:
        score = score_order_block(
            ob, candles, current_price, htf_bias, min_score
        )
        
        if score.passed:
            scored.append((ob, score))
    
    # Sort by total score descending
    scored.sort(key=lambda x: x[1].total, reverse=True)
    
    # Return top results
    return scored[:max_results]


def check_mitigation(ob: OrderBlock, candle: Candle) -> bool:
    """
    Check if a candle mitigates (enters) an Order Block
    
    Mitigation rules:
    - Bullish OB: Price closes within or below OB zone
    - Bearish OB: Price closes within or above OB zone
    
    Args:
        ob: Order Block to check
        candle: Current candle
        
    Returns:
        True if mitigated
    """
    if ob.type == "bullish":
        # Bullish OB mitigated if price closes within or below
        return candle.close <= ob.high
    else:
        # Bearish OB mitigated if price closes within or above
        return candle.close >= ob.low


def merge_overlapping_zones(
    order_blocks: List[OrderBlock],
    atr: float,
    merge_threshold: float = 0.5
) -> List[OrderBlock]:
    """
    Merge overlapping or very close Order Blocks
    
    Args:
        order_blocks: List of OBs
        atr: Current ATR
        merge_threshold: Merge if distance < ATR × threshold
        
    Returns:
        Merged list of Order Blocks
    """
    if len(order_blocks) < 2:
        return order_blocks
    
    # Sort by price level
    sorted_obs = sorted(order_blocks, key=lambda x: x.high)
    
    merged = []
    current = sorted_obs[0]
    
    for next_ob in sorted_obs[1:]:
        # Check if same type
        if current.type != next_ob.type:
            merged.append(current)
            current = next_ob
            continue
        
        # Calculate distance
        distance = abs(next_ob.low - current.high)
        
        if distance < atr * merge_threshold:
            # Merge: expand current to include next
            current = OrderBlock(
                type=current.type,
                high=max(current.high, next_ob.high),
                low=min(current.low, next_ob.low),
                created_at=min(current.created_at, next_ob.created_at),
                timeframe=current.timeframe,
                mitigated=current.mitigated or next_ob.mitigated,
                touch_count=max(current.touch_count, next_ob.touch_count),
                atr_multiple=max(
                    getattr(current, 'atr_multiple', 0),
                    getattr(next_ob, 'atr_multiple', 0)
                )
            )
        else:
            merged.append(current)
            current = next_ob
    
    merged.append(current)
    
    return merged
