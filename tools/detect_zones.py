#!/usr/bin/env python3
"""
Simple Supply/Demand Zone Detector (No dependencies)
Detects Order Blocks for XAU/USD using pure Python
"""

import json
import urllib.request
import urllib.parse
from datetime import datetime
from typing import List, Dict, Tuple


def fetch_gold_data(api_key: str, interval: str = "1h", count: int = 500) -> List[Dict]:
    """Fetch Gold data from Twelve Data API"""
    
    base_url = "https://api.twelvedata.com/time_series"
    params = {
        "symbol": "XAU/USD",
        "interval": interval,
        "outputsize": count,
        "apikey": api_key,
        "format": "JSON",
        "timezone": "UTC"
    }
    
    url = f"{base_url}?{urllib.parse.urlencode(params)}"
    
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            data = json.loads(response.read().decode())
            
        if "values" not in data:
            return []
        
        # Convert and sort
        candles = []
        for item in reversed(data["values"]):  # Reverse to get oldest first
            candles.append({
                'timestamp': item['datetime'],
                'open': float(item['open']),
                'high': float(item['high']),
                'low': float(item['low']),
                'close': float(item['close'])
            })
        
        return candles
        
    except Exception as e:
        print(f"   ❌ Error fetching data: {e}")
        return []


def find_swing_highs(candles: List[Dict], lookback: int = 15) -> List[int]:
    """Find swing high indices"""
    swing_highs = []
    
    for i in range(lookback, len(candles) - lookback):
        high = candles[i]['high']
        
        is_swing = True
        for j in range(1, lookback + 1):
            if candles[i - j]['high'] >= high or candles[i + j]['high'] >= high:
                is_swing = False
                break
        
        if is_swing:
            swing_highs.append(i)
    
    return swing_highs


def find_swing_lows(candles: List[Dict], lookback: int = 15) -> List[int]:
    """Find swing low indices"""
    swing_lows = []
    
    for i in range(lookback, len(candles) - lookback):
        low = candles[i]['low']
        
        is_swing = True
        for j in range(1, lookback + 1):
            if candles[i - j]['low'] <= low or candles[i + j]['low'] <= low:
                is_swing = False
                break
        
        if is_swing:
            swing_lows.append(i)
    
    return swing_lows


def create_supply_zones(candles: List[Dict], swing_highs: List[int], threshold_pct: float = 0.1) -> List[Dict]:
    """Create supply zones from swing highs"""
    zones = []
    
    for idx in swing_highs:
        high = candles[idx]['high']
        low = high * (1 - threshold_pct / 100)
        
        # Count touches
        touches = 0
        last_touch_idx = idx
        
        for i in range(idx + 1, len(candles)):
            if low <= candles[i]['high'] <= high:
                touches += 1
                last_touch_idx = i
        
        zones.append({
            'type': 'SUPPLY',
            'high': high,
            'low': low,
            'mid': (high + low) / 2,
            'created_at': candles[idx]['timestamp'],
            'created_idx': idx,
            'last_touch_idx': last_touch_idx,
            'touches': touches,
            'strength': (high - low) * 10000
        })
    
    return zones


def create_demand_zones(candles: List[Dict], swing_lows: List[int], threshold_pct: float = 0.1) -> List[Dict]:
    """Create demand zones from swing lows"""
    zones = []
    
    for idx in swing_lows:
        low = candles[idx]['low']
        high = low * (1 + threshold_pct / 100)
        
        # Count touches
        touches = 0
        last_touch_idx = idx
        
        for i in range(idx + 1, len(candles)):
            if low <= candles[i]['low'] <= high:
                touches += 1
                last_touch_idx = i
        
        zones.append({
            'type': 'DEMAND',
            'high': high,
            'low': low,
            'mid': (high + low) / 2,
            'created_at': candles[idx]['timestamp'],
            'created_idx': idx,
            'last_touch_idx': last_touch_idx,
            'touches': touches,
            'strength': (high - low) * 10000
        })
    
    return zones


def filter_near_price(zones: List[Dict], current_price: float, max_distance_pct: float = 3.0) -> List[Dict]:
    """Filter zones near current price"""
    near_zones = []
    
    for zone in zones:
        distance_pct = abs((zone['mid'] - current_price) / current_price) * 100
        
        if distance_pct <= max_distance_pct:
            zone['distance_pct'] = distance_pct
            zone['distance_pips'] = (zone['mid'] - current_price) * 10000
            near_zones.append(zone)
    
    # Sort by distance
    near_zones.sort(key=lambda x: x['distance_pct'])
    
    return near_zones


