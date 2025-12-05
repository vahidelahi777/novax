from .base_strategy import BaseStrategy
import pandas as pd
import pandas_ta as ta

class EMATrendStrategy(BaseStrategy):
    def __init__(self, config):
        super().__init__("EMA Trend Analysis", config)
        self.ema_fast_len = config.get('ema_fast', 9)
        self.ema_slow_len = config.get('ema_slow', 21)
        self.ema_trend_len = config.get('ema_trend', 200)

    def analyze(self, data: pd.DataFrame, symbol: str):
        if len(data) < self.ema_trend_len:
            return []

        df = data.copy()
        # Calculate EMAs
        df['ema_fast'] = ta.ema(df['close'], length=self.ema_fast_len)
        df['ema_slow'] = ta.ema(df['close'], length=self.ema_slow_len)
        df['ema_trend'] = ta.ema(df['close'], length=self.ema_trend_len)

        # Get last few rows
        last_row = df.iloc[-1]
        prev_row = df.iloc[-2]

        signals = []

        # Trend Determination
        is_uptrend = last_row['close'] > last_row['ema_trend']
        is_downtrend = last_row['close'] < last_row['ema_trend']

        # EMA Alignment
        bullish_alignment = last_row['ema_fast'] > last_row['ema_slow']
        bearish_alignment = last_row['ema_fast'] < last_row['ema_slow']

        # Entry Logic: Pullback to Fast/Slow EMA
        # Buy Signal
        if is_uptrend and bullish_alignment:
            # Check if price dipped into the zone between fast and slow EMA or touched fast EMA
            # and is now rejecting (closing above fast EMA or showing strength)
            
            # Simple logic: Low was below Fast EMA, Close is above Fast EMA (Rejection)
            if prev_row['low'] <= prev_row['ema_fast'] and last_row['close'] > last_row['ema_fast']:
                 signals.append({
                    'type': 'BUY',
                    'strategy': self.strategy_name,
                    'symbol': symbol,
                    'price': last_row['close'],
                    'stop_loss': last_row['low'], # Tight SL below the rejection candle
                    'take_profit': last_row['close'] + (last_row['close'] - last_row['low']) * 2, # 1:2 RR
                    'reason': f"Trend Pullback: Price rejected EMA {self.ema_fast_len} in uptrend"
                })

        # Sell Signal
        elif is_downtrend and bearish_alignment:
            # Simple logic: High was above Fast EMA, Close is below Fast EMA (Rejection)
            if prev_row['high'] >= prev_row['ema_fast'] and last_row['close'] < last_row['ema_fast']:
                 signals.append({
                    'type': 'SELL',
                    'strategy': self.strategy_name,
                    'symbol': symbol,
                    'price': last_row['close'],
                    'stop_loss': last_row['high'], # Tight SL above the rejection candle
                    'take_profit': last_row['close'] - (last_row['high'] - last_row['close']) * 2, # 1:2 RR
                    'reason': f"Trend Pullback: Price rejected EMA {self.ema_fast_len} in downtrend"
                })

        return signals
