#!/usr/bin/env python3
"""
Simple Order Block Detector
Detects Supply/Demand zones without requiring BOS
Based on price action patterns similar to TradingView indicators
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pandas as pd
import numpy as np
from datetime import datetime
from typing import List, Tuple, Dict
import requests


def get_gold_data(api_key: str, interval: str = "1h", count: int = 500) -> pd.DataFrame:
    """Fetch Gold (XAU/USD) data from Twelve Data"""
    url = "https://api.twelvedata.com/time_series"
    
    params = {
        "symbol": "XAU/USD",
        "interval": interval,
        "outputsize": count,
        "apikey": api_key,
        "format": "JSON",
        "timezone": "UTC"
    }
    
    response = requests.get(url, params=params, timeout=30)
    data = response.json()
    
    if "values" not in data:
        return pd.DataFrame()
    
    df = pd.DataFrame(data["values"])
    df['datetime'] = pd.to_datetime(df['datetime'])
    df['open'] = df['open'].astype(float)
    df['high'] = df['high'].astype(float)
    df['low'] = df['low'].astype(float)
    df['close'] = df['close'].astype(float)
    df['volume'] = df.get('volume', 0)
    
    df = df.sort_values('datetime').reset_index(drop=True)
    df = df.rename(columns={'datetime': 'timestamp'})
    
    return df


def detect_supply_demand_zones(
    df: pd.DataFrame,
    lookback: int = 20,
    min_touches: int = 1,
    zone_threshold_pct: float = 0.05
) -> Tuple[List[Dict], List[Dict]]:
    """
    Detect supply and demand zones based on swing points
    
    Args:
        df: OHLC DataFrame
        lookback: Lookback period for swing detection
        min_touches: Minimum touches to confirm zone
        zone_threshold_pct: Zone size as % of price
        
    Returns:
        (supply_zones, demand_zones)
    """
    
    supply_zones = []
    demand_zones = []
    
    # Find swing highs (resistance/supply)
    for i in range(lookback, len(df) - lookback):
        high = df['high'].iloc[i]
        
        # Check if it's a swing high
        is_swing_high = True
        for j in range(1, lookback + 1):
            if df['high'].iloc[i - j] >= high or df['high'].iloc[i + j] >= high:
                is_swing_high = False
                break
        
        if is_swing_high:
            # Create supply zone
            zone_high = high
            zone_low = high * (1 - zone_threshold_pct / 100)
            
            # Check how many times price touched this zone
            touches = 0
            last_touch_idx = i
            
            for j in range(i + 1, len(df)):
                if zone_low <= df['high'].iloc[j] <= zone_high:
                    touches += 1
                    last_touch_idx = j
            
            if touches >= min_touches:
                supply_zones.append({
                    'type': 'SUPPLY',
                    'high': zone_high,
                    'low': zone_low,
                    'created_at': df['timestamp'].iloc[i],
                    'last_touch': df['timestamp'].iloc[last_touch_idx],
                    'touches': touches,
                    'strength': (zone_high - zone_low) * 10000,  # in pips
                    'index': i
                })
    
    # Find swing lows (support/demand)
    for i in range(lookback, len(df) - lookback):
        low = df['low'].iloc[i]
        
        # Check if it's a swing low
        is_swing_low = True
        for j in range(1, lookback + 1):
            if df['low'].iloc[i - j] <= low or df['low'].iloc[i + j] <= low:
                is_swing_low = False
                break
        
        if is_swing_low:
            # Create demand zone
            zone_low = low
            zone_high = low * (1 + zone_threshold_pct / 100)
            
            # Check how many times price touched this zone
            touches = 0
            last_touch_idx = i
            
            for j in range(i + 1, len(df)):
                if zone_low <= df['low'].iloc[j] <= zone_high:
                    touches += 1
                    last_touch_idx = j
            
            if touches >= min_touches:
                demand_zones.append({
                    'type': 'DEMAND',
                    'high': zone_high,
                    'low': zone_low,
                    'created_at': df['timestamp'].iloc[i],
                    'last_touch': df['timestamp'].iloc[last_touch_idx],
                    'touches': touches,
                    'strength': (zone_high - zone_low) * 10000,  # in pips
                    'index': i
                })
    
    return supply_zones, demand_zones


def filter_active_zones(zones: List[Dict], current_price: float, max_distance_pct: float = 5.0) -> List[Dict]:
    """Filter zones that are near current price"""
    active = []
    
    for zone in zones:
        distance_pct = abs(((zone['high'] + zone['low']) / 2 - current_price) / current_price) * 100
        
        if distance_pct <= max_distance_pct:
            zone['distance_pct'] = distance_pct
            active.append(zone)
    
    # Sort by distance
    active.sort(key=lambda x: x['distance_pct'])
    
    return active


def main():
    """Main execution"""
    
    # Get API key from environment or use default
    api_key = os.getenv("TWELVE_DATA_API_KEY", "d44b267100834b42b5e9f55ed7e70fd3")
    
    print("=" * 100)
    print("🔍 SUPPLY & DEMAND ZONE DETECTOR - XAU/USD (Gold)")
    print("=" * 100)
    
    # Fetch data for multiple timeframes
    timeframes = [
        ("1 Hour", "1h", 500),
        ("15 Minutes", "15min", 500),
        ("5 Minutes", "5min", 500)
    ]
    
    all_supply = []
    all_demand = []
    current_price = None
    
    for tf_name, interval, count in timeframes:
        print(f"\n📡 Fetching {tf_name} data...")
        df = get_gold_data(api_key, interval, count)
        
        if df.empty:
            print(f"   ❌ No data for {tf_name}")
            continue
        
        if current_price is None:
            current_price = float(df['close'].iloc[-1])
        
        print(f"   ✅ Loaded {len(df)} candles")
        print(f"   📅 Range: {df['timestamp'].iloc[0]} → {df['timestamp'].iloc[-1]}")
        
        # Detect zones
        supply, demand = detect_supply_demand_zones(
            df,
            lookback=15,  # Reduced for more zones
            min_touches=0,  # Allow fresh zones
            zone_threshold_pct=0.1
        )
        
        # Tag with timeframe
        for zone in supply:
            zone['timeframe'] = tf_name
        for zone in demand:
            zone['timeframe'] = tf_name
        
        all_supply.extend(supply)
        all_demand.extend(demand)
        
        print(f"   📦 Found: {len(supply)} Supply + {len(demand)} Demand zones")
    
    # Display results
    print("\n" + "=" * 100)
    print(f"💰 CURRENT PRICE: {current_price:.5f}")
    print("=" * 100)
    
    # Active supply zones
    active_supply = filter_active_zones(all_supply, current_price, max_distance_pct=3.0)
    
    print("\n🔴 SUPPLY ZONES (Resistance/Short Opportunities):")
    print("-" * 100)
    
    if active_supply:
        for i, zone in enumerate(active_supply[:10], 1):
            freshness = "✨ FRESH" if zone['touches'] == 0 else f"Used ({zone['touches']}x)"
            print(f"\n{i}. 🔴 {zone['timeframe']} - {freshness}")
            print(f"   Zone: {zone['low']:.2f} ━━━ {zone['high']:.2f}")
            print(f"   Distance: {zone['distance_pct']:.2f}% ({(((zone['high'] + zone['low'])/2 - current_price) * 10000):.0f} pips)")
            print(f"   Created: {zone['created_at'].strftime('%Y-%m-%d %H:%M')}")
            print(f"   Strength: {zone['strength']:.1f} pips")
    else:
        print("   No supply zones near current price")
    
    # Active demand zones
    active_demand = filter_active_zones(all_demand, current_price, max_distance_pct=3.0)
    
    print("\n🟢 DEMAND ZONES (Support/Long Opportunities):")
    print("-" * 100)
    
    if active_demand:
        for i, zone in enumerate(active_demand[:10], 1):
            freshness = "✨ FRESH" if zone['touches'] == 0 else f"Used ({zone['touches']}x)"
            print(f"\n{i}. 🟢 {zone['timeframe']} - {freshness}")
            print(f"   Zone: {zone['low']:.2f} ━━━ {zone['high']:.2f}")
            print(f"   Distance: {zone['distance_pct']:.2f}% ({(((zone['high'] + zone['low'])/2 - current_price) * 10000):.0f} pips)")
            print(f"   Created: {zone['created_at'].strftime('%Y-%m-%d %H:%M')}")
            print(f"   Strength: {zone['strength']:.1f} pips")
    else:
        print("   No demand zones near current price")
    
    # Summary statistics
    print("\n" + "=" * 100)
    print("📊 SUMMARY")
    print("=" * 100)
    print(f"\n🔴 Total Supply Zones: {len(all_supply)}")
    print(f"🟢 Total Demand Zones: {len(all_demand)}")
    print(f"🎯 Active Near Price (±3%): {len(active_supply)} Supply / {len(active_demand)} Demand")
    
    # Market bias
    if len(active_supply) > len(active_demand) * 1.5:
        print(f"\n⚖️  Market Bias: BEARISH (More resistance above)")
    elif len(active_demand) > len(active_supply) * 1.5:
        print(f"\n⚖️  Market Bias: BULLISH (More support below)")
    else:
        print(f"\n⚖️  Market Bias: BALANCED")
    
    print("\n" + "=" * 100)
    print(f"Analysis completed at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 100 + "\n")


if __name__ == "__main__":
    main()
