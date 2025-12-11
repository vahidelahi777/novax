"""
Risk Manager
Manages trade risk, SL/TP adjustments, and risk controls
"""

from typing import Optional, List, Dict
from datetime import datetime, timedelta
from dataclasses import dataclass, field

from .types import (
    TradingSignal, Trade, TradeStatus, SignalSide,
    RiskParameters, PositionSize
)

# TODO: Implement full calculator module
@dataclass
class AccountInfo:
    """Account information"""
    balance: float
    equity: float
    margin_used: float = 0.0
    margin_available: float = 0.0

@dataclass  
class PositionSizeResult:
    """Position sizing calculation result"""
    position_size: float
    risk_amount: float
    stop_distance: float
    leverage: float = 1.0

class PositionCalculator:
    """Basic position size calculator"""
    def __init__(self, account: 'AccountInfo'):
        self.account = account
    
    def calculate_position_size(
        self,
        entry_price: float,
        stop_loss: float,
        risk_percent: float
    ) -> PositionSizeResult:
        """Calculate position size based on risk"""
        risk_amount = self.account.balance * (risk_percent / 100)
        stop_distance = abs(entry_price - stop_loss)
        position_size = risk_amount / stop_distance if stop_distance > 0 else 0
        
        return PositionSizeResult(
            position_size=position_size,
            risk_amount=risk_amount,
            stop_distance=stop_distance,
            leverage=1.0
        )


@dataclass
class RiskLimits:
    """Risk limit configuration"""
    max_risk_per_trade: float = 2.0  # % of account
    max_daily_risk: float = 5.0  # % of account per day
    max_concurrent_trades: int = 3
    max_drawdown_percent: float = 10.0
    max_losing_streak: int = 5
    

@dataclass
class TradeRiskMetrics:
    """Risk metrics for a trade"""
    entry_price: float
    stop_loss: float
    take_profits: List[float]
    position_size: float
    risk_amount: float
    potential_profit: List[float]
    risk_reward_ratios: List[float]
    break_even_price: Optional[float] = None
    trailing_stop: Optional[float] = None
    

