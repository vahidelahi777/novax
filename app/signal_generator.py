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
    Orchestrates the execution of multiple trading strategies via StrategyManager.
    """

    def __init__(self):
        """
        Initializes the SignalGenerator with StrategyManager.
        """
        # Load strategy configuration
        self.config = StrategyConfig.from_env().strategies
        self.strategy_manager = StrategyManager({'strategies': self.config})
        logger.info("SignalGenerator initialized with StrategyManager")

    def analyze_symbol(self, data: pd.DataFrame, symbol: str) -> List[Dict]:
        """
        Analyzes the given market data using all enabled strategies.

        :param data: DataFrame containing OHLCV data.
        :param symbol: The trading pair symbol (e.g., 'XAU/USD').
        :return: A list of signal dictionaries.
        """
        if data is None or data.empty:
            logger.warning(f"No data provided for analysis of {symbol}")
            return []

        try:
            # Delegate analysis to StrategyManager
            signals = self.strategy_manager.analyze_all(data, symbol)
            
            if signals:
                logger.info(f"Generated {len(signals)} signals for {symbol}")
                for signal in signals:
                    logger.info(f"Signal: {signal['type']} | Strategy: {signal['strategy']} | Price: {signal['price']}")
            
            return signals

        except Exception as e:
            logger.error(f"Error during analysis of {symbol}: {e}", exc_info=True)
            return []

