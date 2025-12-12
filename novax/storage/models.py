"""
SQLAlchemy ORM Models for Novax Trading System

Comprehensive database schema for:
- Order Block tracking
- Market structure states
- Signal generation
- Trade execution and outcomes
- Journaling
- ML feature store

Design principles:
- Normalized schema with proper relationships
- JSONB for flexible metadata
- Proper indexing for time-series queries
- Soft deletes where appropriate
- Support for reporting, journaling, and ML workflows
"""

from datetime import datetime
from typing import Optional, Dict, Any, List
from decimal import Decimal
from sqlalchemy import (
    Column, Integer, String, DateTime, Numeric, Boolean, Text,
    ForeignKey, Enum, Index, CheckConstraint, JSON, ARRAY, BigInteger
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, Session
from sqlalchemy.dialects.postgresql import JSONB, ENUM
from sqlalchemy.sql import func
import enum

Base = declarative_base()


# ═══════════════════════════════════════════════════════════
# ENUMERATIONS
# ═══════════════════════════════════════════════════════════

class SymbolType(str, enum.Enum):
    """Instrument type"""
    FOREX = "forex"
    METAL = "metal"
    CRYPTO = "crypto"
    INDEX = "index"
    COMMODITY = "commodity"


class OrderBlockDirection(str, enum.Enum):
    """Order Block direction"""
    BULLISH = "bullish"
    BEARISH = "bearish"


class OrderBlockStatus(str, enum.Enum):
    """Order Block lifecycle status"""
    FRESH = "fresh"
    TOUCHED = "touched"
    MITIGATED = "mitigated"
    INVALIDATED = "invalidated"
    EXPIRED = "expired"


class TrendType(str, enum.Enum):
    """Market trend classification"""
    BULLISH = "bullish"
    BEARISH = "bearish"
    RANGING = "ranging"
    UNKNOWN = "unknown"


class StructureLabel(str, enum.Enum):
    """Market structure patterns"""
    HH = "HH"  # Higher High
    HL = "HL"  # Higher Low
    LH = "LH"  # Lower High
    LL = "LL"  # Lower Low
    EQH = "EQH"  # Equal High
    EQL = "EQL"  # Equal Low


class SignalDirection(str, enum.Enum):
    """Signal direction"""
    BUY = "buy"
    SELL = "sell"


class SignalStatus(str, enum.Enum):
    """Signal lifecycle status"""
    PENDING = "pending"
    TRIGGERED = "triggered"
    CANCELED = "canceled"
    EXPIRED = "expired"
    CLOSED = "closed"


class EntryType(str, enum.Enum):
    """Order entry type"""
    MARKET = "market"
    LIMIT = "limit"
    STOP = "stop"


class TradeStatus(str, enum.Enum):
    """Trade status"""
    OPEN = "open"
    CLOSED = "closed"
    CANCELED = "canceled"


class ExitReason(str, enum.Enum):
    """Trade exit reason"""
    TAKE_PROFIT = "take_profit"
    STOP_LOSS = "stop_loss"
    MANUAL = "manual"
    TIMEOUT = "timeout"
    TRAILING_STOP = "trailing_stop"
    BREAK_EVEN = "break_even"


class PremiumDiscountZone(str, enum.Enum):
    """Price location relative to range"""
    PREMIUM = "premium"
    EQUILIBRIUM = "equilibrium"
    DISCOUNT = "discount"


# ═══════════════════════════════════════════════════════════
# REFERENCE TABLES
# ═══════════════════════════════════════════════════════════

class Symbol(Base):
    """Trading symbols/instruments"""
    __tablename__ = 'symbols'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(20), unique=True, nullable=False, index=True)  # e.g., "XAUUSD"
    type = Column(Enum(SymbolType), nullable=False)
    description = Column(String(100))
    tick_size = Column(Numeric(10, 6))  # Minimum price movement
    lot_size = Column(Numeric(10, 6))  # Standard lot size
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    metadata = Column(JSONB, default={})
    
    # Relationships
    order_blocks = relationship("OrderBlock", back_populates="symbol")
    market_structures = relationship("MarketStructureState", back_populates="symbol")
    signals = relationship("Signal", back_populates="symbol")
    trades = relationship("Trade", back_populates="symbol")
    ml_snapshots = relationship("MLFeatureSnapshot", back_populates="symbol")
    
    def __repr__(self):
        return f"<Symbol(name='{self.name}', type='{self.type}')>"


