"""
SMC Signal Engine - Complete Usage Examples

This demonstrates the full pipeline from Order Block detection to
signal generation to execution/notification.

PIPELINE:
1. Detect Order Blocks using SMCOrderBlockDetector
2. Generate Signals using SMCSignalEngine
3. Output to Telegram/MT5/Journal
"""

from datetime import datetime
from typing import List

# Import OB detection
from novax.core.smc_order_blocks import SMCOrderBlockDetector, OrderBlockConfig
from novax.core.types import Candle, MarketStructure, TrendType, SwingPoint, SwingType, Timeframe
from novax.core.market_structure import MarketStructureAnalyzer

# Import signal generation
from novax.signals.smc_signal_engine import SMCSignalEngine, SignalConfig, Signal


# ═══════════════════════════════════════════════════════════
# EXAMPLE 1: COMPLETE PIPELINE FOR XAUUSD
# ═══════════════════════════════════════════════════════════

def example_complete_pipeline_xauusd():
    """
    Complete example: From candles to trading signals
    
    This is what you'd run in your main trading loop
    """
    print("=" * 80)
    print("EXAMPLE 1: COMPLETE XAUUSD PIPELINE")
    print("=" * 80)
    
    # Step 1: Get candle data
    print("\\n[1] Fetching candle data...")
    candles = fetch_xauusd_candles(timeframe="M15", count=200)
    print(f"  ✓ Loaded {len(candles)} M15 candles")
    
    # Step 2: Analyze HTF structure
    print("\\n[2] Analyzing HTF market structure...")
    htf_structure = analyze_htf_structure(candles)
    print(f"  ✓ HTF Trend: {htf_structure.trend.value}")
    print(f"  ✓ Swing Highs: {len(htf_structure.swing_highs)}")
    print(f"  ✓ Swing Lows: {len(htf_structure.swing_lows)}")
    
    # Step 3: Detect Order Blocks
    print("\\n[3] Detecting Order Blocks...")
    ob_config = OrderBlockConfig(
        min_atr_multiple=1.5,
        require_bos=True,
        min_score=55.0,
        
        # Enable all enhancements
        enable_roc=True,
        enable_volume_spike=True,
        enable_liquidity_sweep=True,
        enable_fvg=True
    )
    
    ob_detector = SMCOrderBlockDetector(ob_config)
    order_blocks = ob_detector.detect(candles, htf_bias=htf_structure.trend.value)
    
    # Get scored OBs
    valid_zones = ob_detector.get_valid_zones(
        candles[-1].close,
        candles,
        htf_structure.trend.value
    )
    
    print(f"  ✓ Detected {len(valid_zones)} high-quality Order Blocks")
    for ob, score in valid_zones[:3]:  # Show top 3
        print(f"    - {ob.type.value.upper()} OB @ {ob.zone_low:.2f}-{ob.zone_high:.2f} | Score: {score.total:.1f}")
    
    # Step 4: Generate Trading Signals
    print("\\n[4] Generating trading signals...")
    signal_config = SignalConfig(
        min_confluence_score=70.0,
        max_signals_per_symbol=3,
        require_htf_alignment=True,
        require_ltf_confirmation=True,
        take_profit_rr_ratios=[2.0, 3.0]
    )
    
    signal_engine = SMCSignalEngine(signal_config)
    signals = signal_engine.generate_signals(
        order_blocks=valid_zones,
        candles=candles,
        htf_structure=htf_structure,
        symbol="XAUUSD",
        timeframe="M15"
    )
    
    print(f"  ✓ Generated {len(signals)} trading signals")
    
    # Step 5: Process Signals
    print("\\n[5] Processing signals...")
    for i, signal in enumerate(signals, 1):
        print(f"\\n  SIGNAL #{i} - {signal.quality.value.upper()}")
        print(f"  {'─' * 60}")
        print(f"  Direction: {signal.direction.value.upper()}")
        print(f"  Entry: {signal.entry_price:.2f} ({signal.entry_type.value})")
        print(f"  Stop Loss: {signal.stop_loss:.2f}")
        print(f"  Take Profits: {', '.join(f'{tp:.2f}' for tp in signal.take_profit)}")
        print(f"  Risk:Reward: 1:{signal.risk_reward_ratio:.2f}")
        print(f"  Confluence: {signal.confluence.total:.1f}/100")
        print(f"  ")
        print(f"  Confluence Breakdown:")
        print(f"    - HTF Alignment: {signal.confluence.htf_alignment:.1f}")
        print(f"    - OB Quality: {signal.confluence.ob_quality:.1f}")
        print(f"    - Location: {signal.confluence.location:.1f}")
        print(f"    - Mitigation: {signal.confluence.mitigation:.1f}")
        print(f"    - Liquidity Sweep: {signal.confluence.liquidity_sweep:.1f}")
        print(f"    - FVG Alignment: {signal.confluence.fvg_alignment:.1f}")
        print(f"  ")
        print(f"  Reasons:")
        for reason in signal.reasons:
            print(f"    ✓ {reason}")
        print(f"  ")
        print(f"  Tags: {', '.join(signal.tags)}")
        
        # Integration examples
        print(f"  ")
        print(f"  Integration Options:")
        print(f"    → Send to Telegram: send_telegram_signal(signal)")
        print(f"    → Execute on MT5: execute_mt5_order(signal)")
        print(f"    → Log to database: save_signal_to_db(signal)")


