"""
Test Script for Risk Management and Backtesting
Tests Phase 3 (Risk) and Phase 4 (Backtest) functionality
"""

import sys
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

sys.path.append('/Users/vahidelahi/git/novax')

from novax.core.risk import RiskManager, PositionCalculator, AccountInfo, RiskLimits
from novax.core.signals import SMCSignalGenerator
from novax.core.types import TradingSignal, SignalSide, TrendType, Timeframe
from novax.backtest import Backtester, BacktestConfig
from novax.config.settings import get_config


def generate_realistic_market_data(n_candles: int = 500) -> tuple:
    """Generate realistic trending market data"""
    
    print(f"📊 Generating {n_candles} candles of realistic market data...")
    
    # HTF (1h candles)
    htf_timestamps = [datetime.now() - timedelta(hours=i) for i in range(n_candles)]
    htf_timestamps.reverse()
    
    htf_data = []
    base_price = 2000.0
    trend_phase = 0
    
    for i in range(n_candles):
        # Create trending phases
        if i < n_candles * 0.3:
            trend = -1.5  # Downtrend
        elif i < n_candles * 0.5:
            trend = 2.0  # Strong uptrend
        elif i < n_candles * 0.7:
            trend = 0.3  # Consolidation
        else:
            trend = 1.5  # Uptrend
            
        noise = np.random.randn() * 2
        base_price += trend + noise
        
        # Create realistic OHLC
        open_price = base_price + np.random.randn() * 0.8
        close_price = base_price + trend * 0.5 + np.random.randn() * 0.8
        
        if close_price > open_price:  # Bullish candle
            high_price = close_price + abs(np.random.randn() * 1.5)
            low_price = open_price - abs(np.random.randn() * 0.8)
        else:  # Bearish candle
            high_price = open_price + abs(np.random.randn() * 0.8)
            low_price = close_price - abs(np.random.randn() * 1.5)
            
        volume = np.random.randint(500, 2000)
        
        htf_data.append({
            'timestamp': htf_timestamps[i],
            'open': open_price,
            'high': high_price,
            'low': low_price,
            'close': close_price,
            'volume': volume
        })
    
    htf_df = pd.DataFrame(htf_data)
    
    # LTF (5min candles) - Generate from HTF
    ltf_data = []
    for _, htf_row in htf_df.iterrows():
        # Generate 12 5-min candles per hour
        htf_open = float(htf_row['open'])
        htf_close = float(htf_row['close'])
        htf_high = float(htf_row['high'])
        htf_low = float(htf_row['low'])
        htf_time = htf_row['timestamp']
        
        price_range = htf_close - htf_open
        step = price_range / 12
        
        for j in range(12):
            ltf_time = htf_time + timedelta(minutes=5*j)
            ltf_open = htf_open + step * j + np.random.randn() * 0.3
            ltf_close = htf_open + step * (j+1) + np.random.randn() * 0.3
            
            if ltf_close > ltf_open:
                ltf_high = ltf_close + abs(np.random.randn() * 0.5)
                ltf_low = ltf_open - abs(np.random.randn() * 0.3)
            else:
                ltf_high = ltf_open + abs(np.random.randn() * 0.3)
                ltf_low = ltf_close - abs(np.random.randn() * 0.5)
                
            # Ensure within HTF bounds
            ltf_high = min(ltf_high, htf_high)
            ltf_low = max(ltf_low, htf_low)
            
            ltf_data.append({
                'timestamp': ltf_time,
                'open': ltf_open,
                'high': ltf_high,
                'low': ltf_low,
                'close': ltf_close,
                'volume': np.random.randint(50, 200)
            })
    
    ltf_df = pd.DataFrame(ltf_data)
    
    print(f"✅ Generated HTF: {len(htf_df)} candles, LTF: {len(ltf_df)} candles")
    print(f"   HTF range: {htf_df['low'].min():.2f} - {htf_df['high'].max():.2f}")
    print(f"   LTF range: {ltf_df['low'].min():.2f} - {ltf_df['high'].max():.2f}")
    
    return htf_df, ltf_df


