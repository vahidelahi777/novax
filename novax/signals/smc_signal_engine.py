"""
SMC Signal Generator - Production-Ready Trading Signal Engine

This module converts high-quality Order Blocks into actionable trade signals
following institutional SMC principles.

SIGNAL GENERATION LOGIC:
1. HTF trend validation (HH/HL for bullish, LH/LL for bearish)
2. OB location validation (discount for bullish, premium for bearish)
3. OB quality validation (BOS, impulse, score threshold)
4. LTF confirmation (micro CHoCH/BOS within OB)
5. Entry/SL/TP calculation
6. Confluence scoring
7. Signal filtering and ranking

Designed for XAUUSD but works generically for any FX/Crypto instrument.
"""

from typing import List, Optional, Tuple, Dict
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import logging

from novax.core.types import (
    Candle, OrderBlock, OrderBlockType, TrendType,
    MarketStructure, SignalSide
)
from novax.core.filters import OrderBlockScore

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════
# DATACLASSES
# ═══════════════════════════════════════════════════════════

class EntryType(Enum):
    """Entry execution type"""
    MARKET = "market"
    LIMIT = "limit"


class SignalQuality(Enum):
    """Signal quality classification"""
    EXCEPTIONAL = "exceptional"  # 90+ confluence
    HIGH = "high"                 # 75-89 confluence
    MEDIUM = "medium"             # 60-74 confluence
    LOW = "low"                   # <60 confluence


@dataclass
class ConfluenceScore:
    """
    Detailed confluence breakdown for a trading signal
    
    Scoring factors:
    - HTF alignment (0-25): HTF trend matches signal direction
    - OB quality (0-25): OB score from filters
    - Location (0-15): OB in correct zone (discount/premium)
    - Mitigation (0-10): Clean wick into OB + respect of boundary
    - Liquidity sweep (0-10): OB formed after sweep
    - FVG alignment (0-10): OB aligns with FVG
    - Risk/Reward (0-5): RR ratio quality
    
    Total: 0-100
    """
    total: float
    htf_alignment: float = 0.0
    ob_quality: float = 0.0
    location: float = 0.0
    mitigation: float = 0.0
    liquidity_sweep: float = 0.0
    fvg_alignment: float = 0.0
    risk_reward: float = 0.0
    
    @property
    def quality(self) -> SignalQuality:
        """Classify signal quality based on confluence"""
        if self.total >= 90:
            return SignalQuality.EXCEPTIONAL
        elif self.total >= 75:
            return SignalQuality.HIGH
        elif self.total >= 60:
            return SignalQuality.MEDIUM
        else:
            return SignalQuality.LOW


