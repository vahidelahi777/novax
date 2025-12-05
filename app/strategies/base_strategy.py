from abc import ABC, abstractmethod
import pandas as pd

class BaseStrategy(ABC):
    """
    Abstract base class for a trading strategy.
    """
    def __init__(self, strategy_name, config):
        self.strategy_name = strategy_name
        self.config = config

    @abstractmethod
    def analyze(self, data: pd.DataFrame, symbol: str):
        """
        Analyzes the market data to find trading signals.

        :param data: A pandas DataFrame with market data (OHLCV).
        :param symbol: The symbol being analyzed.
        :return: A list of signals or an empty list if no signal is found.
        """
        pass

    def get_name(self):
        return self.strategy_name