# ═══════════════════════════════════════════════════════════
# EXAMPLE 2: TELEGRAM INTEGRATION
# ═══════════════════════════════════════════════════════════

def example_telegram_integration(signal: Signal):
    """
    Format and send signal to Telegram
    
    This is what you'd integrate with your telegram_notifier.py
    """
    print("\\n" + "=" * 80)
    print("EXAMPLE 2: TELEGRAM NOTIFICATION")
    print("=" * 80)
    
    # Build Telegram message
    message = f"""
🎯 **{signal.direction.value.upper()} SIGNAL** - {signal.symbol}
━━━━━━━━━━━━━━━━━━━━━━━━

📊 **Trade Setup**
Entry: `{signal.entry_price:.2f}` ({signal.entry_type.value})
Stop Loss: `{signal.stop_loss:.2f}`
TP1: `{signal.take_profit[0]:.2f}`
TP2: `{signal.take_profit[1]:.2f}` (if available)
RR: `1:{signal.risk_reward_ratio:.2f}`

📈 **Market Context**
HTF Trend: {signal.htf_trend.value.capitalize()}
Timeframe: {signal.timeframe}
OB Zone: {signal.ob_zone[0]:.2f} - {signal.ob_zone[1]:.2f}

⭐ **Quality Score**
Confluence: **{signal.confluence.total:.1f}/100** ({signal.quality.value.upper()})

✅ **Reasons**
"""
    
    for reason in signal.reasons:
        message += f"• {reason}\\n"
    
    message += f"""
🏷️ **Tags**
{', '.join(f'#{tag}' for tag in signal.tags)}

🆔 Signal ID: `{signal.signal_id}`
⏰ {signal.timestamp.strftime('%Y-%m-%d %H:%M:%S')}
"""
    
    print(message)
    print("\\n→ In production, send via:")
    print("  telegram_bot.send_message(chat_id=CHANNEL_ID, text=message, parse_mode='Markdown')")


# ═══════════════════════════════════════════════════════════
# EXAMPLE 3: MT5 EXECUTION
# ═══════════════════════════════════════════════════════════

def example_mt5_execution(signal: Signal):
    """
    Convert signal to MT5 order
    
    This is what you'd integrate with MT5 Python API
    """
    print("\\n" + "=" * 80)
    print("EXAMPLE 3: MT5 ORDER EXECUTION")
    print("=" * 80)
    
    # Calculate position size based on risk
    account_balance = 10000  # Example
    risk_amount = account_balance * (signal.position_size_percent / 100)
    pip_value = 0.01  # For XAUUSD
    stop_distance = abs(signal.entry_price - signal.stop_loss)
    position_size = risk_amount / stop_distance if stop_distance > 0 else 0
    
    mt5_order = {
        "symbol": signal.symbol,
        "type": "BUY_LIMIT" if signal.direction.value == "buy" else "SELL_LIMIT",
        "volume": round(position_size, 2),
        "price": signal.entry_price,
        "sl": signal.stop_loss,
        "tp": signal.take_profit[0],  # Use first TP
        "comment": f"SMC_{signal.signal_id}",
        "magic": 123456,  # Your bot's magic number
        "deviation": 10,  # Slippage in points
        "type_time": "GTC",  # Good till cancelled
        "type_filling": "IOC"  # Immediate or cancel
    }
    
    print("\\nMT5 Order Parameters:")
    for key, value in mt5_order.items():
        print(f"  {key}: {value}")
    
    print("\\n→ In production, execute via:")
    print("  import MetaTrader5 as mt5")
    print("  mt5.initialize()")
    print("  request = mt5.OrderSend(mt5_order)")
    print("  print(f'Order result: {request.comment}')")


