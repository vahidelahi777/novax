from .base_strategy import BaseStrategy
import pandas as pd
import pandas_ta as ta

class SMCStrategy(BaseStrategy):
    def __init__(self, config):
        super().__init__("Smart Money Concepts", config)
        self.swing_lookback = config.get('swing_lookback', 5)
        self.ema_trend_len = config.get('ema_trend', 200)

    def analyze(self, data: pd.DataFrame, symbol: str):
        if len(data) < self.ema_trend_len:
            return []

        df = data.copy()
        
        # Define a buffer for the trend. Price can dip slightly below the EMA.
        trend_buffer_multiplier = 0.001 # 0.1% buffer
        df['ema_upper_buffer'] = df['ema_200'] * (1 + trend_buffer_multiplier)
        df['ema_lower_buffer'] = df['ema_200'] * (1 - trend_buffer_multiplier)

        signals = []

        # Iterate through the dataset to find signals at each point
        for i in range(10, len(df) - 2):
            # Look for FVGs in the recent past relative to the current candle
            # Bullish FVG: High[i-2] < Low[i]
            if df['high'].iloc[i-2] < df['low'].iloc[i]:
                fvg_top = df['low'].iloc[i]
                fvg_bottom = df['high'].iloc[i-2]
                
                # Check if the *next* candle (i+1) mitigates this FVG
                next_candle = df.iloc[i+1]
                # Trend filter: Allow buys if price is not too far below the EMA
                if fvg_bottom <= next_candle['low'] <= fvg_top and next_candle['close'] > df['ema_lower_buffer'].iloc[i+1]:
                    # Confirmation: Rejection candle
                    if next_candle['close'] > next_candle['open']:
                         signals.append({
                            'type': 'BUY',
                            'strategy': self.strategy_name,
                            'symbol': symbol,
                            'price': next_candle['close'],
                            'timestamp': next_candle.name,
                            'reason': "Mitigation of Bullish FVG with Trend"
                        })
                        
            # Bearish FVG: Low[i-2] > High[i]
            if df['low'].iloc[i-2] > df['high'].iloc[i]:
                fvg_top = df['low'].iloc[i-2]
                fvg_bottom = df['high'].iloc[i]
                
                # Check if the *next* candle (i+1) mitigates this FVG
                next_candle = df.iloc[i+1]
                # Trend filter: Allow sells if price is not too far above the EMA
                if fvg_bottom <= next_candle['high'] <= fvg_top and next_candle['close'] < df['ema_upper_buffer'].iloc[i+1]:
                    # Confirmation: Rejection candle
                    if next_candle['close'] < next_candle['open']:
                         signals.append({
                            'type': 'SELL',
                            'strategy': self.strategy_name,
                            'symbol': symbol,
                            'price': next_candle['close'],
                            'timestamp': next_candle.name,
                            'reason': "Mitigation of Bearish FVG with Trend"
                        })

        # Remove duplicates
        if not signals:
            return []
        
        unique_signals = pd.DataFrame(signals).drop_duplicates(subset=['timestamp']).to_dict('records')
        return unique_signals
