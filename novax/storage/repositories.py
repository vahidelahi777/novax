"""
Repository/Service Layer for Novax Database Operations

Provides high-level interfaces for:
- Storing Order Blocks
- Logging Signals
- Tracking Trades
- Journaling
- ML Feature Snapshots
- Querying for reports and analysis

Design Pattern: Repository Pattern with Service Layer
"""

from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime, timedelta
from decimal import Decimal
from sqlalchemy import and_, or_, func, desc, asc
from sqlalchemy.orm import Session, sessionmaker, joinedload
from sqlalchemy.engine import Engine
import logging
import pandas as pd

from novax.storage.models import (
    Symbol, Timeframe, OrderBlock, MarketStructureState,
    OrderBlockStatus, OrderBlockDirection, TrendType
)
from novax.storage.models_extended import (
    Signal, Trade, JournalingEntry, MLFeatureSnapshot,
    SignalStatus, SignalDirection, TradeStatus, ExitReason
)
from novax.core.types import OrderBlock as OrderBlockType, Signal as SignalType

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════
# BASE REPOSITORY CLASS
# ═══════════════════════════════════════════════════════════

class BaseRepository:
    """Base repository with common database operations"""
    
    def __init__(self, session: Session):
        self.session = session
    
    def commit(self):
        """Commit transaction"""
        try:
            self.session.commit()
        except Exception as e:
            self.session.rollback()
            logger.error(f"❌ Commit failed: {e}")
            raise
    
    def rollback(self):
        """Rollback transaction"""
        self.session.rollback()
    
    def close(self):
        """Close session"""
        self.session.close()


# ═══════════════════════════════════════════════════════════
# ORDER BLOCK REPOSITORY
# ═══════════════════════════════════════════════════════════

