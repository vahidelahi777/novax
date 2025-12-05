"""
Test script to validate the Backtester logic with a set of predefined fake signals.
"""
import asyncio
import pandas as pd
from datetime import datetime, timedelta
import os
import sys

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.backtester import Backtester
from app.strategies.strategy_manager import StrategyManager
from app.config import APIConfig

async def main():
    """Main function to run the backtester logic test."""
    print("--- Running Backtester Logic Test with Fake Signals ---")

    # 1. Create a predictable, fake historical dataset
    base_time = datetime(2025, 1, 1, 10, 0)
    data = []
    price = 2000.0
    # Price moves up from 2000 to 2030, then down to 1970
    for i in range(60): 
        ts = base_time + timedelta(minutes=i * 5)
        open_p = price
        high_p = open_p + 2.0
        low_p = open_p - 2.0
        # First 30 candles go up, next 30 go down
        if i < 30:
            close_p = open_p + 1.0
        else:
            close_p = open_p - 2.0
        price = close_p
        data.append({'timestamp': ts, 'open': open_p, 'high': high_p, 'low': low_p, 'close': close_p, 'volume': 100})
    
    fake_historical_data = pd.DataFrame(data)
    print(f"Generated {len(fake_historical_data)} fake data points.")

    # 2. Create 5 fake signals to test different scenarios
    # TP/SL is 50/25 pips (5.0 / 2.5 points for XAU/USD)
    fake_signals = [
        # Signal 1: BUY that should hit Take Profit
        {'type': 'BUY', 'strategy': 'Fake_Strategy', 'symbol': 'XAU/USD', 'price': 2002.0, 'timestamp': base_time + timedelta(minutes=10)},
        
        # Signal 2: BUY that should hit Stop Loss
        {'type': 'BUY', 'strategy': 'Fake_Strategy', 'symbol': 'XAU/USD', 'price': 2025.0, 'timestamp': base_time + timedelta(minutes=130)},
        
        # Signal 3: SELL that should hit Take Profit
        {'type': 'SELL', 'strategy': 'Fake_Strategy', 'symbol': 'XAU/USD', 'price': 2028.0, 'timestamp': base_time + timedelta(minutes=160)},

        # Signal 4: SELL that should hit Stop Loss
        {'type': 'SELL', 'strategy': 'Fake_Strategy', 'symbol': 'XAU/USD', 'price': 2005.0, 'timestamp': base_time + timedelta(minutes=20)},

        # Signal 5: BUY that is still open at the end of the data
        {'type': 'BUY', 'strategy': 'Fake_Strategy', 'symbol': 'XAU/USD', 'price': 1975.0, 'timestamp': base_time + timedelta(minutes=290)},
    ]
    print(f"Generated {len(fake_signals)} fake signals for testing.")

    # 3. Setup and run the backtester
    strategy_manager = StrategyManager({})
    
    # We don't need a real API key for this test
    backtester = Backtester(
        strategy_manager=strategy_manager,
        api_key="FAKE_KEY",
        symbol="XAU/USD",
        interval="5min",
        start_date="",
        end_date=""
    )
    
    # Manually set the historical data
    backtester.historical_data = fake_historical_data
    
    # Run the simulation with the fake signals
    trades = backtester.run(tp_pips=50.0, sl_pips=25.0, predefined_signals=fake_signals)
    
    # 4. Analyze the results
    if trades is not None and not trades.empty:
        backtester.analyze_results(trades)
    else:
        print("No trades were generated from the fake signals.")

if __name__ == "__main__":
    asyncio.run(main())
