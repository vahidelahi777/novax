import logging
import pandas as pd
from typing import List, Dict, Optional
from .base_strategy import BaseStrategy
from .smc import SMCStrategy
from .mean_reversion import MeanReversionStrategy
from .asian_range_breakout import AsianRangeBreakoutStrategy
from .supply_demand import SupplyDemandStrategy

logger = logging.getLogger(__name__)

class StrategyManager:
    def __init__(self, config):
        # Handle both dict and Pydantic model for config
        if hasattr(config, 'strategies'):
            self.config = config.strategies
        else:
            self.config = config.get('strategies', {})
            
        self.strategies: List[BaseStrategy] = []
        self._load_strategies()

    def _load_strategies(self):
        """
        Loads enabled strategies based on configuration.
        """
        strategy_configs = self.config
        
        # Map strategy names to classes
        available_strategies = {
            'smc': SMCStrategy,
            'mean_reversion': MeanReversionStrategy,
            'asian_range': AsianRangeBreakoutStrategy,
            'supply_demand': SupplyDemandStrategy
        }

        for name, strategy_class in available_strategies.items():
            # Check if strategy is enabled in config (default to True for now if not specified)
            s_config = strategy_configs.get(name, {'enabled': True}) if isinstance(strategy_configs, dict) else getattr(strategy_configs, name, {'enabled': True})
            
            # Handle Pydantic model attribute access
            is_enabled = s_config.get('enabled', True) if isinstance(s_config, dict) else s_config.enabled

            if is_enabled:
                try:
                    strategy_instance = strategy_class(s_config)
                    self.strategies.append(strategy_instance)
                    logger.info(f"Strategy loaded: {strategy_instance.get_name()}")
                except Exception as e:
                    logger.error(f"Failed to load strategy {name}: {e}")

    def analyze(self, data: pd.DataFrame, symbol: str) -> List[Dict]:
        """
        Analyzes data using all loaded strategies.
        Prepares the DataFrame by setting a DatetimeIndex.
        """
        all_signals = []
        if data.empty:
            return all_signals

        # Prepare a copy of the DataFrame for analysis
        df = data.copy()
        if 'timestamp' not in df.columns:
            df.reset_index(inplace=True)

        if 'timestamp' not in df.columns:
            logger.error("StrategyManager requires a 'timestamp' column in the data.")
            return []
        
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df.set_index('timestamp', inplace=True)

        # Pre-calculate all necessary indicators
        self._calculate_indicators(df)

        for strategy in self.strategies:
            try:
                # Each strategy receives the full DataFrame with DatetimeIndex
                signals = strategy.analyze(df, symbol)
                
                if signals:
                    all_signals.extend(signals)

            except Exception as e:
                logger.error(f"Error executing strategy {strategy.get_name()}: {e}", exc_info=True)
        
        return all_signals

    def _calculate_indicators(self, df: pd.DataFrame):
        """
        Pre-calculates all indicators required by the strategies.
        """
        try:
            # EMA for trend filtering
            df.ta.ema(length=200, append=True, col_names='ema_200')
            
            # Bollinger Bands for Mean Reversion
            df.ta.bbands(length=20, append=True, col_names=('BBL_20_2.0', 'BBM_20_2.0', 'BBU_20_2.0', 'BBB_20_2.0', 'BBP_20_2.0'))

            # RSI for Mean Reversion
            df.ta.rsi(length=14, append=True, col_names='RSI_14')

            logger.info("All indicators calculated successfully.")
        except Exception as e:
            logger.error(f"Error calculating indicators: {e}", exc_info=True)


    def get_strategy_by_name(self, name: str) -> Optional[BaseStrategy]:
        """
        Retrieves a strategy instance by its configured name.
        """
        for strategy in self.strategies:
            if strategy.get_name() == name:
                return strategy
        return None

    def rebalance_portfolio(self, current_weights: Dict[str, float], signals: List[Dict]) -> Dict[str, float]:
        """
        Rebalances the portfolio based on strategy signals.
        For simplicity, let's just implement a basic rebalancing logic here.
        """
        # This is a stub implementation.
        # You would implement your portfolio rebalancing logic here.
        # For now, let's just log the current weights and signals.
        logger.info(f"Current weights: {current_weights}")
        logger.info(f"Signals for rebalancing: {signals}")
        
        # Example: If we get a BUY signal, we might increase the weight of that asset
        for signal in signals:
            if signal['type'] == 'BUY':
                current_weights[signal['symbol']] = current_weights.get(signal['symbol'], 0) + 0.1  # Increase weight
            elif signal['type'] == 'SELL':
                current_weights[signal['symbol']] = max(0, current_weights.get(signal['symbol'], 0) - 0.1)  # Decrease weight

        # Normalize weights so that they sum up to 1
        total = sum(current_weights.values())
        if total > 0:
            for k in current_weights.keys():
                current_weights[k] /= total

        logger.info(f"Rebalanced weights: {current_weights}")
        return current_weights
