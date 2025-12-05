import pandas as pd
import pandas_ta as ta
import logging
from .base_strategy import BaseStrategy

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class SupplyDemandStrategy(BaseStrategy):
    def __init__(self, config):
        super().__init__("Supply and Demand Scalping", config)
        self.ema_trend_len = config.get('ema_trend', 200)
        self.swing_period = config.get('swing_period', 5) # Lookback for swing points
        self.ema_buffer = config.get('ema_buffer', 0.001)
        self.last_supply_zone = None
        self.last_demand_zone = None

    def _is_swing_high(self, series):
        """Checks if the middle point of a series is a swing high."""
        if len(series) != self.swing_period:
            return False
        mid_index = self.swing_period // 2
        return series.iloc[mid_index] == series.max()

    def _is_swing_low(self, series):
        """Checks if the middle point of a series is a swing low."""
        if len(series) != self.swing_period:
            return False
        mid_index = self.swing_period // 2
        return series.iloc[mid_index] == series.min()

    def analyze(self, df, symbol):
        self.signals = []
        
        # Ensure we have enough data
        if len(df) < self.swing_period + 1: # Need one more candle for the setup
            return []

        # --- Identify Recent Swing Points to Define Zones ---
        recent_highs = df['high'].tail(self.swing_period)
        recent_lows = df['low'].tail(self.swing_period)
        
        swing_candle_index = -(self.swing_period // 2 + 1)

        if self._is_swing_high(recent_highs):
            # The setup candle is the one *before* the swing high candle
            setup_candle_index = swing_candle_index - 1
            setup_candle = df.iloc[setup_candle_index]
            # A supply zone is typically formed by a strong bullish candle before the reversal
            if setup_candle['close'] > setup_candle['open']:
                self.last_supply_zone = {'high': setup_candle['high'], 'low': setup_candle['low']}
                logging.info(f"New Supply Zone at {df.index[-1]}: {self.last_supply_zone}")

        if self._is_swing_low(recent_lows):
            # The setup candle is the one *before* a swing low candle
            setup_candle_index = swing_candle_index - 1
            setup_candle = df.iloc[setup_candle_index]
            # A demand zone is typically formed by a strong bearish candle before the reversal
            if setup_candle['close'] < setup_candle['open']:
                self.last_demand_zone = {'high': setup_candle['high'], 'low': setup_candle['low']}
                logging.info(f"New Demand Zone at {df.index[-1]}: {self.last_demand_zone}")

        # --- Generate Signals based on Zone Retests ---
        price = df['close'].iloc[-1]

        # SELL signal: Price re-enters the last known supply zone
        if self.last_supply_zone and price < self.last_supply_zone['high'] and price > self.last_supply_zone['low']:
            self.add_signal('SELL', price)
            self.last_supply_zone = None # Invalidate zone after use

        # BUY signal: Price re-enters the last known demand zone
        if self.last_demand_zone and price < self.last_demand_zone['high'] and price > self.last_demand_zone['low']:
            self.add_signal('BUY', price)
            self.last_demand_zone = None # Invalidate zone after use

        if not self.signals:
            return []
            
        unique_signals = pd.DataFrame(self.signals).drop_duplicates(subset=['timestamp']).to_dict('records')
        return unique_signals