class OrderBlockRepository(BaseRepository):
    """Repository for Order Block operations"""
    
    def save_order_block(
        self,
        ob: OrderBlockType,
        symbol_name: str,
        timeframe_name: str,
        ob_score_breakdown: Optional[Dict] = None
    ) -> OrderBlock:
        """
        Save Order Block from SMC engine to database
        
        Args:
            ob: OrderBlock from SMC engine
            symbol_name: Symbol name (e.g., "XAUUSD")
            timeframe_name: Timeframe (e.g., "M15")
            ob_score_breakdown: Score breakdown dict
            
        Returns:
            Saved OrderBlock model
        """
        # Get or create symbol
        symbol = self.session.query(Symbol).filter_by(name=symbol_name).first()
        if not symbol:
            raise ValueError(f"Symbol {symbol_name} not found in database")
        
        # Get or create timeframe
        timeframe = self.session.query(Timeframe).filter_by(name=timeframe_name).first()
        if not timeframe:
            raise ValueError(f"Timeframe {timeframe_name} not found in database")
        
        # Create OrderBlock record
        db_ob = OrderBlock(
            symbol_id=symbol.id,
            timeframe_id=timeframe.id,
            direction=OrderBlockDirection(ob.type.value),
            created_at=ob.creation_time,
            zone_high=ob.zone_high,
            zone_low=ob.zone_low,
            creation_price=ob.creation_price,
            creation_index=ob.creation_index,
            impulse_strength=ob.impulse_strength,
            atr_at_creation=ob_score_breakdown.get('atr') if ob_score_breakdown else None,
            roc_value=ob.roc_value,
            volume_spike_flag=ob.volume_spike,
            volume_ratio=ob.volume_ratio,
            liquidity_sweep_flag=ob.liquidity_sweep,
            sweep_direction=ob.sweep_direction,
            fvg_alignment_flag=ob.has_fvg_alignment,
            fvg_zone_low=ob.fvg_zone[0] if ob.fvg_zone else None,
            fvg_zone_high=ob.fvg_zone[1] if ob.fvg_zone else None,
            ob_score=ob_score_breakdown.get('total') if ob_score_breakdown else None,
            freshness_score=ob_score_breakdown.get('freshness') if ob_score_breakdown else None,
            impulse_score=ob_score_breakdown.get('impulse') if ob_score_breakdown else None,
            location_score=ob_score_breakdown.get('location') if ob_score_breakdown else None,
            htf_alignment_score=ob_score_breakdown.get('htf_alignment') if ob_score_breakdown else None,
            roc_bonus=ob_score_breakdown.get('roc_bonus') if ob_score_breakdown else None,
            volume_bonus=ob_score_breakdown.get('volume_bonus') if ob_score_breakdown else None,
            sweep_bonus=ob_score_breakdown.get('sweep_bonus') if ob_score_breakdown else None,
            fvg_bonus=ob_score_breakdown.get('fvg_bonus') if ob_score_breakdown else None,
            status=OrderBlockStatus.FRESH if ob.touch_count == 0 else OrderBlockStatus.TOUCHED,
            touches_count=ob.touch_count,
            mitigation_time=ob.mitigation_time if hasattr(ob, 'mitigation_time') else None,
            metadata=ob.metadata if hasattr(ob, 'metadata') else {}
        )
        
        self.session.add(db_ob)
        self.commit()
        
        logger.info(f"✅ Saved OrderBlock: id={db_ob.id}, {db_ob.direction.value}, score={db_ob.ob_score}")
        return db_ob
    
    def update_ob_status(
        self,
        ob_id: int,
        status: OrderBlockStatus,
        touches_count: Optional[int] = None,
        mitigation_time: Optional[datetime] = None
    ):
        """Update Order Block status"""
        ob = self.session.query(OrderBlock).filter_by(id=ob_id).first()
        if not ob:
            raise ValueError(f"OrderBlock {ob_id} not found")
        
        ob.status = status
        if touches_count is not None:
            ob.touches_count = touches_count
        if mitigation_time:
            ob.mitigation_time = mitigation_time
        
        self.commit()
        logger.info(f"✅ Updated OrderBlock {ob_id}: status={status.value}")
    
    def list_recent_order_blocks(
        self,
        symbol_name: str,
        timeframe_name: str,
        status: Optional[OrderBlockStatus] = None,
        limit: int = 50
    ) -> List[OrderBlock]:
        """
        List recent Order Blocks
        
        Args:
            symbol_name: Symbol filter
            timeframe_name: Timeframe filter
            status: Status filter (e.g., FRESH)
            limit: Max results
            
        Returns:
            List of OrderBlock models
        """
        query = self.session.query(OrderBlock).join(Symbol).join(Timeframe).filter(
            Symbol.name == symbol_name,
            Timeframe.name == timeframe_name,
            OrderBlock.deleted_at.is_(None)
        )
        
        if status:
            query = query.filter(OrderBlock.status == status)
        
        query = query.order_by(desc(OrderBlock.created_at)).limit(limit)
        
        return query.all()
    
    def get_active_order_blocks(
        self,
        symbol_name: str,
        timeframe_name: Optional[str] = None,
        min_score: Optional[float] = None
    ) -> List[OrderBlock]:
        """
        Get all active (fresh/touched) Order Blocks
        
        Args:
            symbol_name: Symbol filter
            timeframe_name: Optional timeframe filter
            min_score: Minimum OB score filter
            
        Returns:
            List of active OrderBlocks
        """
        query = self.session.query(OrderBlock).join(Symbol).filter(
            Symbol.name == symbol_name,
            OrderBlock.status.in_([OrderBlockStatus.FRESH, OrderBlockStatus.TOUCHED]),
            OrderBlock.deleted_at.is_(None)
        )
        
        if timeframe_name:
            query = query.join(Timeframe).filter(Timeframe.name == timeframe_name)
        
        if min_score is not None:
            query = query.filter(OrderBlock.ob_score >= min_score)
        
        query = query.order_by(desc(OrderBlock.ob_score))
        
        return query.all()


# ═══════════════════════════════════════════════════════════
# SIGNAL REPOSITORY
# ═══════════════════════════════════════════════════════════

