"""
Strategy Worker Configuration
Configurable thresholds for signal generation and execution
"""

from dataclasses import dataclass, field
from typing import List
import os


@dataclass
class StrategyWorkerConfig:
    """Configuration for Strategy Worker"""
    
    # Signal Generation Thresholds
    min_ob_score: float = 60.0  # Minimum OB quality score (0-100)
    min_confluence_score: float = 65.0  # Minimum confluence score (0-100)
    max_signals_per_day: int = 5  # Maximum signals to generate per day per symbol
    
    # Risk/Reward Targets
    min_rr_ratio: float = 2.0  # Minimum risk:reward ratio
    default_rr_targets: List[float] = field(default_factory=lambda: [2.0, 3.0, 4.0])  # TP1, TP2, TP3
    
    # Order Block Settings
    mitigation_type: str = "wick"  # "wick" or "close" - how OB must be touched
    ob_max_age_candles: int = 100  # Maximum age of OB before expiry
    ob_buffer_pips: float = 2.0  # Buffer around OB zone (in pips)
    
    # Entry Settings
    allow_market_entry: bool = False  # Allow immediate market orders
    require_ltf_confirmation: bool = True  # Require LTF BOS/CHoCH confirmation
    require_htf_alignment: bool = True  # Require HTF trend alignment
    
    # Timeframes
    htf_timeframe: str = "1h"  # Higher timeframe for trend
    mtf_timeframe: str = "15m"  # Mid timeframe for structure
    ltf_timeframe: str = "5m"  # Lower timeframe for entry
    precision_timeframe: str = "1m"  # Precision timeframe (optional)
    
    # Processing Settings
    lookback_candles: int = 200  # How many candles to load for analysis
    signal_expiry_hours: int = 24  # Signal expiry time
    
    # Paper Trading Settings
    paper_initial_balance: float = 10000.0  # Starting balance for paper trading
    paper_risk_per_trade_percent: float = 1.0  # Risk per trade (% of balance)
    paper_max_concurrent_trades: int = 3  # Max concurrent trades
    
    @classmethod
    def from_env(cls) -> 'StrategyWorkerConfig':
        """Load configuration from environment variables"""
        return cls(
            # Signal Thresholds
            min_ob_score=float(os.getenv("STRATEGY_MIN_OB_SCORE", "60.0")),
            min_confluence_score=float(os.getenv("STRATEGY_MIN_CONFLUENCE", "65.0")),
            max_signals_per_day=int(os.getenv("STRATEGY_MAX_SIGNALS_PER_DAY", "5")),
            
            # Risk/Reward
            min_rr_ratio=float(os.getenv("STRATEGY_MIN_RR", "2.0")),
            default_rr_targets=[
                float(x.strip()) for x in 
                os.getenv("STRATEGY_RR_TARGETS", "2.0,3.0,4.0").split(",")
            ],
            
            # OB Settings
            mitigation_type=os.getenv("STRATEGY_MITIGATION_TYPE", "wick"),
            ob_max_age_candles=int(os.getenv("STRATEGY_OB_MAX_AGE", "100")),
            ob_buffer_pips=float(os.getenv("STRATEGY_OB_BUFFER_PIPS", "2.0")),
            
            # Entry Settings
            allow_market_entry=os.getenv("STRATEGY_ALLOW_MARKET", "false").lower() == "true",
            require_ltf_confirmation=os.getenv("STRATEGY_REQUIRE_LTF", "true").lower() == "true",
            require_htf_alignment=os.getenv("STRATEGY_REQUIRE_HTF", "true").lower() == "true",
            
            # Timeframes
            htf_timeframe=os.getenv("STRATEGY_HTF", "1h"),
            mtf_timeframe=os.getenv("STRATEGY_MTF", "15m"),
            ltf_timeframe=os.getenv("STRATEGY_LTF", "5m"),
            precision_timeframe=os.getenv("STRATEGY_PRECISION", "1m"),
            
            # Processing
            lookback_candles=int(os.getenv("STRATEGY_LOOKBACK", "200")),
            signal_expiry_hours=int(os.getenv("STRATEGY_SIGNAL_EXPIRY_HOURS", "24")),
            
            # Paper Trading
            paper_initial_balance=float(os.getenv("PAPER_INITIAL_BALANCE", "10000.0")),
            paper_risk_per_trade_percent=float(os.getenv("PAPER_RISK_PERCENT", "1.0")),
            paper_max_concurrent_trades=int(os.getenv("PAPER_MAX_TRADES", "3"))
        )
    
    def validate(self):
        """Validate configuration values"""
        errors = []
        
        if self.min_ob_score < 0 or self.min_ob_score > 100:
            errors.append("min_ob_score must be between 0 and 100")
        
        if self.min_confluence_score < 0 or self.min_confluence_score > 100:
            errors.append("min_confluence_score must be between 0 and 100")
        
        if self.min_rr_ratio < 1.0:
            errors.append("min_rr_ratio must be >= 1.0")
        
        if self.mitigation_type not in ["wick", "close"]:
            errors.append("mitigation_type must be 'wick' or 'close'")
        
        if self.paper_risk_per_trade_percent <= 0 or self.paper_risk_per_trade_percent > 5:
            errors.append("paper_risk_per_trade_percent must be between 0 and 5")
        
        if errors:
            raise ValueError(f"Invalid StrategyWorkerConfig: {'; '.join(errors)}")
        
        return True
