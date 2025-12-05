"""
PRO Signal Generator
Refactored to use StrategyManager for multi-strategy execution.
"""

from __future__ import annotations

import logging
from typing import Dict, Optional, List

import pandas as pd

from app.strategies.strategy_manager import StrategyManager
from app.config import StrategyConfig

logger = logging.getLogger(__name__)

class SignalGenerator:
    """
    Generates trading signals based on a set of strategies.
    """
    def __init__(self, strategy_manager: 'StrategyManager'):
        self.strategy_manager = strategy_manager
        logger.info("SignalGenerator initialized with provided StrategyManager")

    def analyze_symbol(self, data: pd.DataFrame, symbol: str) -> list:
        """
        Analyzes a symbol's data using all loaded strategies.
        This function is designed for batch analysis (backtesting) and passes
        the raw DataFrame directly to the strategy manager.
        """
        if data.empty:
            logger.warning("Received empty DataFrame for analysis.")
            return []

        # The strategy manager is now responsible for all data prep.
        all_signals = self.strategy_manager.analyze(data, symbol)
        
        # Log signals
        for signal in all_signals:
            logger.info(
                f"Signal: {signal.get('type')} | Strategy: {signal.get('strategy')} | Price: {signal.get('price')}"
            )
            
        return all_signals

    async def process_symbol_data(self, symbol: str):
        """
        Processes data for a symbol.
        """
        pass

