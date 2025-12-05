from .base_strategy import BaseStrategy
import pandas as pd
import pandas_ta as ta

class MeanReversionStrategy(BaseStrategy):
    def __init__(self, config):
        super().__init__("Mean Reversion", config)
        self.rsi_period = config.get('rsi_period', 14)
        self.bb_length = config.get('bb_length', 20)
        self.bb_std = config.get('bb_std', 2.0)
        self.rsi_overbought = config.get('rsi_overbought', 70)
        self.rsi_oversold = config.get('rsi_oversold', 30)

    def analyze(self, data: pd.DataFrame, symbol: str):
        if len(data) < self.bb_length:
            return []

        df = data.copy()
        
        # Calculate Indicators
        df['rsi'] = ta.rsi(df['close'], length=self.rsi_period)
        bb = ta.bbands(df['close'], length=self.bb_length, std=self.bb_std)
        
        # Append BB columns to df
        df = pd.concat([df, bb], axis=1)
        # BB columns are usually named BBL_20_2.0, BBM_20_2.0, BBU_20_2.0
        bbl = df[f'BBL_{self.bb_length}_{self.bb_std}']
        bbu = df[f'BBU_{self.bb_length}_{self.bb_std}']
        
        last_row = df.iloc[-1]
        prev_row = df.iloc[-2]
        
        signals = []
        
        # Buy Signal: Price touches Lower Band AND RSI is Oversold
        if prev_row['low'] <= bbl.iloc[-2] and last_row['rsi'] < self.rsi_oversold:
            # Confirmation: Price starts moving up
            if last_row['close'] > last_row['open']:
                signals.append({
                    'type': 'BUY',
                    'strategy': self.strategy_name,
                    'symbol': symbol,
                    'price': last_row['close'],
                    'stop_loss': last_row['low'] * 0.999, # Just below the low
                    'take_profit': df[f'BBM_{self.bb_length}_{self.bb_std}'].iloc[-1], # Target Middle Band
                    'reason': "Mean Reversion: BB Lower Band + RSI Oversold"
                })

        # Sell Signal: Price touches Upper Band AND RSI is Overbought
        elif prev_row['high'] >= bbu.iloc[-2] and last_row['rsi'] > self.rsi_overbought:
            # Confirmation: Price starts moving down
            if last_row['close'] < last_row['open']:
                signals.append({
                    'type': 'SELL',
                    'strategy': self.strategy_name,
                    'symbol': symbol,
                    'price': last_row['close'],
                    'stop_loss': last_row['high'] * 1.001, # Just above the high
                    'take_profit': df[f'BBM_{self.bb_length}_{self.bb_std}'].iloc[-1], # Target Middle Band
                    'reason': "Mean Reversion: BB Upper Band + RSI Overbought"
                })
                
        return signals
