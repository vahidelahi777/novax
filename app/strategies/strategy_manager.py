import logging
import pandas as pd
from typing import List, Dict, Optional
from .base_strategy import BaseStrategy
from .ema_trend import EMATrendStrategy
from .smc import SMCStrategy
from .mean_reversion import MeanReversionStrategy
from .asian_range_breakout import AsianRangeBreakoutStrategy
from .supply_demand import SupplyDemandStrategy

logger = logging.getLogger(__name__)

class StrategyManager:
    def __init__(self, config: Dict):
        self.config = config
        self.strategies: List[BaseStrategy] = []
        self._load_strategies()

    def _load_strategies(self):
        """
        Loads enabled strategies based on configuration.
        """
        strategy_configs = self.config.get('strategies', {})
        
        # Map strategy names to classes
        available_strategies = {
            'ema_trend': EMATrendStrategy,
            'smc': SMCStrategy,
            'mean_reversion': MeanReversionStrategy,
            'asian_range': AsianRangeBreakoutStrategy,
            'supply_demand': SupplyDemandStrategy
        }

        for name, strategy_class in available_strategies.items():
            # Check if strategy is enabled in config (default to True for now if not specified)
            s_config = strategy_configs.get(name, {'enabled': True})
            if s_config.get('enabled', True):
                try:
                    strategy_instance = strategy_class(s_config)
                    self.strategies.append(strategy_instance)
                    logger.info(f"Strategy loaded: {strategy_instance.get_name()}")
                except Exception as e:
                    logger.error(f"Failed to load strategy {name}: {e}")

    def analyze_all(self, data: pd.DataFrame, symbol: str) -> List[Dict]:
        """
        Runs all loaded strategies and returns a list of signals.
        """
        all_signals = []
        from datetime import datetime
        
        for strategy in self.strategies:
            try:
                signals = strategy.analyze(data, symbol)
                if signals:
                    # Normalize to list if single signal returned
                    if isinstance(signals, dict):
                        signals = [signals]
                    
                    for signal in signals:
                        # Add strategy name if not present
                        if 'strategy' not in signal:
                            signal['strategy'] = strategy.get_name()
                        
                        # Add timestamp
                        signal['timestamp'] = datetime.utcnow().isoformat()
                        
                        all_signals.append(signal)
                        
            except Exception as e:
                logger.error(f"Error executing strategy {strategy.get_name()}: {e}")
                
        return self._filter_and_prioritize(all_signals)

    def _filter_and_prioritize(self, signals: List[Dict]) -> List[Dict]:
        """
        Filters conflicting signals and prioritizes them.
        For example, if we have a BUY and SELL at the same time, we might take neither,
        or prioritize the one from a higher-confidence strategy.
        """
        if not signals:
            return []
            
        # Simple logic: If mixed BUY and SELL, return empty (safety first)
        types = set(s['type'] for s in signals)
        if 'BUY' in types and 'SELL' in types:
            logger.warning("Conflicting signals detected (BUY & SELL). Skipping all.")
            return []
            
        # If multiple signals of same type, maybe combine them or just return all
        # For now, we return all valid non-conflicting signals
        return signals
