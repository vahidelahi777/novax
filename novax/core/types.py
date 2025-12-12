"""
Core Type Definitions and Dataclasses for SMC Trading System
Enterprise-grade type safety and structured data
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any, Tuple
import pandas as pd


# ═══════════════════════════════════════════════════════════
# ENUMERATIONS
# ═══════════════════════════════════════════════════════════

class TrendType(Enum):
    """Market trend classification"""
    BULLISH = "bullish"
    BEARISH = "bearish"
    RANGING = "ranging"
    UNKNOWN = "unknown"


class SwingType(Enum):
    """Swing point classification"""
    SWING_HIGH = "SH"
    SWING_LOW = "SL"


class OrderBlockType(Enum):
    """Order block classification"""
    BULLISH = "bullish"
    BEARISH = "bearish"


class StructureBreakType(Enum):
    """Structure break classification"""
    BOS = "bos"  # Break of Structure
    CHOCH = "choch"  # Change of Character


class SignalSide(Enum):
    """Trade signal direction"""
    BUY = "buy"
    SELL = "sell"


class TradeStatus(Enum):
    """Trade execution status"""
    PENDING = "pending"
    OPEN = "open"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class Timeframe(Enum):
    """Supported timeframes"""
    M1 = "1min"
    M3 = "3min"
    M5 = "5min"
    M15 = "15min"
    H1 = "1h"
    H4 = "4h"
    D1 = "1d"


# ═══════════════════════════════════════════════════════════
# MARKET STRUCTURE
# ═══════════════════════════════════════════════════════════

@dataclass
class SwingPoint:
    """Represents a swing high or swing low in price action"""
    type: SwingType
    price: float
    index: int
    timestamp: datetime
    timeframe: Timeframe
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __str__(self) -> str:
        return f"{self.type.value} @ {self.price:.2f} ({self.timestamp})"


@dataclass
class MarketStructure:
    """Current market structure state"""
    trend: TrendType
    timeframe: Timeframe
    swing_highs: List[SwingPoint] = field(default_factory=list)
    swing_lows: List[SwingPoint] = field(default_factory=list)
    last_hh: Optional[SwingPoint] = None
    last_lh: Optional[SwingPoint] = None
    last_hl: Optional[SwingPoint] = None
    last_ll: Optional[SwingPoint] = None
    updated_at: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def is_bullish(self) -> bool:
        return self.trend == TrendType.BULLISH
    
    @property
    def is_bearish(self) -> bool:
        return self.trend == TrendType.BEARISH
    
    @property
    def is_ranging(self) -> bool:
        return self.trend == TrendType.RANGING


@dataclass
class StructureBreak:
    """Represents a Break of Structure (BOS) or Change of Character (CHoCH)"""
    type: StructureBreakType
    direction: SignalSide  # Direction of the break
    price: float
    index: int
    timestamp: datetime
    timeframe: Timeframe
    previous_structure: Optional[SwingPoint] = None
    impulsive_move: bool = False  # Was it a strong impulsive break?
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __str__(self) -> str:
        return f"{self.type.value.upper()} {self.direction.value} @ {self.price:.2f}"


# ═══════════════════════════════════════════════════════════
# ORDER BLOCKS
# ═══════════════════════════════════════════════════════════

@dataclass
class OrderBlock:
    """Represents an institutional Order Block zone"""
    type: OrderBlockType
    zone_low: float
    zone_high: float
    creation_price: float
    creation_index: int
    creation_time: datetime
    timeframe: Timeframe
    
    # OB Quality Metrics
    impulse_strength: float = 0.0  # Strength of the move from OB (ATR multiple)
    distance_from_structure: float = 0.0  # Distance from key swing
    
    # Enhanced Impulse Metrics (Sonarlab-style)
    roc_value: Optional[float] = None  # Rate of Change % for impulse
    volume_spike: bool = False  # Was there a volume spike?
    volume_ratio: Optional[float] = None  # Volume / SMA(volume)
    
    # Liquidity Context
    liquidity_sweep: bool = False  # Formed after liquidity sweep?
    sweep_direction: Optional[str] = None  # "buy_side" or "sell_side"
    
    # Fair Value Gap Alignment
    has_fvg_alignment: bool = False  # OB aligns with FVG?
    fvg_zone: Optional[Tuple[float, float]] = None  # FVG zone if aligned
    
    # State Management
    mitigated: bool = False
    mitigation_time: Optional[datetime] = None
    touch_count: int = 0
    last_touch_time: Optional[datetime] = None
    
    # Associated structure break
    associated_bos: Optional[StructureBreak] = None
    
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def is_valid(self) -> bool:
        """Check if OB is still valid (not mitigated)"""
        return not self.mitigated
    
    @property
    def zone_size(self) -> float:
        """Size of the OB zone in price"""
        return self.zone_high - self.zone_low
    
    def is_price_in_zone(self, price: float, buffer: float = 0.0) -> bool:
        """Check if price is within the OB zone (with optional buffer)"""
        return (self.zone_low - buffer) <= price <= (self.zone_high + buffer)
    
    def __str__(self) -> str:
        status = "VALID" if self.is_valid else "MITIGATED"
        return f"{self.type.value.upper()} OB [{self.zone_low:.2f}-{self.zone_high:.2f}] {status}"


# ═══════════════════════════════════════════════════════════
# SIGNALS & TRADES
# ═══════════════════════════════════════════════════════════

@dataclass
class TradingSignal:
    """Complete trading signal with all required information"""
    # Core Signal Info
    signal_id: str
    side: SignalSide
    symbol: str
    entry_price: float
    stop_loss: float
    take_profits: List[float]  # Multiple TP levels
    
    # Context & Confidence (required fields)
    htf_trend: TrendType
    ltf_trend: TrendType
    
    # Timestamps
    generated_at: datetime
    valid_until: Optional[datetime] = None
    confidence_score: float = 0.0  # 0-100
    
    # Associated Elements
    order_block: Optional[OrderBlock] = None
    structure_break: Optional[StructureBreak] = None
    htf_structure: Optional[MarketStructure] = None
    ltf_structure: Optional[MarketStructure] = None
    
    # Risk Metrics
    risk_reward_ratio: float = 0.0
    risk_amount_pips: float = 0.0
    reward_amount_pips: float = 0.0
    
    # Signal Quality
    rejection_confirmed: bool = False
    bos_confirmed: bool = False
    ob_tap_confirmed: bool = False
    
    # Metadata
    reason: str = ""  # Human-readable reason for signal
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def is_valid(self) -> bool:
        """Check if signal is still valid"""
        if self.valid_until:
            return datetime.utcnow() < self.valid_until
        return True
    
    @property
    def is_high_quality(self) -> bool:
        """Check if this is a high-quality setup"""
        return (
            self.confidence_score >= 70 and
            self.rejection_confirmed and
            self.bos_confirmed and
            self.ob_tap_confirmed
        )
    
    def __str__(self) -> str:
        rr = f"{self.risk_reward_ratio:.1f}R"
        conf = f"{self.confidence_score:.0f}%"
        return f"{self.side.value.upper()} {self.symbol} @ {self.entry_price:.2f} | SL: {self.stop_loss:.2f} | {rr} | {conf}"


@dataclass
class Trade:
    """Executed trade with full lifecycle tracking"""
    trade_id: str
    signal: TradingSignal
    
    # Execution Info
    status: TradeStatus
    entry_time: Optional[datetime] = None
    entry_price_actual: Optional[float] = None
    exit_time: Optional[datetime] = None
    exit_price: Optional[float] = None
    
    # Position Info
    position_size: float = 0.0
    position_value: float = 0.0
    
    # PnL Tracking
    realized_pnl: float = 0.0
    realized_pnl_pips: float = 0.0
    max_favorable_excursion: float = 0.0
    max_adverse_excursion: float = 0.0
    
    # Partial Exits
    partial_exits: List[Dict[str, Any]] = field(default_factory=list)
    
    # Management
    break_even_hit: bool = False
    trailing_stop_active: bool = False
    current_stop_loss: Optional[float] = None
    
    # Outcome Analysis
    exit_reason: str = ""
    mistakes: List[str] = field(default_factory=list)
    
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def is_winner(self) -> bool:
        return self.realized_pnl > 0
    
    @property
    def duration_seconds(self) -> Optional[float]:
        if self.entry_time and self.exit_time:
            return (self.exit_time - self.entry_time).total_seconds()
        return None
    
    def __str__(self) -> str:
        status = self.status.value.upper()
        pnl = f"{self.realized_pnl_pips:+.1f} pips" if self.realized_pnl_pips else "N/A"
        return f"Trade {self.trade_id} [{status}] | {self.signal.side.value} | {pnl}"


# ═══════════════════════════════════════════════════════════
# CANDLE DATA
# ═══════════════════════════════════════════════════════════

@dataclass
class Candle:
    """Individual OHLCV candle"""
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    timeframe: Timeframe
    symbol: str
    
    @property
    def body_size(self) -> float:
        return abs(self.close - self.open)
    
    @property
    def upper_wick(self) -> float:
        return self.high - max(self.open, self.close)
    
    @property
    def lower_wick(self) -> float:
        return min(self.open, self.close) - self.low
    
    @property
    def is_bullish(self) -> bool:
        return self.close > self.open
    
    @property
    def is_bearish(self) -> bool:
        return self.close < self.open
    
    @property
    def total_range(self) -> float:
        return self.high - self.low


# ═══════════════════════════════════════════════════════════
# RISK MANAGEMENT
# ═══════════════════════════════════════════════════════════

@dataclass
class RiskParameters:
    """Risk management configuration"""
    risk_per_trade_percent: float = 1.0  # % of balance to risk
    max_risk_per_day_percent: float = 3.0
    max_open_trades: int = 3
    min_risk_reward_ratio: float = 2.0
    use_break_even: bool = True
    break_even_trigger_r: float = 1.0  # Move to BE after 1R profit
    use_trailing_stop: bool = True
    trailing_stop_trigger_r: float = 2.0
    trailing_stop_distance_r: float = 1.0


@dataclass
class PositionSize:
    """Position sizing calculation result"""
    size: float
    value: float
    risk_amount: float
    leverage: float = 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)