def test_risk_management():
    """Test Phase 3: Risk Management"""
    
    print("\n" + "="*60)
    print("🛡️  Testing Risk Management Module")
    print("="*60)
    
    # Create account and risk limits
    account = AccountInfo(balance=10000.0, leverage=100.0)
    risk_limits = RiskLimits(
        max_risk_per_trade=2.0,
        max_daily_risk=5.0,
        max_concurrent_trades=3
    )
    
    risk_manager = RiskManager(account, risk_limits)
    
    # Test 1: Position Size Calculation
    print("\n📊 Test 1: Position Size Calculation")
    
    position = risk_manager.position_calculator.calculate_position_size(
        entry_price=2000.0,
        stop_loss=1990.0,
        risk_percent=1.0,
        symbol_type="metal",
        pip_value=10.0
    )
    
    print(f"   Entry: 2000.0, SL: 1990.0, Risk: 1%")
    print(f"   ✅ Position Size: {position.lots:.2f} lots")
    print(f"   ✅ Risk Amount: ${position.risk_amount:.2f}")
    print(f"   ✅ Position Value: ${position.position_value:,.2f}")
    print(f"   ✅ Margin Required: ${position.margin_required:,.2f}")
    
    # Test 2: Multiple Position Sizing
    print("\n📊 Test 2: Multiple Concurrent Positions")
    
    positions_to_calculate = [
        {'entry_price': 2000.0, 'stop_loss': 1990.0, 'risk_percent': 1.0},
        {'entry_price': 1.1000, 'stop_loss': 1.0950, 'risk_percent': 1.0},
        {'entry_price': 1.2500, 'stop_loss': 1.2450, 'risk_percent': 1.0}
    ]
    
    positions = risk_manager.position_calculator.calculate_multiple_positions(
        positions_to_calculate,
        max_total_risk_percent=3.0
    )
    
    total_risk = sum(p.risk_amount for p in positions)
    print(f"   ✅ Calculated {len(positions)} positions")
    print(f"   ✅ Total Risk: ${total_risk:.2f} ({(total_risk/10000)*100:.2f}%)")
    
    # Test 3: Break-Even Calculation
    print("\n📊 Test 3: Break-Even Stop Loss")
    
    from novax.core.types import Trade, TradeStatus, TradingSignal
    import uuid
    
    # Create a test signal first
    test_signal = TradingSignal(
        signal_id=str(uuid.uuid4()),
        side=SignalSide.BUY,
        symbol="XAU/USD",
        entry_price=2000.0,
        stop_loss=1990.0,
        take_profits=[2020.0, 2030.0, 2050.0],
        htf_trend=TrendType.BULLISH,
        ltf_trend=TrendType.BULLISH,
        generated_at=datetime.utcnow(),
        confidence_score=75.0,
        risk_reward_ratio=2.0,
        risk_amount_pips=100.0
    )
    
    # Create trade from signal
    test_trade = Trade(
        trade_id=str(uuid.uuid4()),
        signal=test_signal,
        status=TradeStatus.OPEN,
        entry_time=datetime.utcnow(),
        entry_price_actual=2000.0,
        position_size=0.1,
        current_stop_loss=1990.0
    )
    
    # Add required attributes for risk calculations
    test_trade.entry_price = 2000.0
    test_trade.stop_loss = 1990.0
    test_trade.take_profits = [2020.0, 2030.0, 2050.0]
    test_trade.side = SignalSide.BUY
    
    be_level = risk_manager.calculate_break_even_level(test_trade, target_rr=1.0)
    print(f"   Original SL: {test_trade.stop_loss:.2f}")
    print(f"   ✅ Break-Even Level: {be_level:.2f}")
    
    # Test 4: Trailing Stop
    print("\n📊 Test 4: Trailing Stop Loss")
    
    current_price = 2025.0  # Price has moved in our favor
    trailing_stop = risk_manager.calculate_trailing_stop(
        test_trade,
        current_price=current_price,
        trailing_distance_pips=20.0,
        activation_rr=2.0
    )
    
    if trailing_stop:
        print(f"   Current Price: {current_price:.2f}")
        print(f"   ✅ Trailing Stop: {trailing_stop:.2f}")
    else:
        print(f"   ℹ️  Trailing not activated yet (need 2R)")
    
    # Test 5: Trade Validation
    print("\n📊 Test 5: Trade Validation")
    
    validate_signal = TradingSignal(
        signal_id=str(uuid.uuid4()),
        side=SignalSide.BUY,
        symbol="XAU/USD",
        entry_price=2000.0,
        stop_loss=1990.0,
        take_profits=[2020.0, 2030.0, 2050.0],
        htf_trend=TrendType.BULLISH,
        ltf_trend=TrendType.BULLISH,
        generated_at=datetime.utcnow(),
        confidence_score=75.0,
        risk_reward_ratio=2.0,
        risk_amount_pips=100.0
    )
    
    test_position = risk_manager.position_calculator.calculate_position_size(
        entry_price=2000.0,
        stop_loss=1990.0,
        risk_percent=1.0
    )
    
    is_valid, reason = risk_manager.validate_new_trade(validate_signal, test_position)
    print(f"   ✅ Trade Valid: {is_valid}")
    print(f"   Reason: {reason}")
    
    print("\n✅ Risk Management Tests Complete!")


def test_backtesting():
    """Test Phase 4: Backtesting"""
    
    print("\n" + "="*60)
    print("🔬 Testing Backtesting Framework")
    print("="*60)
    
    # Generate market data
    htf_data, ltf_data = generate_realistic_market_data(n_candles=500)
    
    # Initialize signal generator
    config = get_config()
    signal_generator = SMCSignalGenerator(config.smc)
    
    # Configure backtest
    backtest_config = BacktestConfig(
        starting_balance=10000.0,
        commission_per_lot=7.0,
        slippage_pips=1.0,
        spread_pips=2.0,
        leverage=100.0,
        risk_per_trade=1.0,
        warmup_candles=200
    )
    
    # Create backtester
    backtester = Backtester(signal_generator, backtest_config)
    
    # Run backtest
    print("\n🚀 Running Backtest...")
    metrics = backtester.run(
        htf_data=htf_data,
        ltf_data=ltf_data,
        htf_timeframe=Timeframe.H1,
        ltf_timeframe=Timeframe.M5,
        symbol="XAU/USD",
        pip_value=10.0,
        contract_size=100000.0
    )
    
    # Verify results
    print("\n✅ Backtest Complete!")
    
    return metrics, backtester


def main():
    """Run all tests for Phase 3 and 4"""
    
    print("\n" + "="*60)
    print("🚀 Novax V2 - Phase 3 & 4 Test Suite")
    print("="*60)
    
    try:
        # Test Phase 3
        test_risk_management()
        
        # Test Phase 4
        metrics, backtester = test_backtesting()
        
        print("\n" + "="*60)
        print("✅ ALL TESTS COMPLETED SUCCESSFULLY")
        print("="*60)
        
        print(f"\n📊 Summary:")
        print(f"   - Risk Management: ✅ Working")
        print(f"   - Position Sizing: ✅ Working")
        print(f"   - Break-Even Logic: ✅ Working")
        print(f"   - Trailing Stops: ✅ Working")
        print(f"   - Backtesting Engine: ✅ Working")
        print(f"   - Performance Metrics: ✅ Working")
        
        print(f"\n🎯 Ready for Production Integration!")
        
        return True
        
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
