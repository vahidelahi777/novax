#!/usr/bin/env python3
"""
Order Block Analysis Tool
Analyze current Order Blocks and demand/supply zones for Gold (XAU/USD)
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pandas as pd
from datetime import datetime, timedelta
from novax.config.settings import load_config
from novax.data.feed import TwelveDataFeed
from novax.core.market_structure import StructureDetector
from novax.core.order_blocks import OrderBlockDetector
from novax.core.types import Timeframe, OrderBlockType
import asyncio


async def analyze_current_obs():
    """Analyze current Order Blocks for XAU/USD"""
    
    print("=" * 80)
    print("🔍 ORDER BLOCK ANALYSIS - XAU/USD (Gold)")
    print("=" * 80)
    
    # Load config
    config = load_config()
    
    # Initialize data feed
    print("\n📡 Fetching market data...")
    data_feed = TwelveDataFeed(
        api_key=config.market_data.api_key,
        symbols=["XAU/USD"],
        timeframes=[Timeframe.H1, Timeframe.M15, Timeframe.M5],
        use_websocket=False
    )
    
    # Get historical data for multiple timeframes
    h1_data = data_feed.get_historical_data("XAU/USD", "1h", outputsize=500)
    m15_data = data_feed.get_historical_data("XAU/USD", "15min", outputsize=500)
    m5_data = data_feed.get_historical_data("XAU/USD", "5min", outputsize=500)
    
    if h1_data.empty:
        print("❌ No data available")
        return
    
    current_price = float(h1_data['close'].iloc[-1])
    print(f"\n💰 Current Price: {current_price:.5f}")
    print(f"📅 Last Update: {h1_data['timestamp'].iloc[-1]}")
    
    # Initialize detectors
    structure_detector = StructureDetector(lookback=5, strength=2)
    ob_detector = OrderBlockDetector(
        min_impulse_pips=20.0,
        max_age_candles=100,
        zone_buffer_percent=0.1
    )
    
    # Analyze each timeframe
    timeframes = [
        ("1h (HTF)", h1_data, Timeframe.H1),
        ("15min (MTF)", m15_data, Timeframe.M15),
        ("5min (LTF)", m5_data, Timeframe.M5)
    ]
    
    total_bullish = 0
    total_bearish = 0
    
    for tf_name, data, tf_enum in timeframes:
        if data.empty:
            continue
            
        print("\n" + "=" * 80)
        print(f"⏱️  TIMEFRAME: {tf_name}")
        print("=" * 80)
        
        # Analyze structure
        structure = structure_detector.analyze_full_structure(data, tf_enum)
        
        print(f"\n📊 Market Structure:")
        print(f"   Trend: {structure.trend.value.upper()}")
        print(f"   Swing Highs: {len(structure.swing_highs)}")
        print(f"   Swing Lows: {len(structure.swing_lows)}")
        
        # Get BOS events
        bos_events = structure.metadata.get('bos_events', [])
        choch_events = structure.metadata.get('choch_events', [])
        
        print(f"   BOS Events: {len(bos_events)}")
        print(f"   CHoCH Events: {len(choch_events)}")
        
        if not bos_events:
            print("\n⚠️  No BOS detected → No Order Blocks formed")
            continue
        
        # Detect Order Blocks
        all_obs = ob_detector.detect_all_obs(data, bos_events, tf_enum)
        active_obs = ob_detector.get_active_obs(all_obs, current_price)
        
        bullish_obs = [ob for ob in all_obs if ob.type == OrderBlockType.BULLISH]
        bearish_obs = [ob for ob in all_obs if ob.type == OrderBlockType.BEARISH]
        
        total_bullish += len(bullish_obs)
        total_bearish += len(bearish_obs)
        
        print(f"\n📦 Order Blocks:")
        print(f"   Total Bullish (Demand): {len(bullish_obs)}")
        print(f"   Total Bearish (Supply): {len(bearish_obs)}")
        print(f"   Active Near Price: {len(active_obs)}")
        
        # Show details of active OBs
        if active_obs:
            print(f"\n🎯 Active Order Blocks (Near Current Price):")
            for i, ob in enumerate(active_obs[:5], 1):  # Show top 5
                ob_type = "DEMAND 🟢" if ob.type == OrderBlockType.BULLISH else "SUPPLY 🔴"
                distance = abs(current_price - ob.zone_high if ob.type == OrderBlockType.BULLISH else current_price - ob.zone_low)
                distance_pips = distance * 10000
                
                print(f"\n   {i}. {ob_type}")
                print(f"      Zone: {ob.zone_low:.5f} - {ob.zone_high:.5f}")
                print(f"      Formed: {ob.created_at.strftime('%Y-%m-%d %H:%M')}")
                print(f"      Impulse: {ob.impulse_strength:.1f} pips")
                print(f"      Touch Count: {ob.touch_count}")
                print(f"      Distance: {distance_pips:.1f} pips")
                print(f"      Quality: {'Fresh ✨' if ob.touch_count == 0 else 'Used' if ob.touch_count <= 2 else 'Weak'}")
        
        # Show recent BOS
        if bos_events:
            print(f"\n📈 Recent Break of Structure:")
            for bos in bos_events[-3:]:  # Last 3
                bos_type = "BULLISH 🟢" if bos.direction.value == "BUY" else "BEARISH 🔴"
                print(f"   • {bos_type} at {bos.break_price:.5f} (strength: {bos.strength:.1f} pips)")
    
    # Summary
    print("\n" + "=" * 80)
    print("📊 OVERALL SUMMARY")
    print("=" * 80)
    print(f"\n💚 Total DEMAND Zones (Bullish OB): {total_bullish}")
    print(f"❤️  Total SUPPLY Zones (Bearish OB): {total_bearish}")
    
    if total_bullish == 0 and total_bearish == 0:
        print("\n⚠️  No Order Blocks detected!")
        print("   Reason: Market is RANGING without clear BOS")
        print("   Solution: Wait for trending market or adjust parameters")
        
        # Show swing points for ranging market
        print("\n📍 Current Swing Points (Support/Resistance):")
        structure = structure_detector.analyze_full_structure(h1_data, Timeframe.H1)
        
        if structure.swing_highs:
            recent_highs = sorted([sh.price for sh in structure.swing_highs], reverse=True)[:3]
            print(f"\n   Resistance Levels:")
            for i, high in enumerate(recent_highs, 1):
                distance = ((high - current_price) / current_price) * 100
                print(f"   {i}. {high:.5f} ({distance:+.2f}%)")
        
        if structure.swing_lows:
            recent_lows = sorted([sl.price for sl in structure.swing_lows])[:3]
            print(f"\n   Support Levels:")
            for i, low in enumerate(recent_lows, 1):
                distance = ((low - current_price) / current_price) * 100
                print(f"   {i}. {low:.5f} ({distance:+.2f}%)")
    
    else:
        balance = (total_bullish / (total_bullish + total_bearish)) * 100
        print(f"\n⚖️  Market Balance:")
        print(f"   Bullish: {balance:.1f}%")
        print(f"   Bearish: {100-balance:.1f}%")
        
        if balance > 60:
            print(f"   → Market showing BULLISH structure")
        elif balance < 40:
            print(f"   → Market showing BEARISH structure")
        else:
            print(f"   → Market is BALANCED")
    
    print("\n" + "=" * 80)
    print(f"Analysis completed at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    asyncio.run(analyze_current_obs())
