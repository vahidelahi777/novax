#!/usr/bin/env python3
"""
Test Market Data API
Check if TwelveData API is working and returning real data
"""

import sys
import os
sys.path.insert(0, '/app')

from app.market_data import MarketDataFetcher
from app.config import APIConfig

def test_market_data():
    print("🧪 Testing Market Data API...")

    try:
        config = APIConfig.from_env()
        fetcher = MarketDataFetcher(api_key=config.twelve_data_api_key)

        print(f"📊 API Key configured: {bool(config.twelve_data_api_key)}")

        # Test data fetching
        df = fetcher.get_time_series("XAU/USD", interval="5min", outputsize=100)

        if df is not None:
            print(f"✅ Data fetched: {len(df)} records")
            print(f"📅 Date range: {df.index.min()} to {df.index.max()}")
            print(f"💰 Price range: {df['close'].min():.2f} - {df['close'].max():.2f}")
            
            # Check volume data
            if 'volume' in df.columns:
                print(f"📊 Volume available: {df['volume'].sum()}")
            else:
                print("⚠️ No volume data in response")
                
            print(f"🔍 Sample data:")
            print(df.head(3))
        else:
            print("❌ No data returned")

    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    test_market_data()