#!/usr/bin/env python3
"""
Test script to verify signal generation after fixes
"""

import sys
import logging
from datetime import datetime
import pandas as pd
import numpy as np

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

from app.signal_generator import SignalGenerator
from app.market_data import MarketDataFetcher

def create_test_data_with_setup(bars=150, trend="LONG"):
    """Create synthetic data with a clear signal setup"""
    
    # Create time index
    dates = pd.date_range(end=datetime.now(), periods=bars, freq='5min')
    
    # Generate base price with trend
    if trend == "LONG":
        # Uptrend with pullback
        base = 2000.0
        trend_component = np.linspace(0, 50, bars)
        
        # Add a liquidity sweep (dip below swing low) around bar 120
        price = base + trend_component + np.random.normal(0, 2, bars)
        
        # Create swing low at bar 100
        price[95:105] = price[95:105] - 10
        
        # Liquidity sweep at bar 120 (goes below swing low)
        price[118:122] = price[118:122] - 15
        
        # Recovery and rejection from EMA at bar 130+
        price[125:] = price[125:] + np.linspace(0, 20, bars - 125)
        
    else:  # SHORT
        # Downtrend with pullback
        base = 2100.0
        trend_component = np.linspace(0, -50, bars)
        
        price = base + trend_component + np.random.normal(0, 2, bars)
        
        # Create swing high at bar 100
        price[95:105] = price[95:105] + 10
        
        # Liquidity sweep at bar 120 (goes above swing high)
        price[118:122] = price[118:122] + 15
        
        # Pullback and rejection from EMA at bar 130+
        price[125:] = price[125:] - np.linspace(0, 20, bars - 125)
    
    # Create OHLC from close prices
    close = price
    open_ = close + np.random.normal(0, 1, bars)
    high = np.maximum(open_, close) + np.abs(np.random.normal(0, 2, bars))
    low = np.minimum(open_, close) - np.abs(np.random.normal(0, 2, bars))
    volume = np.random.randint(1000000, 5000000, bars)
    
    # Create DataFrame
    df = pd.DataFrame({
        'open': open_,
        'high': high,
        'low': low,
        'close': close,
        'volume': volume
    }, index=dates)
    
    return df


def test_signal_generation():
    """Test signal generation with both LONG and SHORT setups"""
    
    print("\n" + "="*60)
    print("🧪 Testing Signal Generation After Fixes")
    print("="*60 + "\n")
    
    generator = SignalGenerator()
    
    # Test 1: LONG setup
    print("📊 Test 1: LONG Setup (Bullish Trend)")
    print("-" * 60)
    
    df_long = create_test_data_with_setup(bars=150, trend="LONG")
    analysis_long = generator.analyze_symbol(df_long, "XAU/USD")
    
    if analysis_long:
        signal = analysis_long.get('signal', {})
        sentiment = analysis_long.get('sentiment', {})
        
        print(f"✓ Analysis completed successfully")
        print(f"  Signal Type: {signal.get('type', 'None')}")
        print(f"  Signal Reason: {signal.get('reason', 'N/A')}")
        print(f"  Entry: {signal.get('entry', 'N/A')}")
        print(f"  Stop Loss: {signal.get('stop_loss', 'N/A')}")
        print(f"  TP1: {signal.get('target1', 'N/A')}")
        print(f"  TP2: {signal.get('target2', 'N/A')}")
        print(f"  Risk/Reward: {signal.get('risk_reward', 'N/A')}")
        print(f"  Sentiment: {sentiment.get('overall', 'N/A')}")
        print(f"  Confidence: {sentiment.get('confidence', 'N/A')}")
        
        should_send = generator.should_send_signal(analysis_long)
        print(f"\n  Should Send Signal: {'✅ YES' if should_send else '❌ NO'}")
        
        if should_send:
            msg = generator.generate_signal_message(analysis_long)
            print(f"\n📱 Telegram Message Preview:")
            print("-" * 60)
            print(msg)
    else:
        print("❌ Analysis failed for LONG setup")
    
    print("\n" + "="*60 + "\n")
    
    # Test 2: SHORT setup
    print("📊 Test 2: SHORT Setup (Bearish Trend)")
    print("-" * 60)
    
    df_short = create_test_data_with_setup(bars=150, trend="SHORT")
    analysis_short = generator.analyze_symbol(df_short, "XAU/USD")
    
    if analysis_short:
        signal = analysis_short.get('signal', {})
        sentiment = analysis_short.get('sentiment', {})
        
        print(f"✓ Analysis completed successfully")
        print(f"  Signal Type: {signal.get('type', 'None')}")
        print(f"  Signal Reason: {signal.get('reason', 'N/A')}")
        print(f"  Entry: {signal.get('entry', 'N/A')}")
        print(f"  Stop Loss: {signal.get('stop_loss', 'N/A')}")
        print(f"  TP1: {signal.get('target1', 'N/A')}")
        print(f"  TP2: {signal.get('target2', 'N/A')}")
        print(f"  Risk/Reward: {signal.get('risk_reward', 'N/A')}")
        print(f"  Sentiment: {sentiment.get('overall', 'N/A')}")
        print(f"  Confidence: {sentiment.get('confidence', 'N/A')}")
        
        should_send = generator.should_send_signal(analysis_short)
        print(f"\n  Should Send Signal: {'✅ YES' if should_send else '❌ NO'}")
        
        if should_send:
            msg = generator.generate_signal_message(analysis_short)
            print(f"\n📱 Telegram Message Preview:")
            print("-" * 60)
            print(msg)
    else:
        print("❌ Analysis failed for SHORT setup")
    
    print("\n" + "="*60)
    print("✅ Testing Complete!")
    print("="*60 + "\n")


if __name__ == "__main__":
    try:
        test_signal_generation()
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
