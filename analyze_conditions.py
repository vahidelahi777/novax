#!/usr/bin/env python3
"""
Analyze current market conditions for signal generation
"""

import sys
import pandas as pd
sys.path.insert(0, '/app')

from app.database import DatabaseManager
from app.config import PostgresConfig
from app.signal_generator import SignalGenerator
from app.indicators import TechnicalIndicators

def analyze_current_conditions():
    print("🔍 Analyzing current market conditions for XAU/USD...")
    print("=" * 60)

    try:
        # Get database connection
        config = PostgresConfig.from_env()
        db = DatabaseManager(
            host=config.host,
            port=config.port,
            database=config.database,
            user=config.user,
            password=config.password
        )

        # Get recent market data
        market_data = db.get_market_data_for_ml('XAU/USD', days_back=1)

        # Normalize column names (DB uses *_price) and ensure required fields exist
        if market_data.empty:
            print("❌ Not enough market data")
            return

        # Lowercase all columns for robustness
        market_data.columns = [c.lower() for c in market_data.columns]

        # Map possible source columns to required names
        col_map = {
            "open_price": "open",
            "high_price": "high",
            "low_price": "low",
            "close_price": "close",
            "open": "open",
            "high": "high",
            "low": "low",
            "close": "close",
        }
        for src, dst in col_map.items():
            if src in market_data.columns:
                market_data[dst] = market_data[src]

        # Set index if timestamp present
        ts_col = next((c for c in ["timestamp", "time", "datetime", "date"] if c in market_data.columns), None)
        if ts_col:
            market_data = market_data.set_index(ts_col)

        missing = {"open", "high", "low", "close"} - set(market_data.columns)
        if len(market_data) < 100 or missing:
            print(f"❌ Not enough market data or missing columns: {', '.join(sorted(missing))}")
            return

        print(f"📊 Data points: {len(market_data)}")
        print(f"📅 Time range: {market_data.index.min()} to {market_data.index.max()}")

        # Initialize components
        indicators = TechnicalIndicators()
        signal_gen = SignalGenerator()

        # Calculate indicators
        close = market_data['close']
        high = market_data['high']
        low = market_data['low']

        ema_50 = indicators.calculate_ema(close, period=50)
        ema_20 = indicators.calculate_ema(close, period=20)
        atr = indicators.calculate_atr(high, low, close)

        # Current values
        current_price = float(close.iloc[-1])
        current_ema50 = float(ema_50.iloc[-1]) if not ema_50.empty else 0
        current_ema20 = float(ema_20.iloc[-1]) if not ema_20.empty else 0
        current_atr = float(atr.iloc[-1]) if not atr.empty else 0

        print("\n💰 Current Market State:")
        print(f"   Price: {current_price:.2f}")
        print(f"   EMA20: {current_ema20:.2f}")
        print(f"   EMA50: {current_ema50:.2f}")
        print(f"   ATR: {current_atr:.2f}")

        # Check Condition 1: Trend Bias
        print("\n📈 Condition 1 - Trend Bias:")
        trend_side = signal_gen._trend_bias(close, ema_20, ema_50)
        if trend_side == "LONG":
            print("   ✅ LONG TREND: Price > EMA50 and EMA20 > EMA50")
        elif trend_side == "SHORT":
            print("   ✅ SHORT TREND: Price < EMA50 and EMA20 < EMA50")
        else:
            print("   ❌ NO TREND: Conditions not met")
            print(f"   Price vs EMA50: {current_price:.2f} vs {current_ema50:.2f}")
            print(f"   EMA20 vs EMA50: {current_ema20:.2f} vs {current_ema50:.2f}")

        if trend_side:
            # Check Condition 2: Liquidity Sweep
            print("\n🌊 Condition 2 - Liquidity Sweep:")
            liquidity = signal_gen._detect_liquidity_swings(market_data, trend_side)
            if liquidity["sweep"]:
                print("   ✅ LIQUIDITY SWEEP detected")
                print(f"   Sweep level: {liquidity.get('level', 'N/A')}")
            else:
                print("   ❌ NO LIQUIDITY SWEEP")
                print("   Need: Recent swing high/low with price breaking through")

            # Check Condition 3: EMA Pullback
            print("\n📉 Condition 3 - EMA50 Pullback:")
            pullback = signal_gen._check_ema_pullback(
                df=market_data,
                trend=trend_side,
                liquidity=liquidity,
                ema50=ema_50,
                atr=atr
            )

            price_distance = abs(current_price - current_ema50)
            max_allowed = signal_gen.risk_config.ema_pullback_atr_factor * current_atr

            print(f"   Price distance from EMA50: {price_distance:.2f}")
            print(f"   Max allowed distance: {max_allowed:.2f}")

            if price_distance <= max_allowed:
                print("   ✅ Price is close enough to EMA50")
                if pullback["valid"]:
                    print("   ✅ BULLISH/BEARISH REJECTION detected")
                else:
                    print("   ❌ NO REJECTION PATTERN")
                    print("   Need: Engulfing candle or rejection wick")
            else:
                print("   ❌ Price too far from EMA50")

        # Overall assessment
        print("\n🎯 OVERALL ASSESSMENT:")
        if trend_side and liquidity.get("sweep") and pullback.get("valid"):
            print("   🟢 ALL CONDITIONS MET - SIGNAL SHOULD BE GENERATED!")
        else:
            print("   🔴 CONDITIONS NOT MET - NO SIGNAL")
            missing = []
            if not trend_side:
                missing.append("Trend")
            if not liquidity.get("sweep"):
                missing.append("Liquidity Sweep")
            if not pullback.get("valid"):
                missing.append("EMA Pullback + Rejection")
            print(f"   Missing: {', '.join(missing)}")

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    analyze_current_conditions()
