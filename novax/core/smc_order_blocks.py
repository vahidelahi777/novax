"""
Professional SMC Order Block Detection Engine

This is a TRUE institutional-grade Order Block detector following ICT/SMC principles.

STRICT RULES:
1. Order Block = Last opposite candle before displacement
2. Displacement MUST break structure (BOS)
3. Displacement MUST have strong impulse (ATR-based)
4. Quality > Quantity

This is NOT a basic supply/demand indicator.
"""

from typing import List, Optional, Tuple
from datetime import datetime
from dataclasses import dataclass, field
import logging

from novax.core.types import Candle, OrderBlock, OrderBlockType
from novax.core.market_structure import (
    MarketStructureAnalyzer,
    detect_swing_points,
    check_bos
)
from novax.core.displacement import (
    detect_displacement,
    get_last_opposite_candle,
    calculate_atr,
    Displacement
)
from novax.core.filters import (
    score_order_block,
    filter_order_blocks,
    check_mitigation,
    merge_overlapping_zones
)
from novax.core.liquidity import (
    get_recent_sweep,
    check_ob_after_sweep,
    LiquiditySweep
)
from novax.core.fvg import (
    detect_fvg,
    check_ob_fvg_alignment,
    update_fvg_fill_status,
    FairValueGap
)

logger = logging.getLogger(__name__)


@dataclass
class OrderBlockConfig:
    """
    Configuration for Order Block detection
    
    All thresholds are ATR-relative to work across instruments
    
    ENHANCED with optional features:
    - ROC % impulse detection
    - Volume spike detection
    - Liquidity sweep detection
    - Fair Value Gap alignment
    """
    # Displacement detection
    min_atr_multiple: float = 1.5  # Minimum displacement size
    min_consecutive_candles: int = 2  # Minimum impulse candles
    atr_period: int = 14
    
    # Structure requirements
    require_bos: bool = True  # STRICT: Must break structure
    swing_lookback: int = 10  # For swing high/low detection
    
    # Zone definition
    use_candle_body: bool = True  # True = body only, False = full range
    
    # Filtering
    min_score: float = 50.0  # Minimum quality score
    max_order_blocks: int = 5  # Maximum active OBs
    merge_threshold: float = 0.5  # Merge zones closer than ATR × threshold
    
    # Mitigation
    allow_wick_mitigation: bool = False  # True = wick touch counts
    
    # ═══════════════════════════════════════════════════════════
    # ENHANCED FEATURES (OPTIONAL)
    # ═══════════════════════════════════════════════════════════
    
    # ROC % Impulse (Sonarlab-style)
    enable_roc: bool = True  # Enable ROC calculation
    roc_period: int = 5  # Period for ROC calculation
    
    # Volume Spike Detection
    enable_volume_spike: bool = False  # Enable volume spike detection
    volume_sma_period: int = 20  # Period for volume SMA
    volume_spike_multiplier: float = 1.5  # Threshold (e.g., 1.5 = 150% of avg)
    
    # Liquidity Sweep Detection
    enable_liquidity_sweep: bool = True  # Enable sweep detection
    sweep_lookback: int = 50  # Lookback for sweep detection
    equal_level_tolerance: float = 0.0005  # 0.05% tolerance for equal levels
    
    # Fair Value Gap Alignment
    enable_fvg: bool = True  # Enable FVG detection and alignment
    fvg_lookback: int = 50  # Lookback for FVG detection
    fvg_min_gap_size: float = 0.0  # Minimum FVG size (0 = any size)


