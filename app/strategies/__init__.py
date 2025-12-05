# This file makes the 'strategies' directory a Python package.
# It can also be used to control what is exported when using 'from . import *'

# Import all strategy classes to make them easily accessible from the package level
from .ema_trend import EMATrendStrategy
from .smc import SMCStrategy
from .mean_reversion import MeanReversionStrategy
from .asian_range_breakout import AsianRangeBreakoutStrategy
from .supply_demand import SupplyDemandStrategy

# Define a list of all available strategy classes
__all__ = [
    "EMATrendStrategy",
    "SMCStrategy",
    "MeanReversionStrategy",
    "AsianRangeBreakoutStrategy",
    "SupplyDemandStrategy"
]
