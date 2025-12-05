from .base_strategy import BaseStrategy
import pandas as pd

class MeanReversionStrategy(BaseStrategy):
    def __init__(self, config):
        super().__init__("Mean Reversion", config)
        self.rsi_period = config.get('rsi_period', 14)
        self.bb_length = config.get('bb_length', 20)
        self.bb_std = config.get('bb_std', 2.0)
        self.rsi_overbought = config.get('rsi_overbought', 70)
        self.rsi_oversold = config.get('rsi_oversold', 30)
        self.ema_trend_len = config.get('ema_trend', 200)

    def analyze(self, data: pd.DataFrame, symbol: str):
        if len(data) < self.bb_length or len(data) < self.ema_trend_len:
            return []

        df = data.copy()
        
        bbl_col, bbm_col, bbu_col = 'BBL_20_2.0', 'BBM_20_2.0', 'BBU_20_2.0'

        signals = []
        
        # Iterate through the data to find signals
        for i in range(2, len(df)):
            third_last = df.iloc[i-2]
            second_last = df.iloc[i-1]
            last = df.iloc[i]
            
            # Buy Signal:
            # 1. Price touches or breaks below the lower band.
            # 2. RSI is oversold.
            # 3. A bullish confirmation candle appears.
            is_touching_lower = second_last['low'] <= second_last[bbl_col]
            is_rsi_oversold = second_last['RSI_14'] < self.rsi_oversold
            is_bullish_confirmation = last['close'] > last['open'] and last['close'] > second_last['close']
            
            if is_touching_lower and is_rsi_oversold and is_bullish_confirmation:
                signals.append({
                    'type': 'BUY',
                    'strategy': self.strategy_name,
                    'symbol': symbol,
                    'price': last['close'],
                    'timestamp': last.name,
                    'stop_loss': last['low'] * 0.999, # Tighter SL below confirmation candle low
                    'take_profit': last[bbm_col], # Target the middle band
                    'reason': "Mean Reversion: BB Lower Touch + RSI Oversold + Bullish Confirmation"
                })

            # Sell Signal:
            # 1. Price touches or breaks above the upper band.
            # 2. RSI is overbought.
            # 3. A bearish confirmation candle appears.
            is_touching_upper = second_last['high'] >= second_last[bbu_col]
            is_rsi_overbought = second_last['RSI_14'] > self.rsi_overbought
            is_bearish_confirmation = last['close'] < last['open'] and last['close'] < second_last['close']

            if is_touching_upper and is_rsi_overbought and is_bearish_confirmation:
                signals.append({
                    'type': 'SELL',
                    'strategy': self.strategy_name,
                    'symbol': symbol,
                    'price': last['close'],
                    'timestamp': last.name,
                    'stop_loss': last['high'] * 1.001, # Tighter SL above confirmation candle high
                    'take_profit': last[bbm_col], # Target the middle band
                    'reason': "Mean Reversion: BB Upper Touch + RSI Overbought + Bearish Confirmation"
                })
                
        # Remove duplicates that might occur on the same timestamp
        if not signals:
            return []
        
        unique_signals = pd.DataFrame(signals).drop_duplicates(subset=['timestamp']).to_dict('records')
        return unique_signals
