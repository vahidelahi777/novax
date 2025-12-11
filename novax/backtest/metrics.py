"""
Performance Metrics Calculator
Calculates comprehensive trading performance statistics
"""

from typing import List, Dict, Optional
from dataclasses import dataclass, field
from datetime import datetime
import math

from ...core.types import Trade, TradeStatus, SignalSide


@dataclass
class TradeMetrics:
    """Metrics for individual trade"""
    trade_id: str
    symbol: str
    side: str
    entry_price: float
    exit_price: float
    entry_time: datetime
    exit_time: datetime
    pnl: float
    pnl_percent: float
    risk_reward: float
    duration_hours: float
    max_adverse_excursion: float = 0.0  # MAE
    max_favorable_excursion: float = 0.0  # MFE
    

@dataclass
class PerformanceMetrics:
    """Comprehensive performance statistics"""
    
    # Basic Metrics
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    break_even_trades: int = 0
    
    # Win Rate
    win_rate: float = 0.0
    loss_rate: float = 0.0
    
    # P&L Metrics
    total_pnl: float = 0.0
    total_pnl_percent: float = 0.0
    gross_profit: float = 0.0
    gross_loss: float = 0.0
    
    # Average Metrics
    avg_win: float = 0.0
    avg_loss: float = 0.0
    avg_trade: float = 0.0
    avg_win_percent: float = 0.0
    avg_loss_percent: float = 0.0
    
    # Best/Worst
    largest_win: float = 0.0
    largest_loss: float = 0.0
    longest_winning_streak: int = 0
    longest_losing_streak: int = 0
    
    # Risk Metrics
    profit_factor: float = 0.0  # Gross Profit / Gross Loss
    avg_risk_reward: float = 0.0
    expectancy: float = 0.0  # Average $ per trade
    expectancy_percent: float = 0.0
    
    # Drawdown
    max_drawdown: float = 0.0
    max_drawdown_percent: float = 0.0
    max_drawdown_duration_days: int = 0
    
    # Sharpe & Other
    sharpe_ratio: float = 0.0
    sortino_ratio: float = 0.0
    calmar_ratio: float = 0.0
    
    # Timing
    avg_trade_duration_hours: float = 0.0
    total_time_in_market_hours: float = 0.0
    
    # Equity Curve
    starting_balance: float = 0.0
    ending_balance: float = 0.0
    peak_balance: float = 0.0
    
    # Trade Details
    long_trades: int = 0
    short_trades: int = 0
    long_win_rate: float = 0.0
    short_win_rate: float = 0.0
    
    # Additional
    metadata: Dict = field(default_factory=dict)
    