# ═══════════════════════════════════════════════════════════
# EXAMPLE 4: DATABASE/JOURNAL LOGGING
# ═══════════════════════════════════════════════════════════

def example_database_logging(signal: Signal):
    """
    Save signal to database for journaling and analysis
    
    This is what you'd integrate with your database
    """
    print("\\n" + "=" * 80)
    print("EXAMPLE 4: DATABASE LOGGING")
    print("=" * 80)
    
    # Convert to dict for database
    signal_dict = signal.to_dict()
    
    print("\\nSignal JSON for database:")
    import json
    print(json.dumps(signal_dict, indent=2))
    
    print("\\n→ In production, save via:")
    print("  from novax.database import save_signal")
    print("  save_signal(signal_dict)")
    print("\\n→ For PostgreSQL:")
    print("  INSERT INTO signals (")
    print("    signal_id, timestamp, symbol, direction, entry_price,")
    print("    stop_loss, take_profit, confluence_score, quality")
    print("  ) VALUES (...)")


# ═══════════════════════════════════════════════════════════
# EXAMPLE 5: CONTINUOUS MONITORING LOOP
# ═══════════════════════════════════════════════════════════

def example_continuous_monitoring():
    """
    Production-ready continuous monitoring loop
    
    This is what your main.py would look like
    """
    print("\\n" + "=" * 80)
    print("EXAMPLE 5: CONTINUOUS MONITORING LOOP")
    print("=" * 80)
    
    code = '''
import time
from datetime import datetime

# Initialize detectors
ob_config = OrderBlockConfig(
    min_atr_multiple=1.5,
    require_bos=True,
    enable_roc=True,
    enable_liquidity_sweep=True,
    enable_fvg=True
)
ob_detector = SMCOrderBlockDetector(ob_config)

signal_config = SignalConfig(
    min_confluence_score=70.0,
    require_htf_alignment=True,
    require_ltf_confirmation=True
)
signal_engine = SMCSignalEngine(signal_config)

# Main loop
while True:
    try:
        print(f"[{datetime.now()}] Scanning markets...")
        
        # Fetch latest candles
        candles = fetch_latest_candles("XAUUSD", "M15", count=200)
        
        # Analyze HTF structure
        htf_structure = analyze_htf_structure(candles)
        
        # Detect OBs
        order_blocks = ob_detector.detect(candles, htf_bias=htf_structure.trend.value)
        valid_zones = ob_detector.get_valid_zones(
            candles[-1].close, candles, htf_structure.trend.value
        )
        
        # Generate signals
        signals = signal_engine.generate_signals(
            order_blocks=valid_zones,
            candles=candles,
            htf_structure=htf_structure,
            symbol="XAUUSD",
            timeframe="M15"
        )
        
        # Process signals
        for signal in signals:
            print(f"  ✓ Signal: {signal}")
            
            # Send to Telegram
            send_telegram_signal(signal)
            
            # Execute on MT5 (if auto-trading enabled)
            if AUTO_TRADE:
                execute_mt5_order(signal)
            
            # Save to database
            save_signal_to_db(signal)
        
        # Sleep until next candle close
        time.sleep(60 * 15)  # 15 minutes for M15
        
    except Exception as e:
        print(f"Error: {e}")
        time.sleep(60)
'''
    
    print(code)


# ═══════════════════════════════════════════════════════════
# HELPER FUNCTIONS (Simulated)
# ═══════════════════════════════════════════════════════════