@dataclass
class Signal:
    """
    Complete trading signal ready for execution
    
    This is the final output of the signal engine, containing all
    information needed for order placement, risk management, and journaling.
    """
    # Identification
    signal_id: str  # Unique identifier
    timestamp: datetime
    symbol: str
    timeframe: str
    
    # Direction & Type
    direction: SignalSide  # BUY or SELL
    entry_type: EntryType  # MARKET or LIMIT
    
    # Price Levels
    entry_price: float
    stop_loss: float
    take_profit: List[float]  # Multiple TP levels
    
    # Order Block Reference
    ob_id: str  # Reference to source OB
    ob_zone: Tuple[float, float]  # (low, high)
    ob_score: float  # OB quality score
    
    # Market Context
    htf_trend: TrendType
    ltf_structure: str  # Description of LTF confirmation
    
    # Confluence & Quality
    confluence: ConfluenceScore
    quality: SignalQuality
    
    # Reasoning & Tags
    reasons: List[str] = field(default_factory=list)  # Human-readable reasons
    tags: List[str] = field(default_factory=list)  # Machine-readable tags
    
    # Risk Management
    risk_reward_ratio: float = 0.0
    position_size_percent: float = 1.0  # % of capital to risk
    
    # Metadata
    metadata: Dict = field(default_factory=dict)
    
    def __str__(self) -> str:
        return (
            f"{self.direction.value.upper()} {self.symbol} @ {self.entry_price:.2f} "
            f"| SL: {self.stop_loss:.2f} | TP: {self.take_profit[0]:.2f} "
            f"| Quality: {self.quality.value.upper()} ({self.confluence.total:.1f})"
        )
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization"""
        return {
            "signal_id": self.signal_id,
            "timestamp": self.timestamp.isoformat(),
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "direction": self.direction.value,
            "entry_type": self.entry_type.value,
            "entry_price": self.entry_price,
            "stop_loss": self.stop_loss,
            "take_profit": self.take_profit,
            "ob_zone": list(self.ob_zone),
            "htf_trend": self.htf_trend.value,
            "confluence_score": self.confluence.total,
            "quality": self.quality.value,
            "risk_reward": self.risk_reward_ratio,
            "reasons": self.reasons,
            "tags": self.tags
        }


@dataclass
class SignalConfig:
    """
    Configuration for signal generation
    
    Tune these parameters for different instruments and risk profiles
    """
    # Signal Filtering
    min_confluence_score: float = 65.0  # Minimum confluence to generate signal
    max_signals_per_symbol: int = 3  # Maximum concurrent signals
    
    # HTF Requirements
    require_htf_alignment: bool = True  # Must match HTF trend
    htf_trend_strength_threshold: float = 0.6  # % of recent structure in trend
    
    # OB Requirements
    min_ob_score: float = 55.0  # Minimum OB quality score
    require_bos: bool = True  # OB must have BOS
    prefer_fresh_obs: bool = True  # Prefer OBs with 0 touches
    
    # Location Requirements
    require_correct_zone: bool = True  # Bullish in discount, bearish in premium
    zone_threshold: float = 0.15  # 15% buffer for premium/discount
    
    # LTF Confirmation
    require_ltf_confirmation: bool = True  # Require micro structure flip
    ltf_lookback: int = 10  # Candles to check for micro CHoCH/BOS
    
    # Entry & Risk Management
    entry_type: EntryType = EntryType.LIMIT  # Default entry type
    stop_loss_buffer_atr: float = 0.5  # SL buffer (× ATR)
    take_profit_rr_ratios: List[float] = field(default_factory=lambda: [2.0, 3.0])  # RR targets
    use_htf_target: bool = True  # Use HTF structure target as TP
    
    # Confluence Bonuses
    liquidity_sweep_bonus: float = 10.0  # Bonus for sweep
    fvg_alignment_bonus: float = 10.0  # Bonus for FVG alignment
    volume_spike_bonus: float = 5.0  # Bonus for volume confirmation
    
    # Position Sizing
    default_risk_percent: float = 1.0  # % of capital to risk per trade
    max_risk_per_symbol: float = 2.0  # Max % risk on same symbol


# ═══════════════════════════════════════════════════════════
# HELPER FUNCTIONS
# ═══════════════════════════════════════════════════════════

def generate_signal_id(symbol: str, direction: str, timestamp: datetime) -> str:
    """Generate unique signal ID"""
    ts = timestamp.strftime("%Y%m%d%H%M%S")
    return f"{symbol}_{direction}_{ts}"


def calculate_atr_from_candles(candles: List[Candle], period: int = 14) -> float:
    """Calculate ATR from candle list"""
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


# ═══════════════════════════════════════════════════════════
# SMC SIGNAL ENGINE
# ═══════════════════════════════════════════════════════════

class SMCSignalEngine:
    """
    Production-ready signal generator for SMC Order Block trading
    
    Converts high-quality OBs into actionable trade signals with:
    - HTF trend validation
    - OB quality filtering
    - LTF confirmation
    - Confluence scoring
    - Risk management
    
    Usage:
        config = SignalConfig(min_confluence_score=70.0)
        engine = SMCSignalEngine(config)
        
        signals = engine.generate_signals(
            order_blocks=obs,
            candles=candles,
            htf_structure=structure,
            symbol="XAUUSD"
        )
    """
    
    def __init__(self, config: SignalConfig):
        """
        Initialize signal engine
        
        Args:
            config: Signal generation configuration
        """
        self.config = config
        logger.info(f"SMC Signal Engine initialized with min confluence: {config.min_confluence_score}")
    
    def generate_signals(
        self,
        order_blocks: List[Tuple[OrderBlock, OrderBlockScore]],
        candles: List[Candle],
        htf_structure: MarketStructure,
        symbol: str,
        timeframe: str = "M15"
    ) -> List[Signal]:
        """
        Generate trading signals from Order Blocks
        
        Main entry point for signal generation.
        
        Args:
            order_blocks: List of (OrderBlock, Score) tuples from detector
            candles: Recent candle data for analysis
            htf_structure: Higher timeframe market structure
            symbol: Trading symbol (e.g., "XAUUSD")
            timeframe: Current timeframe (e.g., "M15")
            
        Returns:
            List of trading signals, ranked by confluence score
        """
        if not order_blocks:
            logger.debug("No order blocks provided")
            return []
        
        if not candles:
            logger.error("No candles provided")
            return []
        
        logger.info(f"Generating signals for {symbol} on {timeframe}")
        logger.info(f"HTF Trend: {htf_structure.trend.value}, OBs: {len(order_blocks)}")
        
        signals = []
        current_price = candles[-1].close
        atr = calculate_atr_from_candles(candles)
        
        for ob, ob_score in order_blocks:
            # Validate OB quality
            if not self._validate_ob_quality(ob, ob_score):
                continue
            
            # Determine signal direction
            signal_direction = self._determine_signal_direction(ob, htf_structure)
            if signal_direction is None:
                continue
            
            # Validate OB location (premium/discount)
            if not self._validate_ob_location(ob, signal_direction, candles):
                continue
            
            # Check LTF confirmation (if required)
            if self.config.require_ltf_confirmation:
                ltf_confirmed, ltf_description = self._check_ltf_confirmation(
                    ob, candles, signal_direction
                )
                if not ltf_confirmed:
                    continue
            else:
                ltf_description = "LTF confirmation disabled"
            
            # Calculate entry, SL, TP
            entry_price = self._calculate_entry_price(ob, signal_direction)
            stop_loss = self._calculate_stop_loss(
                ob, signal_direction, entry_price, atr
            )
            take_profits = self._calculate_take_profits(
                ob, signal_direction, entry_price, stop_loss, htf_structure, candles
            )
            
            if not take_profits:
                logger.debug(f"Could not calculate TP for OB {id(ob)}")
                continue
            
            # Calculate Risk:Reward
            risk = abs(entry_price - stop_loss)
            reward = abs(take_profits[0] - entry_price)
            rr_ratio = reward / risk if risk > 0 else 0.0
            
            # Calculate confluence score
            confluence = self._calculate_confluence(
                ob, ob_score, signal_direction, htf_structure,
                rr_ratio, ltf_description
            )
            
            # Filter by minimum confluence
            if confluence.total < self.config.min_confluence_score:
                logger.debug(f"Signal confluence {confluence.total:.1f} below threshold")
                continue
            
            # Build reasons and tags
            reasons = self._build_signal_reasons(
                ob, ob_score, signal_direction, htf_structure, confluence
            )
            tags = self._build_signal_tags(ob, signal_direction, confluence)
            
            # Create signal
            signal = Signal(
                signal_id=generate_signal_id(symbol, signal_direction.value, datetime.now()),
                timestamp=datetime.now(),
                symbol=symbol,
                timeframe=timeframe,
                direction=signal_direction,
                entry_type=self.config.entry_type,
                entry_price=entry_price,
                stop_loss=stop_loss,
                take_profit=take_profits,
                ob_id=str(id(ob)),
                ob_zone=(ob.zone_low, ob.zone_high),
                ob_score=ob_score.total,
                htf_trend=htf_structure.trend,
                ltf_structure=ltf_description,
                confluence=confluence,
                quality=confluence.quality,
                reasons=reasons,
                tags=tags,
                risk_reward_ratio=rr_ratio,
                position_size_percent=self.config.default_risk_percent
            )
            
            signals.append(signal)
            logger.info(f"Generated {signal}")
        
        # Rank and filter signals
        signals = self._rank_and_filter_signals(signals)
        
        logger.info(f"Generated {len(signals)} signals for {symbol}")
        return signals
    
    # ═══════════════════════════════════════════════════════════
    # VALIDATION METHODS
    # ═══════════════════════════════════════════════════════════
    
    def _validate_ob_quality(self, ob: OrderBlock, ob_score: OrderBlockScore) -> bool:
        """Validate Order Block quality meets minimum requirements"""
        if ob_score.total < self.config.min_ob_score:
            logger.debug(f"OB score {ob_score.total:.1f} below minimum")
            return False
        
        if self.config.require_bos and not ob.associated_bos:
            logger.debug("OB missing required BOS")
            return False
        
        if ob.mitigated:
            return False
        
        if self.config.prefer_fresh_obs and ob.touch_count > 1:
            return False
        
        return True
    
    def _determine_signal_direction(
        self, ob: OrderBlock, htf_structure: MarketStructure
    ) -> Optional[SignalSide]:
        """Determine signal direction based on OB type and HTF alignment"""
        signal_dir = SignalSide.BUY if ob.type == OrderBlockType.BULLISH else SignalSide.SELL
        
        if self.config.require_htf_alignment:
            if signal_dir == SignalSide.BUY and htf_structure.trend != TrendType.BULLISH:
                return None
            if signal_dir == SignalSide.SELL and htf_structure.trend != TrendType.BEARISH:
                return None
        
        return signal_dir
    
    def _validate_ob_location(
        self, ob: OrderBlock, signal_direction: SignalSide, candles: List[Candle]
    ) -> bool:
        """Validate OB is in correct zone (discount for buy, premium for sell)"""
        if not self.config.require_correct_zone:
            return True
        
        recent = candles[-50:]
        range_high = max(c.high for c in recent)
        range_low = min(c.low for c in recent)
        range_mid = (range_high + range_low) / 2
        threshold = (range_high - range_low) * self.config.zone_threshold
        ob_mid = (ob.zone_high + ob.zone_low) / 2
        
        if signal_direction == SignalSide.BUY:
            return ob_mid < (range_mid - threshold)
        else:
            return ob_mid > (range_mid + threshold)
    
    def _check_ltf_confirmation(
        self, ob: OrderBlock, candles: List[Candle], signal_direction: SignalSide
    ) -> Tuple[bool, str]:
        """Check for LTF confirmation (micro CHoCH/BOS within OB)"""
        ob_zone_candles = [
            c for c in candles[-self.config.ltf_lookback:]
            if ob.is_price_in_zone(c.close)
        ]
        
        if not ob_zone_candles:
            return False, "No price action in OB zone"
        
        for candle in ob_zone_candles:
            if signal_direction == SignalSide.BUY:
                wick_size = candle.open - candle.low
                body_size = abs(candle.close - candle.open)
                if candle.low < ob.creation_price and candle.close > candle.open:
                    if wick_size > body_size * 0.5:
                        return True, f"Bullish wick rejection at {candle.low:.2f}"
            else:
                wick_size = candle.high - candle.open
                body_size = abs(candle.close - candle.open)
                if candle.high > ob.creation_price and candle.close < candle.open:
                    if wick_size > body_size * 0.5:
                        return True, f"Bearish wick rejection at {candle.high:.2f}"
        
        return False, "No LTF confirmation detected"
    
    # ═══════════════════════════════════════════════════════════
    # CALCULATION METHODS
    # ═══════════════════════════════════════════════════════════
    
    def _calculate_entry_price(self, ob: OrderBlock, signal_direction: SignalSide) -> float:
        """Calculate entry price"""
        if self.config.entry_type == EntryType.LIMIT:
            if signal_direction == SignalSide.BUY:
                return ob.zone_low + (ob.zone_high - ob.zone_low) * 0.3
            else:
                return ob.zone_high - (ob.zone_high - ob.zone_low) * 0.3
        return ob.creation_price
    
    def _calculate_stop_loss(
        self, ob: OrderBlock, signal_direction: SignalSide, entry_price: float, atr: float
    ) -> float:
        """Calculate stop loss with ATR-based buffer"""
        buffer = atr * self.config.stop_loss_buffer_atr
        if signal_direction == SignalSide.BUY:
            return ob.zone_low - buffer
        else:
            return ob.zone_high + buffer
    
    def _calculate_take_profits(
        self, ob: OrderBlock, signal_direction: SignalSide, entry_price: float,
        stop_loss: float, htf_structure: MarketStructure, candles: List[Candle]
    ) -> List[float]:
        """Calculate take profit levels"""
        take_profits = []
        risk = abs(entry_price - stop_loss)
        
        if self.config.use_htf_target:
            htf_target = self._get_htf_target(signal_direction, htf_structure, candles)
            if htf_target:
                take_profits.append(htf_target)
        
        for rr in self.config.take_profit_rr_ratios:
            if signal_direction == SignalSide.BUY:
                tp = entry_price + (risk * rr)
            else:
                tp = entry_price - (risk * rr)
            take_profits.append(tp)
        
        take_profits = sorted(list(set(take_profits)))
        if signal_direction == SignalSide.BUY:
            take_profits = [tp for tp in take_profits if tp > entry_price]
        else:
            take_profits = [tp for tp in take_profits if tp < entry_price]
        
        return take_profits[:3]
    
    def _get_htf_target(
        self, signal_direction: SignalSide, htf_structure: MarketStructure, candles: List[Candle]
    ) -> Optional[float]:
        """Get HTF structure target"""
        if signal_direction == SignalSide.BUY:
            if htf_structure.swing_highs:
                recent_sh = max(htf_structure.swing_highs, key=lambda x: x.timestamp)
                return recent_sh.price
            return max(c.high for c in candles[-100:])
        else:
            if htf_structure.swing_lows:
                recent_sl = max(htf_structure.swing_lows, key=lambda x: x.timestamp)
                return recent_sl.price
            return min(c.low for c in candles[-100:])
    
    # ═══════════════════════════════════════════════════════════
    # SCORING METHODS
    # ═══════════════════════════════════════════════════════════
    
    def _calculate_confluence(
        self, ob: OrderBlock, ob_score: OrderBlockScore, signal_direction: SignalSide,
        htf_structure: MarketStructure, rr_ratio: float, ltf_desc: str
    ) -> ConfluenceScore:
        """Calculate comprehensive confluence score"""
        # HTF Alignment (0-25)
        htf_score = 25.0 if self._htf_aligned(signal_direction, htf_structure) else 5.0
        
        # OB Quality (0-25) - normalized from OB score
        ob_quality = min(25.0, (ob_score.total / 100.0) * 25.0)
        
        # Location (0-15)
        location_score = 15.0  # Already validated if we got here
        
        # Mitigation (0-10)
        mitigation_score = 10.0 if ltf_desc != "No LTF confirmation detected" else 5.0
        
        # Liquidity Sweep (0-10)
        sweep_score = self.config.liquidity_sweep_bonus if ob.liquidity_sweep else 0.0
        
        # FVG Alignment (0-10)
        fvg_score = self.config.fvg_alignment_bonus if ob.has_fvg_alignment else 0.0
        
        # Risk/Reward (0-5)
        rr_score = 5.0 if rr_ratio >= 2.0 else (rr_ratio / 2.0) * 5.0
        
        total = htf_score + ob_quality + location_score + mitigation_score + sweep_score + fvg_score + rr_score
        
        return ConfluenceScore(
            total=total,
            htf_alignment=htf_score,
            ob_quality=ob_quality,
            location=location_score,
            mitigation=mitigation_score,
            liquidity_sweep=sweep_score,
            fvg_alignment=fvg_score,
            risk_reward=rr_score
        )
    
    def _htf_aligned(self, signal_direction: SignalSide, htf_structure: MarketStructure) -> bool:
        """Check if signal direction aligns with HTF trend"""
        if signal_direction == SignalSide.BUY:
            return htf_structure.trend == TrendType.BULLISH
        else:
            return htf_structure.trend == TrendType.BEARISH
    
    # ═══════════════════════════════════════════════════════════
    # SIGNAL BUILDING METHODS
    # ═══════════════════════════════════════════════════════════
    
    def _build_signal_reasons(
        self, ob: OrderBlock, ob_score: OrderBlockScore, signal_direction: SignalSide,
        htf_structure: MarketStructure, confluence: ConfluenceScore
    ) -> List[str]:
        """Build human-readable reasons for signal"""
        reasons = []
        
        reasons.append(f"HTF Trend: {htf_structure.trend.value}")
        reasons.append(f"OB Quality Score: {ob_score.total:.1f}/100")
        reasons.append(f"OB Type: {ob.type.value}")
        
        if ob.liquidity_sweep:
            reasons.append(f"Liquidity Sweep: {ob.sweep_direction}")
        
        if ob.has_fvg_alignment:
            reasons.append("FVG Alignment: Yes")
        
        if ob.roc_value:
            reasons.append(f"ROC Impulse: {ob.roc_value:.2f}%")
        
        if ob.volume_spike:
            reasons.append(f"Volume Spike: {ob.volume_ratio:.2f}x")
        
        reasons.append(f"Confluence Score: {confluence.total:.1f}/100")
        
        return reasons
    
    def _build_signal_tags(
        self, ob: OrderBlock, signal_direction: SignalSide, confluence: ConfluenceScore
    ) -> List[str]:
        """Build machine-readable tags for signal"""
        tags = [
            signal_direction.value,
            ob.type.value,
            confluence.quality.value
        ]
        
        if ob.liquidity_sweep:
            tags.append("liquidity_sweep")
        if ob.has_fvg_alignment:
            tags.append("fvg_aligned")
        if ob.volume_spike:
            tags.append("volume_spike")
        if ob.roc_value and ob.roc_value >= 3.0:
            tags.append("strong_roc")
        if ob.touch_count == 0:
            tags.append("fresh_ob")
        
        return tags
    
    def _rank_and_filter_signals(self, signals: List[Signal]) -> List[Signal]:
        """Rank signals by confluence and filter to top N"""
        # Sort by confluence score (descending)
        signals.sort(key=lambda s: s.confluence.total, reverse=True)
        
        # Limit to max signals per symbol
        return signals[:self.config.max_signals_per_symbol]