def main():
    """Main execution"""
    
    api_key = "d44b267100834b42b5e9f55ed7e70fd3"
    
    print("=" * 100)
    print("🔍 SUPPLY & DEMAND ZONE DETECTOR - XAU/USD (Gold)")
    print("=" * 100)
    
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
        
        candles = fetch_gold_data(api_key, interval, count)
        
        if not candles:
            print(f"   ❌ No data")
            continue
        
        if current_price is None:
            current_price = candles[-1]['close']
        
        print(f"   ✅ Loaded {len(candles)} candles")
        print(f"   📅 {candles[0]['timestamp']} → {candles[-1]['timestamp']}")
        
        # Find swings
        swing_highs = find_swing_highs(candles, lookback=15)
        swing_lows = find_swing_lows(candles, lookback=15)
        
        # Create zones
        supply = create_supply_zones(candles, swing_highs)
        demand = create_demand_zones(candles, swing_lows)
        
        # Tag timeframe
        for z in supply:
            z['timeframe'] = tf_name
        for z in demand:
            z['timeframe'] = tf_name
        
        all_supply.extend(supply)
        all_demand.extend(demand)
        
        print(f"   📦 Found: {len(supply)} Supply + {len(demand)} Demand zones")
    
    # Display results
    print("\n" + "=" * 100)
    print(f"💰 CURRENT PRICE: {current_price:.2f}")
    print("=" * 100)
    
    # Active zones
    active_supply = filter_near_price(all_supply, current_price, max_distance_pct=3.0)
    active_demand = filter_near_price(all_demand, current_price, max_distance_pct=3.0)
    
    # SUPPLY ZONES
    print("\n🔴 SUPPLY ZONES (Resistance - Short Opportunities):")
    print("-" * 100)
    
    if active_supply:
        for i, zone in enumerate(active_supply[:10], 1):
            freshness = "✨ FRESH" if zone['touches'] == 0 else f"🔄 Used {zone['touches']}x"
            print(f"\n{i}. 🔴 [{zone['timeframe']}] {freshness}")
            print(f"   Zone Range: {zone['low']:.2f} ━━━━━ {zone['high']:.2f}")
            print(f"   Distance: {zone['distance_pct']:.2f}% ({zone['distance_pips']:+.0f} pips)")
            print(f"   Created: {zone['created_at']}")
            print(f"   Zone Strength: {zone['strength']:.1f} pips")
    else:
        print("   ⚠️  No supply zones within 3% of current price")
    
    # DEMAND ZONES
    print("\n🟢 DEMAND ZONES (Support - Long Opportunities):")
    print("-" * 100)
    
    if active_demand:
        for i, zone in enumerate(active_demand[:10], 1):
            freshness = "✨ FRESH" if zone['touches'] == 0 else f"🔄 Used {zone['touches']}x"
            print(f"\n{i}. 🟢 [{zone['timeframe']}] {freshness}")
            print(f"   Zone Range: {zone['low']:.2f} ━━━━━ {zone['high']:.2f}")
            print(f"   Distance: {zone['distance_pct']:.2f}% ({zone['distance_pips']:+.0f} pips)")
            print(f"   Created: {zone['created_at']}")
            print(f"   Zone Strength: {zone['strength']:.1f} pips")
    else:
        print("   ⚠️  No demand zones within 3% of current price")
    
    # Summary
    print("\n" + "=" * 100)
    print("📊 SUMMARY STATISTICS")
    print("=" * 100)
    print(f"\n🔴 Total Supply Zones: {len(all_supply)}")
    print(f"🟢 Total Demand Zones: {len(all_demand)}")
    print(f"🎯 Active Near Price (±3%):")
    print(f"   • {len(active_supply)} Supply zones above")
    print(f"   • {len(active_demand)} Demand zones below")
    
    # Market bias
    if len(active_supply) > len(active_demand) * 1.5:
        print(f"\n⚖️  MARKET BIAS: 📉 BEARISH")
        print(f"   Heavy resistance above, potential for shorts")
    elif len(active_demand) > len(active_supply) * 1.5:
        print(f"\n⚖️  MARKET BIAS: 📈 BULLISH")
        print(f"   Strong support below, potential for longs")
    else:
        print(f"\n⚖️  MARKET BIAS: ⚖️  BALANCED")
        print(f"   Equal supply and demand, range-bound market")
    
    # Trading suggestions
    print("\n💡 TRADING SUGGESTIONS:")
    print("-" * 100)
    
    if active_supply:
        nearest_supply = active_supply[0]
        print(f"\n🔴 Nearest Supply: {nearest_supply['low']:.2f} - {nearest_supply['high']:.2f}")
        print(f"   Strategy: Watch for rejection → potential SHORT")
        print(f"   Entry: {nearest_supply['high']:.2f}")
        print(f"   Stop: {nearest_supply['high'] + (nearest_supply['high'] * 0.001):.2f}")
        print(f"   Target: {current_price - (nearest_supply['high'] - current_price):.2f}")
    
    if active_demand:
        nearest_demand = active_demand[0]
        print(f"\n🟢 Nearest Demand: {nearest_demand['low']:.2f} - {nearest_demand['high']:.2f}")
        print(f"   Strategy: Watch for bounce → potential LONG")
        print(f"   Entry: {nearest_demand['low']:.2f}")
        print(f"   Stop: {nearest_demand['low'] - (nearest_demand['low'] * 0.001):.2f}")
        print(f"   Target: {current_price + (current_price - nearest_demand['low']):.2f}")
    
    print("\n" + "=" * 100)
    print(f"⏰ Analysis completed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 100 + "\n")


if __name__ == "__main__":
    main()
