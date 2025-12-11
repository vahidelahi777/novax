"""
Novax - Smart Money Concepts Trading System
=============================================

A production-ready algorithmic trading system based on Smart Money Concepts (SMC)
with real-time market analysis, automated signal generation, and comprehensive
risk management.

Features:
---------
- Market Structure Analysis (BOS, CHoCH, Swings)
- Order Block Detection and Mitigation
- Fair Value Gap (FVG) Identification
- Liquidity Sweep Detection
- Multi-timeframe Confluence
- Real-time Signal Generation
- Risk Management System
- Production Infrastructure (PostgreSQL, Redis, Telegram)
- Comprehensive Backtesting
- Performance Monitoring

Quick Start:
------------
```python
from novax import SignalGenerator, RiskManager
from novax.config import load_config

# Load configuration
config = load_config()

# Initialize components
signal_gen = SignalGenerator(config)
risk_mgr = RiskManager(config)

# Generate signals
signals = signal_gen.generate(htf_data, ltf_data)
```

For full documentation, see: docs/README.md
"""

__version__ = "2.0.0"
__author__ = "Novax Team"
__license__ = "MIT"

# Core exports
from novax.core.signals import SMCSignalGenerator
from novax.core.risk import RiskManager
from novax.core.types import (
    TradingSignal,
    Trade,
    MarketStructure,
    OrderBlock,
    SwingPoint,
    StructureBreak,
    Candle,
    Timeframe,
    TradeStatus,
    TrendType,
    SignalSide,
    OrderBlockType,
    StructureBreakType,
)

# Configuration
from novax.config.settings import get_config, create_system_config

# Main components
__all__ = [
    # Version
    "__version__",
    # Core
    "SMCSignalGenerator",
    "RiskManager",
    # Types
    "TradingSignal",
    "Trade",
    "MarketStructure",
    "OrderBlock",
    "SwingPoint",
    "StructureBreak",
    "Candle",
    "Timeframe",
    "TradeStatus",
    "TrendType",
    "SignalSide",
    "OrderBlockType",
    "StructureBreakType",
    # Config
    "get_config",
    "create_system_config",
]