class Timeframe(Base):
    """Trading timeframes"""
    __tablename__ = 'timeframes'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(10), unique=True, nullable=False, index=True)  # e.g., "M5", "H1"
    seconds = Column(Integer, nullable=False)  # Duration in seconds
    display_name = Column(String(20))  # e.g., "5 Minutes", "1 Hour"
    sort_order = Column(Integer, default=0)  # For UI ordering
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    order_blocks = relationship("OrderBlock", back_populates="timeframe")
    market_structures = relationship("MarketStructureState", back_populates="timeframe")
    signals = relationship("Signal", foreign_keys="[Signal.timeframe_id]", back_populates="timeframe")
    ml_snapshots = relationship("MLFeatureSnapshot", back_populates="timeframe")
    
    def __repr__(self):
        return f"<Timeframe(name='{self.name}', seconds={self.seconds})>"


# ═══════════════════════════════════════════════════════════
# CORE ENTITIES
# ═══════════════════════════════════════════════════════════

class OrderBlock(Base):
    """
    Order Block detection and tracking
    
    Stores all Order Blocks detected by the SMC engine with:
    - Core OB properties (zone, type, BOS)
    - Enhanced features (ROC, volume, liquidity, FVG)
    - Quality scores
    - Status tracking (fresh, mitigated, etc.)
    """
    __tablename__ = 'order_blocks'
    
    id = Column(BigInteger, primary_key=True)
    
    # Foreign Keys
    symbol_id = Column(Integer, ForeignKey('symbols.id'), nullable=False, index=True)
    timeframe_id = Column(Integer, ForeignKey('timeframes.id'), nullable=False, index=True)
    
    # Order Block Properties
    direction = Column(Enum(OrderBlockDirection), nullable=False, index=True)
    created_at = Column(DateTime, nullable=False, index=True)  # Candle timestamp
    
    # Zone Definition
    zone_high = Column(Numeric(12, 6), nullable=False)
    zone_low = Column(Numeric(12, 6), nullable=False)
    creation_price = Column(Numeric(12, 6), nullable=False)  # Close price of OB candle
    creation_index = Column(Integer)  # Candle index at creation
    
    # Break of Structure (BOS)
    bos_price = Column(Numeric(12, 6))  # Price where BOS occurred
    bos_time = Column(DateTime)  # Time of BOS
    bos_type = Column(String(20))  # "bullish" or "bearish"
    
    # Impulse Metrics
    impulse_strength = Column(Numeric(8, 4))  # ATR multiple
    atr_at_creation = Column(Numeric(10, 6))  # ATR value when OB created
    displacement_size = Column(Numeric(12, 6))  # Actual price movement
    consecutive_candles = Column(Integer)  # Number of impulse candles
    
    # Enhanced Features (Sonarlab-style)
    roc_value = Column(Numeric(8, 4))  # Rate of Change %
    volume_spike_flag = Column(Boolean, default=False, index=True)
    volume_ratio = Column(Numeric(8, 4))  # Volume / SMA ratio
    
    # Liquidity Context
    liquidity_sweep_flag = Column(Boolean, default=False, index=True)
    sweep_direction = Column(String(20))  # "buy_side" or "sell_side"
    
    # Fair Value Gap Alignment
    fvg_alignment_flag = Column(Boolean, default=False, index=True)
    fvg_zone_low = Column(Numeric(12, 6))
    fvg_zone_high = Column(Numeric(12, 6))
    
    # Location Context
    premium_discount_zone = Column(Enum(PremiumDiscountZone), index=True)
    distance_from_range_mid = Column(Numeric(10, 6))  # Distance from equilibrium
    
    # Quality Scoring
    ob_score = Column(Numeric(6, 2), index=True)  # Overall OB score (0-118)
    freshness_score = Column(Numeric(5, 2))
    impulse_score = Column(Numeric(5, 2))
    location_score = Column(Numeric(5, 2))
    htf_alignment_score = Column(Numeric(5, 2))
    roc_bonus = Column(Numeric(5, 2))
    volume_bonus = Column(Numeric(5, 2))
    sweep_bonus = Column(Numeric(5, 2))
    fvg_bonus = Column(Numeric(5, 2))
    
    # Status Tracking
    status = Column(Enum(OrderBlockStatus), default=OrderBlockStatus.FRESH, nullable=False, index=True)
    touches_count = Column(Integer, default=0)
    first_touch_time = Column(DateTime)
    last_touch_time = Column(DateTime)
    mitigation_time = Column(DateTime)
    mitigation_price = Column(Numeric(12, 6))
    invalidation_time = Column(DateTime)
    invalidation_reason = Column(String(100))
    
    # Metadata
    metadata = Column(JSONB, default={})  # Flexible storage for extra fields
    notes = Column(Text)
    
    # Timestamps
    inserted_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Soft Delete
    deleted_at = Column(DateTime, nullable=True)
    
    # Relationships
    symbol = relationship("Symbol", back_populates="order_blocks")
    timeframe = relationship("Timeframe", back_populates="order_blocks")
    signals = relationship("Signal", back_populates="order_block")
    ml_snapshots = relationship("MLFeatureSnapshot", back_populates="order_block")
    
    # Indexes
    __table_args__ = (
        Index('idx_ob_symbol_time', 'symbol_id', 'created_at'),
        Index('idx_ob_symbol_tf_status', 'symbol_id', 'timeframe_id', 'status'),
        Index('idx_ob_score', 'ob_score'),
        Index('idx_ob_active', 'status', 'deleted_at'),
    )
    
    def __repr__(self):
        return f"<OrderBlock(id={self.id}, {self.direction.value}, score={self.ob_score}, status={self.status.value})>"
    
    # Helper Methods
    @property
    def is_fresh(self) -> bool:
        """Check if OB is fresh (untouched)"""
        return self.status == OrderBlockStatus.FRESH and self.touches_count == 0
    
    @property
    def is_active(self) -> bool:
        """Check if OB is still active (not mitigated/invalidated)"""
        return self.status in [OrderBlockStatus.FRESH, OrderBlockStatus.TOUCHED] and self.deleted_at is None
    
    @property
    def zone_size(self) -> Optional[Decimal]:
        """Calculate OB zone size"""
        if self.zone_high and self.zone_low:
            return self.zone_high - self.zone_low
        return None
    
    def is_price_in_zone(self, price: Decimal, buffer: Decimal = Decimal('0.0')) -> bool:
        """Check if price is within OB zone"""
        return (self.zone_low - buffer) <= price <= (self.zone_high + buffer)


