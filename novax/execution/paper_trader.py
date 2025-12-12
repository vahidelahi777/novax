"""
Paper Trader - Simulated Trade Execution

Polls pending signals from database and simulates trade execution
by checking if entry/SL/TP levels are hit using subsequent candles.

NO BROKER CONNECTION - Pure simulation based on market_data table.
"""

import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict
from decimal import Decimal
from sqlalchemy import create_engine, and_
from sqlalchemy.orm import Session, sessionmaker

from novax.config.settings import DatabaseConfig
from novax.config.strategy_config import StrategyWorkerConfig
from novax.storage.candle_queries import query_candles_raw
from novax.storage.repositories_extended import TradeRepository
from novax.storage.models_extended import Signal, Trade, SignalStatus, TradeStatus, ExitReason
from novax.storage.models import SignalDirection

logger = logging.getLogger(__name__)


class PaperTrader:
    """
    Paper Trading Engine
    
    Monitors pending signals and simulates trade execution:
    1. Poll DB for pending signals
    2. Check if entry price touched in subsequent candles
    3. Open trade when entry triggered
    4. Monitor SL/TP levels
    5. Close trade and persist results
    """
    
    def __init__(
        self,
        db_config: DatabaseConfig,
        strategy_config: StrategyWorkerConfig
    ):
        """
        Initialize Paper Trader
        
        Args:
            db_config: Database configuration
            strategy_config: Strategy configuration
        """
        self.db_config = db_config
        self.config = strategy_config
        
        # Initialize database
        db_url = f"postgresql://{db_config.user}:{db_config.password}@{db_config.host}:{db_config.port}/{db_config.database}"
        self.engine = create_engine(db_url, pool_size=5, max_overflow=10)
        self.SessionLocal = sessionmaker(bind=self.engine)
        
        # Paper trading state
        self.balance = Decimal(str(strategy_config.paper_initial_balance))
        self.equity = self.balance
        
        logger.info(f"✅ PaperTrader initialized | Balance: ${self.balance:.2f}")
    
    def run_cycle(self) -> Dict:
        """
        Run one paper trading cycle
        
        Returns:
            Dict with cycle results
        """
        logger.info(f"\n{'='*60}")
        logger.info(f"📈 PAPER TRADER CYCLE START")
        logger.info(f"{'='*60}")
        
        session = self.SessionLocal()
        results = {
            "timestamp": datetime.now(),
            "pending_signals": 0,
            "trades_opened": 0,
            "trades_closed": 0,
            "open_trades": 0,
            "balance": float(self.balance),
            "equity": float(self.equity)
        }
        
        try:
            # Step 1: Get pending signals
            logger.info("\n🔍 Step 1: Checking pending signals...")
            pending_signals = self._get_pending_signals(session)
            results["pending_signals"] = len(pending_signals)
            logger.info(f"   Found {len(pending_signals)} pending signals")
            
            # Step 2: Check if signals should be triggered
            for signal in pending_signals:
                triggered = self._check_signal_trigger(session, signal)
                if triggered:
                    # Open trade
                    trade = self._open_trade(session, signal)
                    if trade:
                        results["trades_opened"] += 1
                        logger.info(f"   ✅ Opened trade: {trade.trade_uid}")
            
            # Step 3: Monitor open trades
            logger.info("\n📊 Step 2: Monitoring open trades...")
            open_trades = self._get_open_trades(session)
            results["open_trades"] = len(open_trades)
            logger.info(f"   Monitoring {len(open_trades)} open trades")
            
            for trade in open_trades:
                closed = self._check_trade_exit(session, trade)
                if closed:
                    results["trades_closed"] += 1
                    logger.info(f"   ✅ Closed trade: {trade.trade_uid}")
            
            session.commit()
            
            # Update equity
            self._update_equity(session)
            results["balance"] = float(self.balance)
            results["equity"] = float(self.equity)
            
        except Exception as e:
            logger.error(f"❌ Paper trader cycle error: {e}", exc_info=True)
            session.rollback()
        finally:
            session.close()
        
        logger.info(f"\n{'='*60}")
        logger.info(f"✅ CYCLE COMPLETE")
        logger.info(f"   Trades Opened: {results['trades_opened']}")
        logger.info(f"   Trades Closed: {results['trades_closed']}")
        logger.info(f"   Balance: ${results['balance']:.2f}")
        logger.info(f"   Equity: ${results['equity']:.2f}")
        logger.info(f"{'='*60}\n")
        
        return results
    
    def _get_pending_signals(self, session: Session) -> List[Signal]:
        """Get all pending signals"""
        return session.query(Signal).filter(
            Signal.status == SignalStatus.PENDING,
            Signal.deleted_at.is_(None)
        ).all()
    
    def _get_open_trades(self, session: Session) -> List[Trade]:
        """Get all open trades"""
        return session.query(Trade).filter(
            Trade.status == TradeStatus.OPEN
        ).all()
    
    def _check_signal_trigger(self, session: Session, signal: Signal) -> bool:
        """
        Check if signal entry price has been touched
        
        Args:
            session: Database session
            signal: Signal model
            
        Returns:
            True if entry triggered
        """
        try:
            # Get candles after signal creation
            symbol = signal.symbol.name
            timeframe = signal.timeframe.name
            
            # Query candles after signal time
            candles = query_candles_raw(
                session,
                symbol,
                timeframe,
                start_time=signal.created_at,
                end_time=datetime.now(),
                limit=100
            )
            
            if candles.empty:
                return False
            
            entry_price = float(signal.planned_entry_price)
            
            # Check if price touched entry
            for idx, row in candles.iterrows():
                if signal.direction == SignalDirection.BUY:
                    # For buy, check if low touched or went below entry
                    if row['low'] <= entry_price:
                        signal.triggered_at = idx
                        signal.actual_entry_price = Decimal(str(entry_price))
                        signal.status = SignalStatus.TRIGGERED
                        session.commit()
                        logger.info(f"   🎯 Signal {signal.signal_uid} triggered at {entry_price}")
                        return True
                else:  # SELL
                    # For sell, check if high touched or went above entry
                    if row['high'] >= entry_price:
                        signal.triggered_at = idx
                        signal.actual_entry_price = Decimal(str(entry_price))
                        signal.status = SignalStatus.TRIGGERED
                        session.commit()
                        logger.info(f"   🎯 Signal {signal.signal_uid} triggered at {entry_price}")
                        return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error checking signal trigger: {e}")
            return False
    
    def _open_trade(self, session: Session, signal: Signal) -> Optional[Trade]:
        """
        Open a paper trade from triggered signal
        
        Args:
            session: Database session
            signal: Triggered signal
            
        Returns:
            Trade model or None
        """
        try:
            # Calculate position size based on risk
            risk_amount = self.balance * Decimal(str(self.config.paper_risk_per_trade_percent / 100))
            
            # Calculate position size
            entry_price = Decimal(str(signal.actual_entry_price or signal.planned_entry_price))
            stop_loss = Decimal(str(signal.planned_stop_loss))
            take_profit = Decimal(str(signal.planned_take_profit or signal.planned_tp1))
            
            risk_pips = abs(entry_price - stop_loss)
            position_size = risk_amount / risk_pips if risk_pips > 0 else Decimal("0.01")
            
            # Limit position size
            position_size = min(position_size, Decimal("10.0"))
            
            # Open trade via repository
            trade_repo = TradeRepository(session)
            trade = trade_repo.open_trade(
                signal_uid=signal.signal_uid,
                symbol_name=signal.symbol.name,
                direction=signal.direction.value,
                entry_price=entry_price,
                position_size=position_size,
                stop_loss=stop_loss,
                take_profit=take_profit,
                balance_before=self.balance,
                equity_before=self.equity,
                commission=Decimal("0"),
                opened_at=signal.triggered_at or datetime.now()
            )
            
            session.commit()
            logger.info(
                f"   ✅ Trade opened: {trade.trade_uid} | "
                f"{signal.direction.value} {position_size} @ {entry_price}"
            )
            
            return trade
            
        except Exception as e:
            logger.error(f"Error opening trade: {e}", exc_info=True)
            session.rollback()
            return None
    
    def _check_trade_exit(self, session: Session, trade: Trade) -> bool:
        """
        Check if trade should be closed (SL or TP hit)
        
        Args:
            session: Database session
            trade: Open trade
            
        Returns:
            True if trade was closed
        """
        try:
            # Get candles after trade open
            symbol = trade.symbol.name
            
            # Use 1m timeframe for precise exit detection
            candles = query_candles_raw(
                session,
                symbol,
                "1m",
                start_time=trade.opened_at,
                end_time=datetime.now(),
                limit=1000
            )
            
            if candles.empty:
                return False
            
            entry = float(trade.entry_price)
            sl = float(trade.stop_loss)
            tp = float(trade.take_profit)
            
            # Check each candle
            for idx, row in candles.iterrows():
                # Check SL hit
                if trade.direction == SignalDirection.BUY:
                    # Buy trade: SL below entry, TP above
                    if row['low'] <= sl:
                        # Stop loss hit
                        self._close_trade(
                            session, trade, sl, ExitReason.STOP_LOSS, idx
                        )
                        return True
                    elif row['high'] >= tp:
                        # Take profit hit
                        self._close_trade(
                            session, trade, tp, ExitReason.TAKE_PROFIT, idx
                        )
                        return True
                else:  # SELL
                    # Sell trade: SL above entry, TP below
                    if row['high'] >= sl:
                        # Stop loss hit
                        self._close_trade(
                            session, trade, sl, ExitReason.STOP_LOSS, idx
                        )
                        return True
                    elif row['low'] <= tp:
                        # Take profit hit
                        self._close_trade(
                            session, trade, tp, ExitReason.TAKE_PROFIT, idx
                        )
                        return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error checking trade exit: {e}")
            return False
    
    def _close_trade(
        self,
        session: Session,
        trade: Trade,
        exit_price: float,
        exit_reason: ExitReason,
        exit_time: datetime
    ):
        """
        Close trade and calculate P&L
        
        Args:
            session: Database session
            trade: Trade to close
            exit_price: Exit price
            exit_reason: Reason for exit
            exit_time: Exit timestamp
        """
        try:
            trade_repo = TradeRepository(session)
            
            # Calculate P&L
            entry = float(trade.entry_price)
            position_size = float(trade.position_size)
            
            if trade.direction == SignalDirection.BUY:
                pnl = (exit_price - entry) * position_size
            else:
                pnl = (entry - exit_price) * position_size
            
            # Update balance
            self.balance += Decimal(str(pnl))
            
            # Close trade
            trade_repo.close_trade(
                trade_id=trade.id,
                exit_price=Decimal(str(exit_price)),
                exit_reason=exit_reason.value,
                balance_after=self.balance,
                equity_after=self.balance,
                closed_at=exit_time
            )
            
            session.commit()
            
            logger.info(
                f"   ✅ Trade closed: {trade.trade_uid} | "
                f"Exit: {exit_price:.2f} | P&L: ${pnl:.2f} | "
                f"Reason: {exit_reason.value}"
            )
            
        except Exception as e:
            logger.error(f"Error closing trade: {e}", exc_info=True)
            session.rollback()
    
    def _update_equity(self, session: Session):
        """Update equity based on open trades"""
        try:
            open_trades = self._get_open_trades(session)
            floating_pnl = Decimal("0")
            
            for trade in open_trades:
                # Get current price
                candles = query_candles_raw(
                    session,
                    trade.symbol.name,
                    "1m",
                    limit=1
                )
                
                if not candles.empty:
                    current_price = float(candles.iloc[-1]['close'])
                    entry = float(trade.entry_price)
                    position_size = float(trade.position_size)
                    
                    if trade.direction == SignalDirection.BUY:
                        pnl = (current_price - entry) * position_size
                    else:
                        pnl = (entry - current_price) * position_size
                    
                    floating_pnl += Decimal(str(pnl))
            
            self.equity = self.balance + floating_pnl
            
        except Exception as e:
            logger.error(f"Error updating equity: {e}")