class SMCOrderBlockDetector:
    """
    Professional SMC Order Block Detector
    
    This follows STRICT ICT/Smart Money principles:
    - Only detects OBs after confirmed displacement
    - Requires BOS for validation
    - Scores and filters for quality
    - Maintains fresh/mitigated status
    
    Usage:
        detector = SMCOrderBlockDetector()
        obs = detector.detect(candles)
        valid_obs = detector.get_valid_zones(candles[-1].close)
    """
    
    def __init__(self, config: Optional[OrderBlockConfig] = None):
        """
        Args:
            config: Detection configuration
        """
        self.config = config or OrderBlockConfig()
        self.active_order_blocks: List[OrderBlock] = []
        self.structure_analyzer = MarketStructureAnalyzer()
    
    def detect(
        self,
        candles: List[Candle],
        htf_bias: Optional[str] = None
    ) -> List[OrderBlock]:
        """
        Detect Order Blocks from candle data
        
        Process:
        1. Detect swing highs/lows for structure
        2. Check for displacement moves
        3. Verify BOS (if required)
        4. Identify last opposite candle
        5. Create OB zone
        6. Score and filter
        
        Args:
            candles: List of candles (most recent last)
            htf_bias: Higher timeframe bias for scoring
            
        Returns:
            List of high-quality Order Blocks
        """
        if len(candles) < 50:
            logger.warning("Insufficient candles for OB detection")
            return []
        
        # Detect swing points for structure analysis
        swings = detect_swing_points(
            candles,
            lookback=self.config.swing_lookback
        )
        
        if not swings:
            logger.debug("No swing points detected")
            return []
        
        # Get recent swing high/low for BOS check
        swing_high = max((s.price for s in swings if s.is_high), default=None)
        swing_low = min((s.price for s in swings if not s.is_high), default=None)
        
        # Detect displacement with enhanced features
        displacement = detect_displacement(
            candles,
            swing_high=swing_high,
            swing_low=swing_low,
            atr_threshold=self.config.min_atr_multiple,
            min_consecutive=self.config.min_consecutive_candles,
            atr_period=self.config.atr_period,
            roc_period=self.config.roc_period if self.config.enable_roc else 5,
            enable_volume_spike=self.config.enable_volume_spike,
            volume_spike_multiplier=self.config.volume_spike_multiplier
        )
        
        if not displacement:
            logger.debug("No displacement detected")
            return []
        
        # Verify BOS if required
        if self.config.require_bos and not displacement.broke_structure:
            logger.debug(f"Displacement found but no BOS - rejecting")
            return []
        
        # Get the Order Block candle (last opposite before displacement)
        ob_candle = get_last_opposite_candle(candles, displacement)
        
        if not ob_candle:
            logger.debug("No opposite candle found before displacement")
            return []
        
        # Detect liquidity sweeps (if enabled)
        recent_sweep = None
        if self.config.enable_liquidity_sweep:
            recent_sweep = get_recent_sweep(
                candles,
                lookback=self.config.sweep_lookback
            )
        
        # Detect Fair Value Gaps (if enabled)
        fvgs = []
        if self.config.enable_fvg:
            fvgs = detect_fvg(
                candles,
                lookback=self.config.fvg_lookback,
                min_gap_size=self.config.fvg_min_gap_size
            )
            # Update fill status
            fvgs = update_fvg_fill_status(fvgs, candles)
        
        # Create Order Block zone with enhanced features
        ob = self._create_order_block(
            ob_candle,
            displacement,
            candles,
            recent_sweep,
            fvgs
        )
        
        if not ob:
            return []
        
        # Add to active list
        self.active_order_blocks.append(ob)
        
        # Update mitigation status for all active OBs
        current_candle = candles[-1]
        self._update_mitigation_status(current_candle)
        
        # Merge overlapping zones
        atr = calculate_atr(candles, self.config.atr_period)
        self.active_order_blocks = merge_overlapping_zones(
            self.active_order_blocks,
            atr,
            self.config.merge_threshold
        )
        
        # Filter and score
        current_price = candles[-1].close
        scored_obs = filter_order_blocks(
            self.active_order_blocks,
            candles,
            current_price,
            htf_bias,
            self.config.min_score,
            self.config.max_order_blocks
        )
        
        # Return only the OBs (without scores)
        return [ob for ob, score in scored_obs]
    
    def _create_order_block(
        self,
        ob_candle: Candle,
        displacement: Displacement,
        candles: List[Candle],
        recent_sweep: Optional[LiquiditySweep] = None,
        fvgs: List[FairValueGap] = None
    ) -> Optional[OrderBlock]:
        """
        Create Order Block zone from candle with enhanced features
        
        ENHANCED with:
        - ROC % value from displacement
        - Volume spike data from displacement
        - Liquidity sweep detection
        - FVG alignment detection
        
        Args:
            ob_candle: The Order Block candle
            displacement: The displacement that confirmed it
            candles: Full candle list for ATR
            recent_sweep: Recent liquidity sweep (if any)
            fvgs: List of detected FVGs (if enabled)
            
        Returns:
            OrderBlock with all enhanced features
        """
        if fvgs is None:
            fvgs = []
        
        # Determine zone boundaries
        if self.config.use_candle_body:
            # Use candle body only
            high = max(ob_candle.open, ob_candle.close)
            low = min(ob_candle.open, ob_candle.close)
        else:
            # Use full candle range
            high = ob_candle.high
            low = ob_candle.low
        
        # Determine type based on displacement
        ob_type = OrderBlockType.BULLISH if displacement.direction == 1 else OrderBlockType.BEARISH
        
        # Calculate ATR for storage
        atr = calculate_atr(candles, self.config.atr_period)
        
        # Check if OB formed after liquidity sweep
        ob_index = len(candles) - 1  # Assuming ob_candle is recent
        liquidity_sweep_flag = False
        sweep_direction = None
        
        if recent_sweep and self.config.enable_liquidity_sweep:
            liquidity_sweep_flag = check_ob_after_sweep(
                ob_index,
                recent_sweep,
                max_candles_after_sweep=10
            )
            if liquidity_sweep_flag:
                sweep_direction = recent_sweep.direction
        
        # Check FVG alignment
        has_fvg_alignment = False
        fvg_zone = None
        
        if fvgs and self.config.enable_fvg:
            has_fvg_alignment, aligned_fvg = check_ob_fvg_alignment(
                ob_type,
                low,
                high,
                fvgs
            )
            if has_fvg_alignment and aligned_fvg:
                fvg_zone = (aligned_fvg.gap_low, aligned_fvg.gap_high)
        
        return OrderBlock(
            type=ob_type,
            zone_high=high,
            zone_low=low,
            creation_price=ob_candle.close,
            creation_index=ob_index,
            creation_time=ob_candle.timestamp,
            timeframe=ob_candle.timeframe if hasattr(ob_candle, 'timeframe') else "unknown",
            impulse_strength=displacement.atr_multiple,
            # Enhanced features
            roc_value=displacement.roc_percent if self.config.enable_roc else None,
            volume_spike=displacement.volume_spike if self.config.enable_volume_spike else False,
            volume_ratio=displacement.volume_ratio if self.config.enable_volume_spike else None,
            liquidity_sweep=liquidity_sweep_flag,
            sweep_direction=sweep_direction,
            has_fvg_alignment=has_fvg_alignment,
            fvg_zone=fvg_zone,
            # State
            mitigated=False,
            touch_count=0
        )
    
    def _update_mitigation_status(self, current_candle: Candle):
        """Update mitigation status for all active Order Blocks"""
        for ob in self.active_order_blocks:
            if ob.mitigated:
                continue
            
            if check_mitigation(ob, current_candle):
                ob.mitigated = True
                ob.touch_count += 1
                logger.info(f"{ob.type.upper()} OB mitigated at {current_candle.close:.2f}")
    
    def get_valid_zones(
        self,
        current_price: float,
        candles: List[Candle],
        htf_bias: Optional[str] = None
    ) -> List[Tuple[OrderBlock, float]]:
        """
        Get currently valid (non-mitigated) Order Blocks with scores
        
        Args:
            current_price: Current market price
            candles: Recent candles for scoring
            htf_bias: HTF bias for alignment scoring
            
        Returns:
            List of (OrderBlock, score) tuples
        """
        # Filter only non-mitigated
        valid = [ob for ob in self.active_order_blocks if not ob.mitigated]
        
        # Score and filter
        scored = filter_order_blocks(
            valid,
            candles,
            current_price,
            htf_bias,
            self.config.min_score,
            self.config.max_order_blocks
        )
        
        return [(ob, score.total) for ob, score in scored]
    
    def get_nearest_zones(
        self,
        current_price: float,
        direction: str,
        max_distance: Optional[float] = None
    ) -> List[OrderBlock]:
        """
        Get nearest Order Blocks in specified direction
        
        Args:
            current_price: Current price
            direction: 'above' or 'below'
            max_distance: Maximum distance filter
            
        Returns:
            List of OrderBlocks sorted by distance
        """
        valid = [ob for ob in self.active_order_blocks if not ob.mitigated]
        
        if direction == 'above':
            filtered = [ob for ob in valid if ob.low > current_price]
            filtered.sort(key=lambda x: x.low - current_price)
        else:  # below
            filtered = [ob for ob in valid if ob.high < current_price]
            filtered.sort(key=lambda x: current_price - x.high)
        
        if max_distance:
            filtered = [
                ob for ob in filtered
                if abs(ob.low - current_price if direction == 'above' else current_price - ob.high) <= max_distance
            ]
        
        return filtered
    
    def clear_old_zones(self, max_age_candles: int = 100):
        """Remove Order Blocks older than threshold"""
        # This would require tracking age - implement based on your needs
        pass


