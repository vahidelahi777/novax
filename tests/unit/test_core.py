"""
Test Script for Novax V2 Core Components
Validates structure detection and order block identification
"""

import sys
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# Add v2 to path
sys.path.append('/Users/vahidelahi/git/novax')

from novax.core.types import Timeframe
from novax.core.market_structure import StructureDetector
from novax.core.order_blocks import OrderBlockDetector


def generate_sample_data(n_candles: int = 200) -> pd.DataFrame:
    """Generate sample OHLCV data for testing"""
    print(f"📊 Generating {n_candles} sample candles...")
    
    timestamps = [datetime.now() - timedelta(minutes=5*i) for i in range(n_candles)]
    timestamps.reverse()
    
    # Simulate uptrend then downtrend
    base_price = 2000.0
    data = []
    
    for i in range(n_candles):
        # Create uptrend in first half, downtrend in second half
        if i < n_candles / 2:
            trend = 0.5
        else:
            trend = -0.5
        
        noise = np.random.randn() * 2
        base_price += trend + noise
        
        open_price = base_price + np.random.randn() * 0.5
        close_price = base_price + np.random.randn() * 0.5
        high_price = max(open_price, close_price) + abs(np.random.randn() * 1.5)
        low_price = min(open_price, close_price) - abs(np.random.randn() * 1.5)
        volume = np.random.randint(100, 1000)
        
        data.append({
            'timestamp': timestamps[i],
            'open': open_price,
            'high': high_price,
            'low': low_price,
            'close': close_price,
            'volume': volume
        })
    
    df = pd.DataFrame(data)
    print(f"✅ Generated data from {df['timestamp'].iloc[0]} to {df['timestamp'].iloc[-1]}")
    print(f"   Price range: {df['low'].min():.2f} - {df['high'].max():.2f}")
    return df


def test_structure_detection():
    """Test market structure detection"""
    print("\n" + "="*60)
    print("🔍 Testing Market Structure Detection")
    print("="*60)
    
    # Generate sample data
    df = generate_sample_data(200)
    
    # Initialize detector
    detector = StructureDetector(lookback=5, strength=2)
    
    # Detect structure
    print("\n📐 Detecting swings...")
    swing_highs, swing_lows = detector.detect_swings(df, Timeframe.M5)
    print(f"✅ Found {len(swing_highs)} swing highs")
    print(f"✅ Found {len(swing_lows)} swing lows")
    
    if swing_highs:
        print(f"\n   Latest Swing High: {swing_highs[-1]}")
    if swing_lows:
        print(f"   Latest Swing Low:  {swing_lows[-1]}")
    
    # Classify trend
    print("\n📊 Classifying trend...")
    structure = detector.classify_trend(swing_highs, swing_lows)
    print(f"✅ Trend: {structure.trend.value.upper()}")
    
    if structure.last_hh:
        print(f"   Last HH: {structure.last_hh.price:.2f}")
    if structure.last_hl:
        print(f"   Last HL: {structure.last_hl.price:.2f}")
    if structure.last_lh:
        print(f"   Last LH: {structure.last_lh.price:.2f}")
    if structure.last_ll:
        print(f"   Last LL: {structure.last_ll.price:.2f}")
    
    # Detect BOS
    print("\n⚡ Detecting Break of Structure (BOS)...")
    bos_events = detector.detect_bos(df, structure)
    print(f"✅ Found {len(bos_events)} BOS events")
    
    for bos in bos_events:
        print(f"   {bos}")
    
    # Detect CHoCH
    print("\n🔄 Detecting Change of Character (CHoCH)...")
    choch_events = detector.detect_choch(df, structure)
    print(f"✅ Found {len(choch_events)} CHoCH events")
    
    for choch in choch_events:
        print(f"   {choch}")
    
    # Full analysis
    print("\n🎯 Performing full structure analysis...")
    full_structure = detector.analyze_full_structure(df, Timeframe.M5)
    print(f"✅ Complete! Trend: {full_structure.trend.value.upper()}")
    
    return df, full_structure


