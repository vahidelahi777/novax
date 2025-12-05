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
        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)

        signals = []
        
        # Group data by date to process each day individually
        for date, daily_data in df.groupby(df.index.date):
            asian_session = daily_data.between_time(self.start_time, self.end_time)
            if asian_session.empty:
                continue
            
            asian_high = asian_session['high'].max()
            asian_low = asian_session['low'].min()
            range_height = asian_high - asian_low

            # Look for breakouts during the trade window for that day
            trade_session = daily_data.between_time(self.trade_start_time, self.trade_end_time)
            
            for i in range(1, len(trade_session)):
                prev_candle = trade_session.iloc[i-1]
                current_candle = trade_session.iloc[i]

                # Bullish Breakout: Price was below and now is above Asian High
                if prev_candle['close'] <= asian_high and current_candle['close'] > asian_high:
                    signals.append({
                        'type': 'BUY',
                        'strategy': self.strategy_name,
                        'symbol': symbol,
                        'price': current_candle['close'],
                        'timestamp': current_candle.name,
                        'stop_loss': asian_low,
                        'take_profit': current_candle['close'] + range_height,
                        'reason': "Asian Range Breakout (Bullish)"
                    })
                    # Stop after first signal of the day to avoid multiple entries
                    break 
                
                # Bearish Breakout: Price was above and now is below Asian Low
                elif prev_candle['close'] >= asian_low and current_candle['close'] < asian_low:
                    signals.append({
                        'type': 'SELL',
                        'strategy': self.strategy_name,
                        'symbol': symbol,
                        'price': current_candle['close'],
                        'timestamp': current_candle.name,
                        'stop_loss': asian_high,
                        'take_profit': current_candle['close'] - range_height,
                        'reason': "Asian Range Breakout (Bearish)"
                    })
                    # Stop after first signal of the day
                    break
                    
        return signals
