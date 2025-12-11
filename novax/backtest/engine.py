"""
Backtesting Engine
Simulates strategy on historical data
"""

from typing import List, Dict, Optional, Callable
import pandas as pd
from datetime import datetime, timedelta
from dataclasses import dataclass
import uuid

from ...core.types import (
    Trade, TradeStatus, SignalSide, TradingSignal, Timeframe
)
from ...core.signals import SMCSignalGenerator
from ...core.risk import RiskManager, AccountInfo, RiskLimits
from .metrics import MetricsCalculator, PerformanceMetrics


@dataclass
class BacktestConfig:
    """Backtesting configuration"""
    starting_balance: float = 10000.0
    commission_per_lot: float = 7.0  # Round-trip commission
    slippage_pips: float = 1.0  # Slippage on entry/exit
    spread_pips: float = 2.0  # Bid-ask spread
    leverage: float = 100.0
    risk_per_trade: float = 1.0  # % of account
    
    # Execution
    use_realistic_fills: bool = True  # Fill at high/low instead of exact price
    allow_partial_fills: bool = False
    
    # Data
    warmup_candles: int = 200  # Candles before starting backtest
    

class Backtester:
    """
    Historical backtesting engine
    
    Features:
    - Realistic fill simulation
    - Commission and slippage
    - Multi-timeframe support
    - Trade management (BE, trailing stops)
    - Comprehensive performance reporting
    """
    
    def __init__(
        self,
        signal_generator: SMCSignalGenerator,
        config: BacktestConfig
    ):
        """
        Args:
            signal_generator: Signal generator to test
            config: Backtesting configuration
        """
        self.signal_generator = signal_generator
        self.config = config
        
        # Initialize risk manager
        account = AccountInfo(
            balance=config.starting_balance,
            leverage=config.leverage
        )
        risk_limits = RiskLimits(
            max_risk_per_trade=config.risk_per_trade,
            max_daily_risk=config.risk_per_trade * 3,
            max_concurrent_trades=3
        )
        self.risk_manager = RiskManager(account, risk_limits)
        
        # Track state
        self.trades: List[Trade] = []
        self.signals_generated: List[TradingSignal] = []
        self.current_balance = config.starting_balance
        self.equity_curve: List[tuple[datetime, float]] = []
        
    def run(
        self,
        htf_data: pd.DataFrame,
        ltf_data: pd.DataFrame,
        htf_timeframe: Timeframe = Timeframe.H1,
        ltf_timeframe: Timeframe = Timeframe.M5,
        symbol: str = "XAU/USD",
        pip_value: float = 10.0,
        contract_size: float = 100000.0
    ) -> PerformanceMetrics:
        """
        Run backtest on historical data
        
        Args:
            htf_data: Higher timeframe OHLCV data
            ltf_data: Lower timeframe OHLCV data
            htf_timeframe: HTF timeframe
            ltf_timeframe: LTF timeframe
            symbol: Trading symbol
            pip_value: Value per pip for 1 lot
            contract_size: Size of 1 standard lot
            
        Returns:
            PerformanceMetrics with backtest results
        """
        
        print(f"\n{'='*60}")
        print(f"🔬 Starting Backtest: {symbol}")
        print(f"{'='*60}")
        print(f"Period: {htf_data['timestamp'].iloc[0]} to {htf_data['timestamp'].iloc[-1]}")
        print(f"HTF Candles: {len(htf_data)} ({htf_timeframe.value})")
        print(f"LTF Candles: {len(ltf_data)} ({ltf_timeframe.value})")
        print(f"Starting Balance: ${self.config.starting_balance:,.2f}")
        print(f"Risk per Trade: {self.config.risk_per_trade}%")
        
        # Ensure data is sorted by timestamp
        htf_data = htf_data.sort_values('timestamp').reset_index(drop=True)
        ltf_data = ltf_data.sort_values('timestamp').reset_index(drop=True)
        
        # Start from warmup period
        start_idx = self.config.warmup_candles
        
        print(f"\n📊 Processing {len(ltf_data) - start_idx} LTF candles...")
        
        # Iterate through LTF candles
        for i in range(start_idx, len(ltf_data)):
            current_ltf_candle = ltf_data.iloc[i]
            current_time = current_ltf_candle['timestamp']
            current_price = float(current_ltf_candle['close'])
            
            # Get HTF data up to current time
            htf_current = htf_data[htf_data['timestamp'] <= current_time].copy()
            ltf_current = ltf_data.iloc[:i+1].copy()
            
            if len(htf_current) < 50 or len(ltf_current) < 50:
                continue
                
            # Update equity curve
            equity = self.current_balance
            for trade in self.risk_manager.active_trades:
                # Mark to market
                if trade.side == SignalSide.BUY:
                    unrealized_pnl = (current_price - trade.entry_price) * trade.position_size
                else:
                    unrealized_pnl = (trade.entry_price - current_price) * trade.position_size
                equity += unrealized_pnl
                
            self.equity_curve.append((current_time, equity))
            
            # Check active trades for exits
            self._check_trade_exits(current_ltf_candle)
            
            # Update stops (break-even, trailing)
            self._update_trade_stops(current_price)
            
            # Generate new signals (every N candles to reduce computation)
            if i % 5 == 0:  # Check every 5 LTF candles
                signals = self.signal_generator.generate_signals(
                    htf_data=htf_current.tail(300),  # Last 300 candles
                    ltf_data=ltf_current.tail(200),  # Last 200 candles
                    htf_timeframe=htf_timeframe,
                    ltf_timeframe=ltf_timeframe,
                    current_price=current_price
                )
                
                # Process signals
                for signal in signals:
                    self._process_signal(
                        signal, current_time, current_price,
                        pip_value, contract_size, symbol
                    )
                    
        # Close any remaining open trades
        self._close_all_trades(float(ltf_data.iloc[-1]['close']), "Backtest End")
        
        # Calculate metrics
        metrics = MetricsCalculator.calculate_metrics(
            self.trades,
            self.config.starting_balance
        )
        
        # Print summary
        self._print_summary(metrics)
        
        return metrics
        
    def _process_signal(
        self,
        signal: TradingSignal,
        current_time: datetime,
        current_price: float,
        pip_value: float,
        contract_size: float,
        symbol: str
    ) -> None:
        """Process a trading signal"""
        
        # Check if we already have a similar signal
        for existing_signal in self.signals_generated[-10:]:  # Check last 10 signals
            if (existing_signal.side == signal.side and 
                abs(existing_signal.entry_price - signal.entry_price) < 1.0):
                return  # Skip duplicate
                
        self.signals_generated.append(signal)
        
        # Calculate position size
        position_size = self.risk_manager.calculate_position_for_signal(
            signal,
            risk_percent=self.config.risk_per_trade,
            pip_value=pip_value,
            contract_size=contract_size
        )
        
        # Validate trade
        is_valid, reason = self.risk_manager.validate_new_trade(signal, position_size)
        
        if not is_valid:
            return
            
        # Apply slippage
        if signal.side == SignalSide.BUY:
            entry_price = signal.entry_price + (self.config.slippage_pips / 10000)
        else:
            entry_price = signal.entry_price - (self.config.slippage_pips / 10000)
            
        # Create trade
        trade = Trade(
            trade_id=str(uuid.uuid4()),
            signal_id=signal.signal_id,
            symbol=symbol,
            side=signal.side,
            entry_price=entry_price,
            stop_loss=signal.stop_loss,
            take_profits=signal.take_profits,
            position_size=position_size.lots,
            risk_amount=position_size.risk_amount,
            entry_time=current_time,
            status=TradeStatus.OPEN
        )
        
        # Apply commission
        commission = self.config.commission_per_lot * position_size.lots
        self.current_balance -= commission
        
        # Register trade
        self.risk_manager.register_trade(trade)
        self.trades.append(trade)
        
    def _check_trade_exits(self, candle: pd.Series) -> None:
        """Check if any active trades should be exited"""
        
        high = float(candle['high'])
        low = float(candle['low'])
        close = float(candle['close'])
        
        for trade in list(self.risk_manager.active_trades):
            
            # Check stop loss
            if trade.side == SignalSide.BUY:
                if low <= trade.stop_loss:
                    # Hit stop loss
                    exit_price = trade.stop_loss - (self.config.slippage_pips / 10000)
                    self._exit_trade(trade, exit_price, "Stop Loss")
                    continue
                    
                # Check take profits
                for i, tp in enumerate(trade.take_profits, 1):
                    if high >= tp:
                        # Hit TP
                        exit_price = tp - (self.config.slippage_pips / 10000)
                        
                        if i == 1:
                            # Partial close at TP1
                            trade = self.risk_manager.partial_close_at_tp(trade, i, close_percent=50.0)
                        elif i == 2:
                            # Partial close at TP2
                            trade = self.risk_manager.partial_close_at_tp(trade, i, close_percent=30.0)
                        else:
                            # Full close at TP3
                            self._exit_trade(trade, exit_price, f"TP{i}")
                        break
                        
            else:  # SELL
                if high >= trade.stop_loss:
                    # Hit stop loss
                    exit_price = trade.stop_loss + (self.config.slippage_pips / 10000)
                    self._exit_trade(trade, exit_price, "Stop Loss")
                    continue
                    
                # Check take profits
                for i, tp in enumerate(trade.take_profits, 1):
                    if low <= tp:
                        # Hit TP
                        exit_price = tp + (self.config.slippage_pips / 10000)
                        
                        if i == 1:
                            trade = self.risk_manager.partial_close_at_tp(trade, i, close_percent=50.0)
                        elif i == 2:
                            trade = self.risk_manager.partial_close_at_tp(trade, i, close_percent=30.0)
                        else:
                            self._exit_trade(trade, exit_price, f"TP{i}")
                        break
                        
    def _update_trade_stops(self, current_price: float) -> None:
        """Update stop losses for active trades"""
        
        for trade in self.risk_manager.active_trades:
            self.risk_manager.update_trade_stops(
                trade,
                current_price,
                enable_break_even=True,
                enable_trailing=True,
                be_activation_rr=1.0,
                trailing_activation_rr=2.0,
                trailing_distance_pips=20.0
            )
            
    def _exit_trade(self, trade: Trade, exit_price: float, reason: str) -> None:
        """Exit a trade"""
        
        # Calculate P&L
        if trade.side == SignalSide.BUY:
            pnl = (exit_price - trade.entry_price) * trade.position_size
        else:
            pnl = (trade.entry_price - exit_price) * trade.position_size
            
        # Apply commission
        commission = self.config.commission_per_lot * trade.position_size
        pnl -= commission
        
        # Convert pips to dollars (multiply by contract size)
        pnl = pnl * 100000  # Standard forex lot
        
        # Update balance
        self.current_balance += pnl
        self.risk_manager.account.balance = self.current_balance
        
        # Close trade
        trade = self.risk_manager.close_trade(trade, exit_price, reason)
        trade.realized_pnl = pnl
        
    def _close_all_trades(self, price: float, reason: str) -> None:
        """Close all active trades"""
        
        for trade in list(self.risk_manager.active_trades):
            self._exit_trade(trade, price, reason)
            
    def _print_summary(self, metrics: PerformanceMetrics) -> None:
        """Print backtest summary"""
        
        print(f"\n{'='*60}")
        print(f"📊 Backtest Results")
        print(f"{'='*60}")
        
        print(f"\n💰 P&L:")
        print(f"   Starting Balance: ${metrics.starting_balance:,.2f}")
        print(f"   Ending Balance:   ${metrics.ending_balance:,.2f}")
        print(f"   Total P&L:        ${metrics.total_pnl:,.2f} ({metrics.total_pnl_percent:+.2f}%)")
        print(f"   Peak Balance:     ${metrics.peak_balance:,.2f}")
        
        print(f"\n📈 Trade Statistics:")
        print(f"   Total Trades:     {metrics.total_trades}")
        print(f"   Winning Trades:   {metrics.winning_trades} ({metrics.win_rate:.1f}%)")
        print(f"   Losing Trades:    {metrics.losing_trades} ({metrics.loss_rate:.1f}%)")
        print(f"   Average Win:      ${metrics.avg_win:,.2f}")
        print(f"   Average Loss:     ${metrics.avg_loss:,.2f}")
        print(f"   Largest Win:      ${metrics.largest_win:,.2f}")
        print(f"   Largest Loss:     ${metrics.largest_loss:,.2f}")
        
        print(f"\n🎯 Performance Metrics:")
        print(f"   Profit Factor:    {metrics.profit_factor:.2f}")
        print(f"   Expectancy:       ${metrics.expectancy:.2f}")
        print(f"   Sharpe Ratio:     {metrics.sharpe_ratio:.2f}")
        print(f"   Sortino Ratio:    {metrics.sortino_ratio:.2f}")
        
        print(f"\n📉 Risk Metrics:")
        print(f"   Max Drawdown:     ${metrics.max_drawdown:,.2f} ({metrics.max_drawdown_percent:.2f}%)")
        print(f"   Max DD Duration:  {metrics.max_drawdown_duration_days} trades")
        print(f"   Win Streak:       {metrics.longest_winning_streak}")
        print(f"   Loss Streak:      {metrics.longest_losing_streak}")
        
        print(f"\n⏱️  Timing:")
        print(f"   Avg Trade Duration: {metrics.avg_trade_duration_hours:.1f} hours")
        print(f"   Time in Market:     {metrics.total_time_in_market_hours:.1f} hours")
        
        print(f"\n{'='*60}\n")