# ============================================================================
# EXAMPLE USAGE
# ============================================================================

def example_usage():
    """
    Example of how to use the SMC Order Block Detector
    """
    # Sample candle data (in practice, load from your data source)
    candles = [
        Candle(
            timestamp=datetime.now(),
            open=2650.0,
            high=2652.0,
            low=2648.0,
            close=2649.0,
            volume=1000
        ),
        # ... more candles
    ]
    
    # Initialize detector
    config = OrderBlockConfig(
        min_atr_multiple=1.5,
        require_bos=True,  # STRICT mode
        min_score=50.0
    )
    detector = SMCOrderBlockDetector(config)
    
    # Detect Order Blocks
    order_blocks = detector.detect(
        candles=candles,
        htf_bias="bullish"  # From HTF analysis
    )
    
    print(f"Detected {len(order_blocks)} high-quality Order Blocks")
    
    for ob in order_blocks:
        print(f"\\n{ob.type.upper()} Order Block:")
        print(f"  Zone: {ob.low:.2f} - {ob.high:.2f}")
        print(f"  ATR Multiple: {ob.atr_multiple:.2f}x")
        print(f"  Touches: {ob.touch_count}")
        print(f"  Mitigated: {ob.mitigated}")
    
    # Get valid zones near current price
    current_price = candles[-1].close
    valid_zones = detector.get_valid_zones(current_price, candles, "bullish")
    
    print(f"\\n{len(valid_zones)} valid zones (score > 50):")
    for ob, score in valid_zones:
        print(f"  {ob.type}: {ob.low:.2f}-{ob.high:.2f} | Score: {score:.1f}")


if __name__ == "__main__":
    example_usage()