class RiskManager:
    """
    Comprehensive risk management system
    
    Features:
    - Position sizing
    - SL/TP management
    - Break-even logic
    - Trailing stops
    - Daily risk limits
    - Drawdown protection
    """
    
    def __init__(
        self,
        account: AccountInfo,
        risk_limits: RiskLimits,
        position_calculator: Optional[PositionCalculator] = None
    ):
        """
        Args:
            account: Account information
            risk_limits: Risk limit configuration
            position_calculator: Position calculator (creates one if None)
        """
        self.account = account
        self.risk_limits = risk_limits
        self.position_calculator = position_calculator or PositionCalculator(
            account=account,
            default_risk_percent=risk_limits.max_risk_per_trade / 2,  # Conservative default
            max_risk_percent=risk_limits.max_risk_per_trade
        )
        
        # Track daily risk
        self.daily_risk_used: Dict[str, float] = {}  # date -> risk amount
        self.active_trades: List[Trade] = []
        self.losing_streak: int = 0
        
    def calculate_position_for_signal(
        self,
        signal: TradingSignal,
        risk_percent: Optional[float] = None,
        symbol_type: str = "forex",
        pip_value: float = 10.0,
        contract_size: float = 100000.0
    ) -> PositionSizeResult:
        """
        Calculate position size for a trading signal
        
        Args:
            signal: Trading signal
            risk_percent: Risk percentage (uses signal's or default if None)
            symbol_type: Type of instrument
            pip_value: Value per pip for 1 lot
            contract_size: Size of 1 standard lot
            
        Returns:
            PositionSizeResult with position details
        """
        
        return self.position_calculator.calculate_position_size(
            entry_price=signal.entry_price,
            stop_loss=signal.stop_loss,
            risk_percent=risk_percent,
            symbol_type=symbol_type,
            pip_value=pip_value,
            contract_size=contract_size
        )
        
    def validate_new_trade(
        self,
        signal: TradingSignal,
        position_size: PositionSizeResult
    ) -> tuple[bool, str]:
        """
        Validate if new trade meets all risk requirements
        
        Args:
            signal: Trading signal
            position_size: Calculated position size
            
        Returns:
            Tuple of (is_valid, reason)
        """
        
        # Check maximum concurrent trades
        if len(self.active_trades) >= self.risk_limits.max_concurrent_trades:
            return False, f"Maximum concurrent trades ({self.risk_limits.max_concurrent_trades}) reached"
            
        # Check daily risk limit
        today = datetime.utcnow().date().isoformat()
        daily_risk = self.daily_risk_used.get(today, 0.0)
        
        if daily_risk + position_size.risk_amount > (self.account.balance * self.risk_limits.max_daily_risk / 100):
            return False, f"Daily risk limit ({self.risk_limits.max_daily_risk}%) would be exceeded"
            
        # Check if risk per trade is acceptable
        if position_size.risk_percent > self.risk_limits.max_risk_per_trade:
            return False, f"Risk per trade ({position_size.risk_percent}%) exceeds limit ({self.risk_limits.max_risk_per_trade}%)"
            
        # Check losing streak (reduce risk after consecutive losses)
        if self.losing_streak >= self.risk_limits.max_losing_streak:
            return False, f"Maximum losing streak ({self.risk_limits.max_losing_streak}) reached - trading paused"
            
        # Check minimum R:R ratio
        if signal.risk_reward_ratio < 1.5:
            return False, f"Risk:Reward ratio ({signal.risk_reward_ratio:.2f}) too low"
            
        return True, "Trade validated"
        
    def calculate_break_even_level(
        self,
        trade: Trade,
        target_rr: float = 1.0,
        buffer_pips: float = 5.0
    ) -> float:
        """
        Calculate break-even stop loss level
        
        Args:
            trade: Active trade
            target_rr: R:R ratio to achieve before moving to BE (1.0 = 1R)
            buffer_pips: Additional buffer in pips beyond entry
            
        Returns:
            Break-even stop loss price
        """
        
        entry = trade.entry_price_actual or trade.signal.entry_price
        sl = trade.current_stop_loss or trade.signal.stop_loss
        risk = abs(entry - sl)
        target_move = risk * target_rr
        
        if trade.signal.side == SignalSide.BUY:
            be_level = entry + buffer_pips / 10000  # Convert pips to price
        else:
            be_level = entry - buffer_pips / 10000
            
        return be_level
        
    def calculate_trailing_stop(
        self,
        trade: Trade,
        current_price: float,
        trailing_distance_pips: float = 20.0,
        activation_rr: float = 2.0
    ) -> Optional[float]:
        """
        Calculate trailing stop loss level
        
        Args:
            trade: Active trade
            current_price: Current market price
            trailing_distance_pips: Distance in pips to trail
            activation_rr: R:R ratio to achieve before activating trailing
            
        Returns:
            New trailing stop price or None if not activated
        """
        
        entry = trade.entry_price_actual or trade.signal.entry_price
        sl = trade.current_stop_loss or trade.signal.stop_loss
        risk = abs(entry - sl)
        required_profit = risk * activation_rr
        
        if trade.signal.side == SignalSide.BUY:
            current_profit = current_price - entry
            if current_profit >= required_profit:
                # Trail below current price
                trailing_stop = current_price - (trailing_distance_pips / 10000)
                # Don't move stop loss down
                return max(trailing_stop, sl)
        else:
            current_profit = entry - current_price
            if current_profit >= required_profit:
                # Trail above current price
                trailing_stop = current_price + (trailing_distance_pips / 10000)
                # Don't move stop loss up
                return min(trailing_stop, sl)
                
        return None
        
    def update_trade_stops(
        self,
        trade: Trade,
        current_price: float,
        enable_break_even: bool = True,
        enable_trailing: bool = True,
        be_activation_rr: float = 1.0,
        trailing_activation_rr: float = 2.0,
        trailing_distance_pips: float = 20.0
    ) -> Trade:
        """
        Update trade stop loss (break-even and trailing)
        
        Args:
            trade: Trade to update
            current_price: Current market price
            enable_break_even: Enable break-even stop
            enable_trailing: Enable trailing stop
            be_activation_rr: R:R to activate break-even
            trailing_activation_rr: R:R to activate trailing
            trailing_distance_pips: Trailing distance in pips
            
        Returns:
            Updated trade object
        """
        
        risk = abs(trade.entry_price - trade.stop_loss)
        
        if trade.side == SignalSide.BUY:
            current_profit = current_price - trade.entry_price
            profit_rr = current_profit / risk if risk > 0 else 0
        else:
            current_profit = trade.entry_price - current_price
            profit_rr = current_profit / risk if risk > 0 else 0
            
        # Check for break-even
        if enable_break_even and profit_rr >= be_activation_rr:
            be_level = self.calculate_break_even_level(trade, be_activation_rr, buffer_pips=5.0)
            
            if trade.side == SignalSide.BUY:
                if be_level > trade.stop_loss:
                    trade.stop_loss = be_level
            else:
                if be_level < trade.stop_loss:
                    trade.stop_loss = be_level
                    
        # Check for trailing stop
        if enable_trailing and profit_rr >= trailing_activation_rr:
            trailing_stop = self.calculate_trailing_stop(
                trade, current_price, trailing_distance_pips, trailing_activation_rr
            )
            
            if trailing_stop is not None:
                trade.stop_loss = trailing_stop
                
        return trade
        
    def partial_close_at_tp(
        self,
        trade: Trade,
        tp_level: int,  # 1, 2, or 3
        close_percent: float = 50.0
    ) -> Trade:
        """
        Partially close position at take profit level
        
        Args:
            trade: Trade to partially close
            tp_level: Which TP level was hit (1, 2, or 3)
            close_percent: Percentage of position to close
            
        Returns:
            Updated trade with reduced position
        """
        
        if tp_level < 1 or tp_level > len(trade.take_profits):
            return trade
            
        # Calculate remaining position
        remaining_percent = 100.0 - close_percent
        
        # Update position size
        if hasattr(trade, 'position_size'):
            trade.position_size = trade.position_size * (remaining_percent / 100.0)
            
        # Mark TP as hit
        trade.metadata = trade.metadata or {}
        trade.metadata[f'tp{tp_level}_hit'] = True
        trade.metadata[f'tp{tp_level}_close_percent'] = close_percent
        
        return trade
        
    def register_trade(self, trade: Trade) -> None:
        """Register new active trade"""
        self.active_trades.append(trade)
        
        # Update daily risk
        today = datetime.utcnow().date().isoformat()
        self.daily_risk_used[today] = self.daily_risk_used.get(today, 0.0) + trade.risk_amount
        
    def close_trade(
        self,
        trade: Trade,
        close_price: float,
        reason: str = "Manual"
    ) -> Trade:
        """
        Close trade and update statistics
        
        Args:
            trade: Trade to close
            close_price: Closing price
            reason: Reason for closing
            
        Returns:
            Updated trade with final P&L
        """
        
        # Calculate P&L
        if trade.side == SignalSide.BUY:
            pnl = (close_price - trade.entry_price) * trade.position_size
        else:
            pnl = (trade.entry_price - close_price) * trade.position_size
            
        # Update trade
        trade.status = TradeStatus.CLOSED
        trade.exit_price = close_price
        trade.exit_time = datetime.utcnow()
        trade.realized_pnl = pnl
        
        # Update streak
        if pnl < 0:
            self.losing_streak += 1
        else:
            self.losing_streak = 0
            
        # Remove from active trades
        if trade in self.active_trades:
            self.active_trades.remove(trade)
            
        return trade
        
    def get_daily_risk_usage(self, date: Optional[str] = None) -> float:
        """
        Get risk used today or on specific date
        
        Args:
            date: Date string (YYYY-MM-DD) or None for today
            
        Returns:
            Risk amount used (dollars)
        """
        if date is None:
            date = datetime.utcnow().date().isoformat()
            
        return self.daily_risk_used.get(date, 0.0)
        
    def get_available_risk_today(self) -> float:
        """Get remaining risk available for today"""
        max_daily = self.account.balance * (self.risk_limits.max_daily_risk / 100)
        used = self.get_daily_risk_usage()
        return max(0.0, max_daily - used)
        
    def check_drawdown(self, current_equity: float) -> bool:
        """
        Check if drawdown limit is exceeded
        
        Args:
            current_equity: Current account equity
            
        Returns:
            True if trading should continue, False if drawdown limit hit
        """
        drawdown_percent = ((self.account.balance - current_equity) / self.account.balance) * 100
        
        return drawdown_percent < self.risk_limits.max_drawdown_percent
        
    def reset_daily_risk(self) -> None:
        """Reset daily risk tracking (call at start of new day)"""
        today = datetime.utcnow().date().isoformat()
        
        # Clear old entries (keep last 7 days)
        cutoff_date = (datetime.utcnow() - timedelta(days=7)).date().isoformat()
        self.daily_risk_used = {
            date: risk for date, risk in self.daily_risk_used.items()
            if date >= cutoff_date
        }