def fetch_xauusd_candles(timeframe: str, count: int) -> List[Candle]:
    """Fetch XAUUSD candles (simulated)"""
    # In production: fetch from TwelveData, MT5, or your data source
    candles = []
    base_price = 2650.0
    
    for i in range(count):
        candle = Candle(
            timestamp=datetime.now(),
            open=base_price + (i * 0.5),
            high=base_price + (i * 0.5) + 3.0,
            low=base_price + (i * 0.5) - 3.0,
            close=base_price + (i * 0.5) + 1.5,
            volume=1000 + (i * 50)
        )
        candles.append(candle)
    
    return candles


def analyze_htf_structure(candles: List[Candle]) -> MarketStructure:
    """Analyze HTF market structure (simulated)"""
    # In production: use MarketStructureAnalyzer
    structure = MarketStructure(
        trend=TrendType.BULLISH,
        timeframe=Timeframe.H1,
        swing_highs=[
            SwingPoint(
                type=SwingType.SWING_HIGH,
                price=2680.0,
                index=100,
                timestamp=datetime.now(),
                timeframe=Timeframe.H1
            )
        ],
        swing_lows=[
            SwingPoint(
                type=SwingType.SWING_LOW,
                price=2640.0,
                index=50,
                timestamp=datetime.now(),
                timeframe=Timeframe.H1
            )
        ]
    )
    
    return structure


# ═══════════════════════════════════════════════════════════
# MAIN - RUN ALL EXAMPLES
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("\\n")
    print("█" * 80)
    print("  SMC SIGNAL ENGINE - PRODUCTION EXAMPLES")
    print("█" * 80)
    
    # Example 1: Complete pipeline
    example_complete_pipeline_xauusd()
    
    # Create a sample signal for other examples
    from novax.signals.smc_signal_engine import (
        Signal, SignalSide, EntryType, SignalQuality, ConfluenceScore
    )
    
    sample_signal = Signal(
        signal_id="XAUUSD_buy_20251212120000",
        timestamp=datetime.now(),
        symbol="XAUUSD",
        timeframe="M15",
        direction=SignalSide.BUY,
        entry_type=EntryType.LIMIT,
        entry_price=2650.00,
        stop_loss=2645.00,
        take_profit=[2660.00, 2665.00],
        ob_id="12345",
        ob_zone=(2648.00, 2652.00),
        ob_score=75.5,
        htf_trend=TrendType.BULLISH,
        ltf_structure="Bullish wick rejection at 2648.50",
        confluence=ConfluenceScore(
            total=82.5,
            htf_alignment=25.0,
            ob_quality=20.5,
            location=15.0,
            mitigation=10.0,
            liquidity_sweep=5.0,
            fvg_alignment=5.0,
            risk_reward=2.0
        ),
        quality=SignalQuality.HIGH,
        reasons=[
            "HTF Trend: bullish",
            "OB Quality Score: 75.5/100",
            "OB Type: bullish",
            "Liquidity Sweep: buy_side",
            "FVG Alignment: Yes",
            "Confluence Score: 82.5/100"
        ],
        tags=["buy", "bullish", "high", "liquidity_sweep", "fvg_aligned", "fresh_ob"],
        risk_reward_ratio=2.0,
        position_size_percent=1.0
    )
    
    # Example 2: Telegram integration
    example_telegram_integration(sample_signal)
    
    # Example 3: MT5 execution
    example_mt5_execution(sample_signal)
    
    # Example 4: Database logging
    example_database_logging(sample_signal)
    
    # Example 5: Continuous monitoring
    example_continuous_monitoring()
    
    print("\\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print("")
    print("✓ Complete pipeline: Candles → OBs → Signals → Execution")
    print("✓ Telegram integration ready")
    print("✓ MT5 execution ready")
    print("✓ Database logging ready")
    print("✓ Continuous monitoring pattern")
    print("")
    print("Next steps:")
    print("1. Integrate with your data feed (TwelveData/MT5)")
    print("2. Connect Telegram notifier")
    print("3. Set up database schema")
    print("4. Deploy to production")
    print("")
    print("=" * 80)