class SignalRepository(BaseRepository):
    """Repository for Signal operations"""
    
    def save_signal(
        self,
        signal: SignalType,
        symbol_name: str,
        timeframe_name: str,
        htf_timeframe_name: str,
        ob_id: Optional[int] = None
    ) -> Signal:
        """
        Save Signal from signal engine to database
        
        Args:
            signal: Signal from signal engine
            symbol_name: Symbol name
            timeframe_name: Signal timeframe
            htf_timeframe_name: HTF timeframe
            ob_id: Associated OrderBlock ID
            
        Returns:
            Saved Signal model
        """
        # Get references
        symbol = self.session.query(Symbol).filter_by(name=symbol_name).first()
        timeframe = self.session.query(Timeframe).filter_by(name=timeframe_name).first()
        htf_timeframe = self.session.query(Timeframe).filter_by(name=htf_timeframe_name).first()
        
        if not symbol or not timeframe or not htf_timeframe:
            raise ValueError("Symbol or timeframe not found")
        
        # Create Signal record
        db_signal = Signal(
            signal_uid=signal.signal_uid,
            symbol_id=symbol.id,
            timeframe_id=timeframe.id,
            htf_timeframe_id=htf_timeframe.id,
            order_block_id=ob_id,
            direction=SignalDirection(signal.direction.value),
            entry_type=signal.entry_type,
            created_at=signal.created_at,
            planned_entry_price=signal.entry_price,
            planned_stop_loss=signal.stop_loss,
            planned_take_profit=signal.take_profit[0] if signal.take_profit else None,
            planned_tp1=signal.take_profit[0] if len(signal.take_profit) > 0 else None,
            planned_tp2=signal.take_profit[1] if len(signal.take_profit) > 1 else None,
            planned_tp3=signal.take_profit[2] if len(signal.take_profit) > 2 else None,
            risk_reward_planned=signal.risk_reward,
            ob_score_at_signal=signal.ob_score,
            confluence_score=signal.confluence.total,
            htf_alignment_score=signal.confluence.htf_alignment,
            ob_quality_score=signal.confluence.ob_quality,
            location_score=signal.confluence.location,
            mitigation_score=signal.confluence.mitigation,
            liquidity_sweep_score=signal.confluence.liquidity_sweep,
            fvg_alignment_score=signal.confluence.fvg_alignment,
            risk_reward_score=signal.confluence.risk_reward,
            reasons=signal.reasons,
            tags=signal.tags,
            htf_trend=signal.htf_trend if hasattr(signal, 'htf_trend') else None,
            ltf_confirmation=signal.ltf_confirmation if hasattr(signal, 'ltf_confirmation') else None,
            status=SignalStatus.PENDING,
            metadata=signal.metadata if hasattr(signal, 'metadata') else {}
        )
        
        self.session.add(db_signal)
        self.commit()
        
        logger.info(f"✅ Saved Signal: uid={db_signal.signal_uid}, {db_signal.direction.value}, confluence={db_signal.confluence_score}")
        return db_signal
    
    def update_signal_status(
        self,
        signal_uid: str,
        status: SignalStatus,
        actual_entry_price: Optional[Decimal] = None,
        triggered_at: Optional[datetime] = None
    ):
        """Update signal status"""
        signal = self.session.query(Signal).filter_by(signal_uid=signal_uid).first()
        if not signal:
            raise ValueError(f"Signal {signal_uid} not found")
        
        signal.status = status
        if actual_entry_price:
            signal.actual_entry_price = actual_entry_price
        if triggered_at:
            signal.triggered_at = triggered_at
        
        self.commit()
        logger.info(f"✅ Updated Signal {signal_uid}: status={status.value}")
    
    def list_active_signals(
        self,
        symbol_name: str,
        min_confluence: Optional[float] = None
    ) -> List[Signal]:
        """
        List active (pending) signals
        
        Args:
            symbol_name: Symbol filter
            min_confluence: Minimum confluence score
            
        Returns:
            List of active signals
        """
        query = self.session.query(Signal).join(Symbol).filter(
            Symbol.name == symbol_name,
            Signal.status == SignalStatus.PENDING,
            Signal.deleted_at.is_(None)
        )
        
        if min_confluence:
            query = query.filter(Signal.confluence_score >= min_confluence)
        
        query = query.order_by(desc(Signal.confluence_score))
        
        return query.all()


# Continued in next file...