class MetricsCalculator:
    """Calculate comprehensive performance metrics from trade history"""
    
    @staticmethod
    def calculate_metrics(
        trades: List[Trade],
        starting_balance: float,
        risk_free_rate: float = 0.02  # Annual risk-free rate
    ) -> PerformanceMetrics:
        """
        Calculate all performance metrics from trade list
        
        Args:
            trades: List of completed trades
            starting_balance: Starting account balance
            risk_free_rate: Annual risk-free rate for Sharpe calculation
            
        Returns:
            PerformanceMetrics with all statistics
        """
        
        metrics = PerformanceMetrics(starting_balance=starting_balance)
        
        if not trades:
            return metrics
            
        # Filter closed trades only
        closed_trades = [t for t in trades if t.status == TradeStatus.CLOSED and t.realized_pnl is not None]
        
        if not closed_trades:
            return metrics
            
        # Basic counts
        metrics.total_trades = len(closed_trades)
        metrics.winning_trades = sum(1 for t in closed_trades if t.realized_pnl > 0)
        metrics.losing_trades = sum(1 for t in closed_trades if t.realized_pnl < 0)
        metrics.break_even_trades = sum(1 for t in closed_trades if t.realized_pnl == 0)
        
        # Win rates
        if metrics.total_trades > 0:
            metrics.win_rate = (metrics.winning_trades / metrics.total_trades) * 100
            metrics.loss_rate = (metrics.losing_trades / metrics.total_trades) * 100
            
        # P&L
        metrics.total_pnl = sum(t.realized_pnl for t in closed_trades)
        metrics.gross_profit = sum(t.realized_pnl for t in closed_trades if t.realized_pnl > 0)
        metrics.gross_loss = abs(sum(t.realized_pnl for t in closed_trades if t.realized_pnl < 0))
        
        # Calculate ending balance
        metrics.ending_balance = starting_balance + metrics.total_pnl
        metrics.total_pnl_percent = (metrics.total_pnl / starting_balance) * 100
        
        # Average metrics
        if metrics.winning_trades > 0:
            metrics.avg_win = metrics.gross_profit / metrics.winning_trades
            
        if metrics.losing_trades > 0:
            metrics.avg_loss = metrics.gross_loss / metrics.losing_trades
            
        metrics.avg_trade = metrics.total_pnl / metrics.total_trades
        
        # Best/Worst
        pnls = [t.realized_pnl for t in closed_trades]
        metrics.largest_win = max(pnls) if pnls else 0.0
        metrics.largest_loss = min(pnls) if pnls else 0.0
        
        # Streaks
        metrics.longest_winning_streak, metrics.longest_losing_streak = MetricsCalculator._calculate_streaks(closed_trades)
        
        # Risk metrics
        if metrics.gross_loss > 0:
            metrics.profit_factor = metrics.gross_profit / metrics.gross_loss
        else:
            metrics.profit_factor = float('inf') if metrics.gross_profit > 0 else 0.0
            
        # Expectancy
        metrics.expectancy = metrics.avg_trade
        metrics.expectancy_percent = (metrics.expectancy / starting_balance) * 100
        
        # Drawdown
        metrics.max_drawdown, metrics.max_drawdown_percent, metrics.max_drawdown_duration_days, metrics.peak_balance = \
            MetricsCalculator._calculate_drawdown(closed_trades, starting_balance)
            
        # Sharpe ratio
        returns = [t.realized_pnl / starting_balance for t in closed_trades]
        metrics.sharpe_ratio = MetricsCalculator._calculate_sharpe(returns, risk_free_rate)
        
        # Sortino ratio (like Sharpe but only considers downside volatility)
        metrics.sortino_ratio = MetricsCalculator._calculate_sortino(returns, risk_free_rate)
        
        # Calmar ratio (return / max drawdown)
        if metrics.max_drawdown_percent > 0:
            metrics.calmar_ratio = metrics.total_pnl_percent / metrics.max_drawdown_percent
            
        # Duration
        durations = []
        for trade in closed_trades:
            if trade.entry_time and trade.exit_time:
                duration = (trade.exit_time - trade.entry_time).total_seconds() / 3600
                durations.append(duration)
                
        if durations:
            metrics.avg_trade_duration_hours = sum(durations) / len(durations)
            metrics.total_time_in_market_hours = sum(durations)
            
        # Long/Short analysis
        long_trades = [t for t in closed_trades if t.side == SignalSide.BUY]
        short_trades = [t for t in closed_trades if t.side == SignalSide.SELL]
        
        metrics.long_trades = len(long_trades)
        metrics.short_trades = len(short_trades)
        
        if long_trades:
            long_wins = sum(1 for t in long_trades if t.realized_pnl > 0)
            metrics.long_win_rate = (long_wins / len(long_trades)) * 100
            
        if short_trades:
            short_wins = sum(1 for t in short_trades if t.realized_pnl > 0)
            metrics.short_win_rate = (short_wins / len(short_trades)) * 100
            
        return metrics
        
    @staticmethod
    def _calculate_streaks(trades: List[Trade]) -> tuple[int, int]:
        """Calculate longest winning and losing streaks"""
        if not trades:
            return 0, 0
            
        max_win_streak = 0
        max_loss_streak = 0
        current_win_streak = 0
        current_loss_streak = 0
        
        for trade in trades:
            if trade.realized_pnl > 0:
                current_win_streak += 1
                current_loss_streak = 0
                max_win_streak = max(max_win_streak, current_win_streak)
            elif trade.realized_pnl < 0:
                current_loss_streak += 1
                current_win_streak = 0
                max_loss_streak = max(max_loss_streak, current_loss_streak)
            else:
                current_win_streak = 0
                current_loss_streak = 0
                
        return max_win_streak, max_loss_streak
        
    @staticmethod
    def _calculate_drawdown(
        trades: List[Trade],
        starting_balance: float
    ) -> tuple[float, float, int, float]:
        """Calculate maximum drawdown"""
        if not trades:
            return 0.0, 0.0, 0, starting_balance
            
        balance = starting_balance
        peak = starting_balance
        max_dd = 0.0
        max_dd_pct = 0.0
        dd_duration = 0
        max_dd_duration = 0
        peak_balance = starting_balance
        
        for trade in trades:
            balance += trade.realized_pnl
            
            if balance > peak:
                peak = balance
                peak_balance = max(peak_balance, peak)
                dd_duration = 0
            else:
                dd = peak - balance
                dd_pct = (dd / peak) * 100
                
                if dd > max_dd:
                    max_dd = dd
                    max_dd_pct = dd_pct
                    
                dd_duration += 1
                max_dd_duration = max(max_dd_duration, dd_duration)
                
        return max_dd, max_dd_pct, max_dd_duration, peak_balance
        
    @staticmethod
    def _calculate_sharpe(returns: List[float], risk_free_rate: float) -> float:
        """Calculate Sharpe ratio"""
        if not returns or len(returns) < 2:
            return 0.0
            
        avg_return = sum(returns) / len(returns)
        
        # Calculate standard deviation
        variance = sum((r - avg_return) ** 2 for r in returns) / (len(returns) - 1)
        std_dev = math.sqrt(variance)
        
        if std_dev == 0:
            return 0.0
            
        # Annualize (assuming daily returns)
        annual_return = avg_return * 252
        annual_std = std_dev * math.sqrt(252)
        
        sharpe = (annual_return - risk_free_rate) / annual_std
        
        return sharpe
        
    @staticmethod
    def _calculate_sortino(returns: List[float], risk_free_rate: float) -> float:
        """Calculate Sortino ratio (only considers downside volatility)"""
        if not returns or len(returns) < 2:
            return 0.0
            
        avg_return = sum(returns) / len(returns)
        
        # Only consider negative returns for downside deviation
        downside_returns = [r for r in returns if r < 0]
        
        if not downside_returns:
            return float('inf') if avg_return > 0 else 0.0
            
        downside_variance = sum(r ** 2 for r in downside_returns) / len(downside_returns)
        downside_std = math.sqrt(downside_variance)
        
        if downside_std == 0:
            return 0.0
            
        # Annualize
        annual_return = avg_return * 252
        annual_downside_std = downside_std * math.sqrt(252)
        
        sortino = (annual_return - risk_free_rate) / annual_downside_std
        
        return sortino
