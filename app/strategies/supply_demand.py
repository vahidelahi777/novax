import pandas as pd
import pandas_ta as ta
from .base_strategy import BaseStrategy

class SupplyDemandStrategy(BaseStrategy):
    def __init__(self, config):
        super().__init__("Supply and Demand Scalping", config)
        self.lookback = config.get('lookback', 50)

    def analyze(self, data: pd.DataFrame, symbol: str):
        if len(data) < self.lookback:
            return None

        df = data.copy()
        
        # Identify Supply and Demand Zones
        # Demand Zone: Strong move up (large green candle) preceded by consolidation
        # Supply Zone: Strong move down (large red candle) preceded by consolidation
        
        # Simplified Logic:
        # 1. Find strong impulse candles (Body > 2 * ATR)
        # 2. The base of these candles is the zone
        
        df['atr'] = ta.atr(df['high'], df['low'], df['close'], length=14)
        df['body'] = abs(df['close'] - df['open'])
        
        last_row = df.iloc[-1]
        
        signal = None
        
        # Look back for zones
        for i in range(len(df) - 20, len(df) - 2):
            candle = df.iloc[i]
            
            # Check for strong bullish impulse
            if candle['close'] > candle['open'] and candle['body'] > 2 * candle['atr']:
                # Demand Zone is the Open of this candle to the Low
                demand_top = candle['open']
                demand_bottom = candle['low']
                
                # Check if current price is testing this zone
                if demand_bottom <= last_row['low'] <= demand_top:
                    if last_row['close'] > last_row['open']: # Rejection
                        signal = {
                            'type': 'BUY',
                            'strategy': self.strategy_name,
                            'symbol': symbol,
                            'price': last_row['close'],
                            'stop_loss': demand_bottom,
                            'take_profit': last_row['close'] + (last_row['close'] - demand_bottom) * 2,
                            'reason': "Demand Zone Retest"
                        }
                        return signal # Return first valid signal
                        
            # Check for strong bearish impulse
            if candle['close'] < candle['open'] and candle['body'] > 2 * candle['atr']:
                # Supply Zone is the Open of this candle to the High
                supply_bottom = candle['open']
                supply_top = candle['high']
                
                # Check if current price is testing this zone
                if supply_bottom <= last_row['high'] <= supply_top:
                    if last_row['close'] < last_row['open']: # Rejection
                        signal = {
                            'type': 'SELL',
                            'strategy': self.strategy_name,
                            'symbol': symbol,
                            'price': last_row['close'],
                            'stop_loss': supply_top,
                            'take_profit': last_row['close'] - (supply_top - last_row['close']) * 2,
                            'reason': "Supply Zone Retest"
                        }
                        return signal

        return signal