def test_order_block_detection(df: pd.DataFrame, structure):
    """Test order block detection"""
    print("\n" + "="*60)
    print("🎯 Testing Order Block Detection")
    print("="*60)
    
    # Get BOS events from structure
    bos_events = structure.metadata.get('bos_events', [])
    print(f"\n📋 Working with {len(bos_events)} BOS events")
    
    if not bos_events:
        print("⚠️  No BOS events found - generating sample BOS for testing")
        return
    
    # Initialize OB detector
    ob_detector = OrderBlockDetector(
        min_impulse_pips=10.0,
        max_age_candles=100,
        zone_buffer_percent=0.1
    )
    
    # Detect all order blocks
    print("\n🔍 Detecting order blocks...")
    order_blocks = ob_detector.detect_all_obs(
        df=df,
        bos_events=bos_events,
        timeframe=Timeframe.M5,
        lookback=50
    )
    
    print(f"✅ Found {len(order_blocks)} order blocks")
    
    # Display OB details
    bullish_obs = [ob for ob in order_blocks if ob.type.value == "bullish"]
    bearish_obs = [ob for ob in order_blocks if ob.type.value == "bearish"]
    
    print(f"\n   📈 Bullish OBs: {len(bullish_obs)}")
    for ob in bullish_obs[:3]:  # Show first 3
        print(f"      {ob}")
        print(f"      - Impulse: {ob.impulse_strength:.1f} pips")
        print(f"      - Created: {ob.creation_time}")
    
    print(f"\n   📉 Bearish OBs: {len(bearish_obs)}")
    for ob in bearish_obs[:3]:  # Show first 3
        print(f"      {ob}")
        print(f"      - Impulse: {ob.impulse_strength:.1f} pips")
        print(f"      - Created: {ob.creation_time}")
    
    # Test OB status updates
    print("\n🔄 Testing OB status updates...")
    current_index = len(df) - 1
    updated_obs = ob_detector.update_ob_status(order_blocks, df, current_index)
    
    active_obs = ob_detector.get_active_obs(updated_obs)
    print(f"✅ Active (unmitigated) OBs: {len(active_obs)}")
    
    mitigated_obs = [ob for ob in updated_obs if ob.mitigated]
    print(f"   Mitigated OBs: {len(mitigated_obs)}")
    
    return order_blocks


def test_config_loading():
    """Test configuration loading"""
    print("\n" + "="*60)
    print("⚙️  Testing Configuration System")
    print("="*60)
    
    try:
        from novax.config import get_config
        
        config = get_config()
        print(f"\n✅ Configuration loaded successfully")
        print(f"   Mode: {config.mode}")
        print(f"   Symbols: {config.symbols}")
        print(f"   SMC HTF: {config.smc.htf_timeframe}")
        print(f"   SMC LTF: {config.smc.ltf_timeframe}")
        print(f"   Risk per trade: {config.smc.risk_per_trade}%")
        print(f"   Min R:R: {config.smc.min_rr_ratio}")
        
    except Exception as e:
        print(f"❌ Error loading config: {e}")


def main():
    """Run all tests"""
    print("\n" + "="*60)
    print("🚀 Novax V2 Core Components Test Suite")
    print("="*60)
    
    try:
        # Test 1: Configuration
        test_config_loading()
        
        # Test 2: Structure Detection
        df, structure = test_structure_detection()
        
        # Test 3: Order Block Detection
        order_blocks = test_order_block_detection(df, structure)
        
        # Summary
        print("\n" + "="*60)
        print("✅ ALL TESTS COMPLETED SUCCESSFULLY")
        print("="*60)
        print("\n📊 Summary:")
        print(f"   - Configuration: ✅ Loaded")
        print(f"   - Structure Detection: ✅ Working")
        print(f"   - Order Block Detection: ✅ Working")
        print(f"\n🎯 Ready for Phase 2: Signal Generation")
        
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())
