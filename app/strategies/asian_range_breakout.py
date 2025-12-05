from .base_strategy import BaseStrategy
import pandas as pd
from datetime import time

class AsianRangeBreakoutStrategy(BaseStrategy):
    def __init__(self, config):
        super().__init__("Asian Range Breakout", config)
        # Asian Session: 00:00 - 07:00 UTC (Adjust as needed)
        self.start_time = time(0, 0)
        self.end_time = time(7, 0)
        self.trade_start_time = time(7, 0)
        self.trade_end_time = time(10, 0) # London Open volatility

    def analyze(self, data: pd.DataFrame, symbol: str):
        if data.empty:
            return []

        df = data.copy()
        # Ensure index is datetime
        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)

        current_time = df.index[-1].time()
        current_date = df.index[-1].date()
        
        # Only trade during the breakout window (e.g., London Open)
        if not (self.trade_start_time <= current_time <= self.trade_end_time):
            return []

        # Get today's Asian Range data
        # Filter data for today between start_time and end_time
        todays_data = df[df.index.date == current_date]
        asian_session = todays_data.between_time(self.start_time, self.end_time)
        
        if asian_session.empty:
            return []
            
        asian_high = asian_session['high'].max()
        asian_low = asian_session['low'].min()
        range_height = asian_high - asian_low
        
        last_row = df.iloc[-1]
        
        signals = []
        
        # Breakout Buy
        if last_row['close'] > asian_high:
             signals.append({
                'type': 'BUY',
                'strategy': self.strategy_name,
                'symbol': symbol,
                'price': last_row['close'],
                'stop_loss': asian_low, # Conservative SL
                'take_profit': last_row['close'] + range_height, # 1:1 Measured Move
                'reason': "Asian Range Breakout (Bullish)"
            })
            
        # Breakout Sell
        elif last_row['close'] < asian_low:
             signals.append({
                'type': 'SELL',
                'strategy': self.strategy_name,
                'symbol': symbol,
                'price': last_row['close'],
                'stop_loss': asian_high, # Conservative SL
                'take_profit': last_row['close'] - range_height, # 1:1 Measured Move
                'reason': "Asian Range Breakout (Bearish)"
            })
            
        return signals
