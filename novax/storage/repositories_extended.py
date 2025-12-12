"""
Extended Repositories for Trade, Journaling, and ML Feature Store

Continuation of repository layer for:
- Trade tracking and P&L management
- Journaling entries with emotions and lessons
- ML feature snapshots for dataset generation
"""

from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime, timedelta
from decimal import Decimal
from sqlalchemy import and_, or_, func, desc, asc
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.engine import Engine
import logging
import pandas as pd
import json

from novax.storage.models import Symbol, Timeframe
from novax.storage.models_extended import (
    Signal, Trade, JournalingEntry, MLFeatureSnapshot,
    TradeStatus, ExitReason, SignalDirection
)
from novax.storage.repositories import BaseRepository

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════
# TRADE REPOSITORY
# ═══════════════════════════════════════════════════════════

class TradeRepository(BaseRepository):
    """Repository for Trade operations"""
    
    def open_trade(
        self,
        signal_uid: str,
        symbol_name: str,
        direction: str,
        entry_price: Decimal,
        position_size: Decimal,
        stop_loss: Decimal,
        take_profit: Decimal,
        balance_before: Decimal,
        equity_before: Decimal,
        commission: Decimal = Decimal("0"),
        opened_at: Optional[datetime] = None
    ) -> Trade:
        """
        Open a new trade
        
        Args:
            signal_uid: Associated signal UID
            symbol_name: Symbol name
            direction: "long" or "short"
            entry_price: Entry price
            position_size: Position size (lots/units)
            stop_loss: Stop loss price
            take_profit: Take profit price
            balance_before: Account balance before trade
            equity_before: Account equity before trade
            commission: Entry commission
            opened_at: Open timestamp
            
        Returns:
            Trade model
        """
        # Get signal
        signal = self.session.query(Signal).filter_by(signal_uid=signal_uid).first()
        if not signal:
            raise ValueError(f"Signal {signal_uid} not found")
        
        # Get symbol
        symbol = self.session.query(Symbol).filter_by(name=symbol_name).first()
        if not symbol:
            raise ValueError(f"Symbol {symbol_name} not found")
        
        # Generate trade UID
        trade_uid = f"T_{signal_uid}_{int(datetime.now().timestamp())}"
        
        # Create Trade
        trade = Trade(
            trade_uid=trade_uid,
            signal_id=signal.id,
            symbol_id=symbol.id,
            direction=SignalDirection(direction),
            status=TradeStatus.OPEN,
            opened_at=opened_at or datetime.now(),
            entry_price=entry_price,
            position_size=position_size,
            stop_loss=stop_loss,
            take_profit=take_profit,
            commission=commission,
            balance_before=balance_before,
            equity_before=equity_before
        )
        
        self.session.add(trade)
        self.commit()
        
        logger.info(f"✅ Opened Trade: uid={trade_uid}, {direction}, entry={entry_price}")
        return trade
    
    def close_trade(
        self,
        trade_uid: str,
        exit_price: Decimal,
        exit_reason: ExitReason,
        balance_after: Decimal,
        equity_after: Decimal,
        commission_exit: Decimal = Decimal("0"),
        swap: Decimal = Decimal("0"),
        slippage: Decimal = Decimal("0"),
        closed_at: Optional[datetime] = None
    ) -> Trade:
        """
        Close an existing trade and calculate P&L
        
        Args:
            trade_uid: Trade UID
            exit_price: Exit price
            exit_reason: Reason for exit (TP_HIT, SL_HIT, MANUAL, etc.)
            balance_after: Account balance after trade
            equity_after: Account equity after trade
            commission_exit: Exit commission
            swap: Swap/rollover costs
            slippage: Slippage costs
            closed_at: Close timestamp
            
        Returns:
            Updated Trade model with P&L calculated
        """
        trade = self.session.query(Trade).filter_by(trade_uid=trade_uid).first()
        if not trade:
            raise ValueError(f"Trade {trade_uid} not found")
        
        if trade.status != TradeStatus.OPEN:
            raise ValueError(f"Trade {trade_uid} is not open")
        
        # Update trade
        trade.closed_at = closed_at or datetime.now()
        trade.exit_price = exit_price
        trade.exit_reason = exit_reason
        trade.status = TradeStatus.CLOSED
        trade.balance_after = balance_after
        trade.equity_after = equity_after
        
        # Calculate costs
        total_commission = trade.commission + commission_exit
        trade.swap = swap
        trade.slippage = slippage
        trade.total_costs = total_commission + swap + slippage
        
        # Calculate P&L (absolute)
        trade.pnl_absolute = balance_after - trade.balance_before
        
        # Calculate P&L (percent)
        if trade.balance_before > 0:
            trade.pnl_percent = (trade.pnl_absolute / trade.balance_before) * 100
        
        # Calculate holding time
        if trade.closed_at and trade.opened_at:
            holding_seconds = (trade.closed_at - trade.opened_at).total_seconds()
            trade.holding_time_seconds = int(holding_seconds)
            trade.holding_time_minutes = int(holding_seconds / 60)
            trade.holding_time_hours = round(holding_seconds / 3600, 2)
        
        # Calculate risk amount (distance from entry to SL)
        risk_pips = abs(float(trade.entry_price) - float(trade.stop_loss))
        risk_amount = risk_pips * float(trade.position_size)
        
        # Calculate R-multiple
        if risk_amount > 0:
            trade.pnl_r_multiple = float(trade.pnl_absolute) / risk_amount
        
        # Calculate pips
        symbol = self.session.query(Symbol).filter_by(id=trade.symbol_id).first()
        if symbol and symbol.tick_size:
            price_diff = float(exit_price) - float(trade.entry_price)
            if trade.direction == SignalDirection.SHORT:
                price_diff = -price_diff
            trade.pnl_pips = price_diff / float(symbol.tick_size)
        
        self.commit()
        
        logger.info(
            f"✅ Closed Trade: uid={trade_uid}, "
            f"P&L={trade.pnl_absolute} ({trade.pnl_percent:.2f}%), "
            f"R={trade.pnl_r_multiple:.2f}R, "
            f"reason={exit_reason.value}"
        )
        
        return trade
    
    def update_mae_mfe(
        self,
        trade_uid: str,
        current_price: Decimal
    ):
        """
        Update Maximum Adverse Excursion (MAE) and Maximum Favorable Excursion (MFE)
        
        Should be called on every tick while trade is open
        """
        trade = self.session.query(Trade).filter_by(trade_uid=trade_uid).first()
        if not trade or trade.status != TradeStatus.OPEN:
            return
        
        # Calculate excursion in pips
        price_diff = float(current_price) - float(trade.entry_price)
        if trade.direction == SignalDirection.SHORT:
            price_diff = -price_diff
        
        # Update MFE (favorable move)
        if trade.max_favorable_excursion is None or price_diff > float(trade.max_favorable_excursion):
            trade.max_favorable_excursion = Decimal(str(price_diff))
            
            # Calculate MFE in R
            risk_pips = abs(float(trade.entry_price) - float(trade.stop_loss))
            if risk_pips > 0:
                trade.mfe_r = price_diff / risk_pips
        
        # Update MAE (adverse move)
        if trade.max_adverse_excursion is None or price_diff < float(trade.max_adverse_excursion):
            trade.max_adverse_excursion = Decimal(str(price_diff))
            
            # Calculate MAE in R
            risk_pips = abs(float(trade.entry_price) - float(trade.stop_loss))
            if risk_pips > 0:
                trade.mae_r = price_diff / risk_pips
        
        self.commit()
    
    def list_trades(
        self,
        symbol_name: Optional[str] = None,
        status: Optional[TradeStatus] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100
    ) -> List[Trade]:
        """
        List trades with filters
        
        Args:
            symbol_name: Symbol filter
            status: Status filter
            start_date: Start date filter
            end_date: End date filter
            limit: Max results
            
        Returns:
            List of Trade models
        """
        query = self.session.query(Trade).filter(Trade.deleted_at.is_(None))
        
        if symbol_name:
            query = query.join(Symbol).filter(Symbol.name == symbol_name)
        
        if status:
            query = query.filter(Trade.status == status)
        
        if start_date:
            query = query.filter(Trade.opened_at >= start_date)
        
        if end_date:
            query = query.filter(Trade.opened_at <= end_date)
        
        query = query.order_by(desc(Trade.opened_at)).limit(limit)
        
        return query.all()
    
    def get_performance_metrics(
        self,
        symbol_name: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Calculate performance metrics
        
        Returns:
            Dict with win rate, average R, total P&L, etc.
        """
        query = self.session.query(Trade).filter(
            Trade.status == TradeStatus.CLOSED,
            Trade.deleted_at.is_(None)
        )
        
        if symbol_name:
            query = query.join(Symbol).filter(Symbol.name == symbol_name)
        
        if start_date:
            query = query.filter(Trade.opened_at >= start_date)
        
        if end_date:
            query = query.filter(Trade.opened_at <= end_date)
        
        trades = query.all()
        
        if not trades:
            return {
                "total_trades": 0,
                "win_rate": 0,
                "avg_r_multiple": 0,
                "total_pnl": 0,
                "avg_pnl_per_trade": 0,
                "max_drawdown": 0
            }
        
        total_trades = len(trades)
        winners = sum(1 for t in trades if t.pnl_absolute and t.pnl_absolute > 0)
        win_rate = (winners / total_trades * 100) if total_trades > 0 else 0
        
        r_multiples = [float(t.pnl_r_multiple) for t in trades if t.pnl_r_multiple]
        avg_r = sum(r_multiples) / len(r_multiples) if r_multiples else 0
        
        total_pnl = sum(float(t.pnl_absolute) for t in trades if t.pnl_absolute)
        avg_pnl = total_pnl / total_trades if total_trades > 0 else 0
        
        return {
            "total_trades": total_trades,
            "winners": winners,
            "losers": total_trades - winners,
            "win_rate": round(win_rate, 2),
            "avg_r_multiple": round(avg_r, 2),
            "total_pnl": round(total_pnl, 2),
            "avg_pnl_per_trade": round(avg_pnl, 2),
            "best_trade_r": max(r_multiples) if r_multiples else 0,
            "worst_trade_r": min(r_multiples) if r_multiples else 0
        }


# ═══════════════════════════════════════════════════════════
# JOURNALING REPOSITORY
# ═══════════════════════════════════════════════════════════

class JournalingRepository(BaseRepository):
    """Repository for Journaling operations"""
    
    def add_journal_entry(
        self,
        trade_uid: str,
        entry_type: str,  # "pre_trade", "during_trade", "post_trade"
        note: str,
        emotion: Optional[str] = None,
        confidence_level: Optional[int] = None,
        tags: Optional[List[str]] = None,
        screenshots: Optional[Dict[str, str]] = None,
        lessons: Optional[Dict[str, Any]] = None
    ) -> JournalingEntry:
        """
        Add journaling entry for a trade
        
        Args:
            trade_uid: Trade UID
            entry_type: "pre_trade", "during_trade", "post_trade"
            note: Main note text
            emotion: Emotional state (e.g., "confident", "anxious")
            confidence_level: 1-10 scale
            tags: List of tags
            screenshots: Dict with before_url, entry_url, exit_url, after_url
            lessons: Dict with what_went_well, what_went_wrong, lessons_learned, action_items
            
        Returns:
            JournalingEntry model
        """
        # Get trade
        trade = self.session.query(Trade).filter_by(trade_uid=trade_uid).first()
        if not trade:
            raise ValueError(f"Trade {trade_uid} not found")
        
        # Create entry
        entry = JournalingEntry(
            trade_id=trade.id,
            entry_type=entry_type,
            note=note,
            emotion=emotion,
            confidence_level=confidence_level,
            tags=tags or [],
            **({k: v for k, v in screenshots.items() if v} if screenshots else {}),
            **({k: v for k, v in lessons.items() if v} if lessons else {})
        )
        
        self.session.add(entry)
        self.commit()
        
        logger.info(f"✅ Added Journal Entry: trade={trade_uid}, type={entry_type}")
        return entry
    
    def get_journal_entries_for_trade(self, trade_uid: str) -> List[JournalingEntry]:
        """Get all journal entries for a trade"""
        trade = self.session.query(Trade).filter_by(trade_uid=trade_uid).first()
        if not trade:
            raise ValueError(f"Trade {trade_uid} not found")
        
        return self.session.query(JournalingEntry).filter_by(
            trade_id=trade.id,
            deleted_at=None
        ).order_by(asc(JournalingEntry.created_at)).all()


# ═══════════════════════════════════════════════════════════
# ML FEATURE REPOSITORY
# ═══════════════════════════════════════════════════════════

class MLFeatureRepository(BaseRepository):
    """Repository for ML Feature Store operations"""
    
    def save_feature_snapshot(
        self,
        symbol_name: str,
        timeframe_name: str,
        snapshot_type: str,
        features: Dict[str, Any],
        label_name: Optional[str] = None,
        label_value: Optional[float] = None,
        label_categorical: Optional[str] = None,
        horizon_seconds: Optional[int] = None,
        horizon_candles: Optional[int] = None,
        dataset_version: str = "v1",
        split: str = "train",
        ob_id: Optional[int] = None,
        signal_uid: Optional[str] = None,
        trade_uid: Optional[str] = None
    ) -> MLFeatureSnapshot:
        """
        Save ML feature snapshot
        
        Args:
            symbol_name: Symbol name
            timeframe_name: Timeframe
            snapshot_type: Type of snapshot (ob_creation, signal_generation, trade_entry, trade_exit)
            features: Dict of features
            label_name: Label name (e.g., "future_return_5m")
            label_value: Numeric label value
            label_categorical: Categorical label (e.g., "win", "loss")
            horizon_seconds: Horizon in seconds for label
            horizon_candles: Horizon in candles for label
            dataset_version: Dataset version string
            split: train/val/test split
            ob_id: Associated OrderBlock ID
            signal_uid: Associated Signal UID
            trade_uid: Associated Trade UID
            
        Returns:
            MLFeatureSnapshot model
        """
        # Get references
        symbol = self.session.query(Symbol).filter_by(name=symbol_name).first()
        timeframe = self.session.query(Timeframe).filter_by(name=timeframe_name).first()
        
        if not symbol or not timeframe:
            raise ValueError("Symbol or timeframe not found")
        
        # Get signal/trade if provided
        signal_id = None
        if signal_uid:
            signal = self.session.query(Signal).filter_by(signal_uid=signal_uid).first()
            if signal:
                signal_id = signal.id
        
        trade_id = None
        if trade_uid:
            trade = self.session.query(Trade).filter_by(trade_uid=trade_uid).first()
            if trade:
                trade_id = trade.id
        
        # Create snapshot
        snapshot = MLFeatureSnapshot(
            symbol_id=symbol.id,
            timeframe_id=timeframe.id,
            order_block_id=ob_id,
            signal_id=signal_id,
            trade_id=trade_id,
            snapshot_type=snapshot_type,
            features=features,
            feature_count=len(features),
            label_name=label_name,
            label_value=label_value,
            label_categorical=label_categorical,
            horizon_seconds=horizon_seconds,
            horizon_candles=horizon_candles,
            dataset_version=dataset_version,
            split=split
        )
        
        self.session.add(snapshot)
        self.commit()
        
        logger.info(
            f"✅ Saved ML Snapshot: type={snapshot_type}, "
            f"features={len(features)}, label={label_name}"
        )
        
        return snapshot
    
    def export_ml_dataset(
        self,
        dataset_version: str = "v1",
        split: Optional[str] = None,
        label_name: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> pd.DataFrame:
        """
        Export ML dataset as pandas DataFrame
        
        Args:
            dataset_version: Dataset version filter
            split: Split filter (train/val/test)
            label_name: Label name filter
            start_date: Start date filter
            end_date: End date filter
            
        Returns:
            DataFrame with flattened features and labels
        """
        query = self.session.query(MLFeatureSnapshot).filter(
            MLFeatureSnapshot.dataset_version == dataset_version,
            MLFeatureSnapshot.deleted_at.is_(None)
        )
        
        if split:
            query = query.filter(MLFeatureSnapshot.split == split)
        
        if label_name:
            query = query.filter(MLFeatureSnapshot.label_name == label_name)
        
        if start_date:
            query = query.filter(MLFeatureSnapshot.snapshot_time >= start_date)
        
        if end_date:
            query = query.filter(MLFeatureSnapshot.snapshot_time <= end_date)
        
        snapshots = query.all()
        
        if not snapshots:
            return pd.DataFrame()
        
        # Flatten features into columns
        rows = []
        for snap in snapshots:
            row = {
                "id": snap.id,
                "snapshot_time": snap.snapshot_time,
                "snapshot_type": snap.snapshot_type,
                "split": snap.split,
                "label_name": snap.label_name,
                "label_value": float(snap.label_value) if snap.label_value else None,
                "label_categorical": snap.label_categorical,
                **snap.features  # Flatten JSONB features
            }
            rows.append(row)
        
        df = pd.DataFrame(rows)
        
        logger.info(
            f"✅ Exported ML Dataset: version={dataset_version}, "
            f"rows={len(df)}, features={len(df.columns)}"
        )
        
        return df


# ═══════════════════════════════════════════════════════════
# SESSION FACTORY
# ═══════════════════════════════════════════════════════════

class RepositoryFactory:
    """Factory for creating repository instances with shared session"""
    
    def __init__(self, engine):
        self.engine = engine
        self.session_maker = sessionmaker(bind=engine)
    
    def create_session(self) -> Session:
        """Create new database session"""
        return self.session_maker()
    
    def get_repositories(self, session: Optional[Session] = None):
        """
        Get all repositories with shared session
        
        Returns:
            Tuple of (OrderBlockRepo, SignalRepo, TradeRepo, JournalingRepo, MLRepo, Session)
        """
        if session is None:
            session = self.create_session()
        
        from novax.storage.repositories import OrderBlockRepository, SignalRepository
        
        ob_repo = OrderBlockRepository(session)
        signal_repo = SignalRepository(session)
        trade_repo = TradeRepository(session)
        journal_repo = JournalingRepository(session)
        ml_repo = MLFeatureRepository(session)
        
        return ob_repo, signal_repo, trade_repo, journal_repo, ml_repo, session