class MarketStructureState(Base):
    """
    Market structure snapshots over time
    
    Tracks swing points, trends, and structure breaks for each symbol/timeframe
    """
    __tablename__ = 'market_structure_states'
    
    id = Column(BigInteger, primary_key=True)
    
    # Foreign Keys
    symbol_id = Column(Integer, ForeignKey('symbols.id'), nullable=False, index=True)
    timeframe_id = Column(Integer, ForeignKey('timeframes.id'), nullable=False, index=True)
    
    # Structure State
    timestamp = Column(DateTime, nullable=False, index=True)
    structure_label = Column(Enum(StructureLabel))  # HH, HL, LH, LL
    trend = Column(Enum(TrendType), nullable=False, index=True)
    
    # Last BOS/CHoCH
    last_bos_type = Column(String(20))  # "bullish_bos", "bearish_bos", "choch"
    last_bos_price = Column(Numeric(12, 6))
    last_bos_time = Column(DateTime)
    
    # Range Definition
    range_high = Column(Numeric(12, 6), nullable=False)
    range_low = Column(Numeric(12, 6), nullable=False)
    range_mid = Column(Numeric(12, 6))
    
    # Swing Points
    last_swing_high = Column(Numeric(12, 6))
    last_swing_high_time = Column(DateTime)
    last_swing_low = Column(Numeric(12, 6))
    last_swing_low_time = Column(DateTime)
    
    # Volatility
    atr_value = Column(Numeric(10, 6))
    atr_period = Column(Integer, default=14)
    
    # Metadata
    metadata = Column(JSONB, default={})
    
    # Timestamps
    inserted_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    symbol = relationship("Symbol", back_populates="market_structures")
    timeframe = relationship("Timeframe", back_populates="market_structures")
    
    # Indexes
    __table_args__ = (
        Index('idx_ms_symbol_tf_time', 'symbol_id', 'timeframe_id', 'timestamp'),
        Index('idx_ms_trend', 'trend', 'timestamp'),
    )
    
    def __repr__(self):
        return f"<MarketStructure(symbol_id={self.symbol_id}, trend={self.trend.value}, time={self.timestamp})>"
    
    @property
    def range_size(self) -> Optional[Decimal]:
        """Calculate range size"""
        if self.range_high and self.range_low:
            return self.range_high - self.range_low
        return None
    
    @property
    def is_bullish(self) -> bool:
        return self.trend == TrendType.BULLISH
    
    @property
    def is_bearish(self) -> bool:
        return self.trend == TrendType.BEARISH


# Continued in next message due to length...
