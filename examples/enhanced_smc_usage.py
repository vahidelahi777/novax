"""
ENHANCED SMC Order Block Detection - Complete Usage Examples

This demonstrates all the enhanced features:
- ROC % impulse metric (Sonarlab-style)
- Volume spike detection
- Liquidity sweep detection
- Fair Value Gap alignment

You can enable/disable each feature via OrderBlockConfig
"""

from datetime import datetime
from novax.core.smc_order_blocks import SMCOrderBlockDetector, OrderBlockConfig
from novax.core.types import Candle


# ═══════════════════════════════════════════════════════════
# EXAMPLE 1: STRICT MODE (All enhancements DISABLED)
# ═══════════════════════════════════════════════════════════

def example_strict_mode():
    """
    Strict ICT mode - only core SMC rules (no enhancements)
    """
    print("=" * 60)
    print("EXAMPLE 1: STRICT MODE (Core SMC only)")
    print("=" * 60)
    
    config = OrderBlockConfig(
        # Core settings
        min_atr_multiple=1.5,
        require_bos=True,
        min_score=50.0,
        max_order_blocks=5,
        
        # Disable all enhancements
        enable_roc=False,
        enable_volume_spike=False,
        enable_liquidity_sweep=False,
        enable_fvg=False
    )
    
    detector = SMCOrderBlockDetector(config)
    
    # Sample candles (replace with real data)
    candles = generate_sample_candles()
    
    # Detect OBs
    order_blocks = detector.detect(candles, htf_bias="bullish")
    
    print(f"\\nDetected {len(order_blocks)} Order Blocks (strict mode)")
    
    for ob in order_blocks:
        print(f"\\n{ob.type.value.upper()} OB:")
        print(f"  Zone: {ob.zone_low:.2f} - {ob.zone_high:.2f}")
        print(f"  ATR Multiple: {ob.impulse_strength:.2f}x")
        print(f"  Touches: {ob.touch_count}")
        print(f"  Enhanced features: DISABLED")


# ═══════════════════════════════════════════════════════════
# EXAMPLE 2: ROC + VOLUME MODE (Sonarlab-style)
# ═══════════════════════════════════════════════════════════

def example_roc_volume_mode():
    """
    Enable ROC % impulse and volume spike detection
    """
    print("\\n" + "=" * 60)
    print("EXAMPLE 2: ROC + VOLUME MODE (Sonarlab-style)")
    print("=" * 60)
    
    config = OrderBlockConfig(
        # Core settings
        min_atr_multiple=1.5,
        require_bos=True,
        min_score=50.0,
        
        # Enable ROC and Volume
        enable_roc=True,
        roc_period=5,  # 5-candle ROC
        
        enable_volume_spike=True,
        volume_sma_period=20,
        volume_spike_multiplier=1.5,  # 150% of avg volume
        
        # Disable liquidity/FVG
        enable_liquidity_sweep=False,
        enable_fvg=False
    )
    
    detector = SMCOrderBlockDetector(config)
    candles = generate_sample_candles()
    
    order_blocks = detector.detect(candles, htf_bias="bullish")
    
    print(f"\\nDetected {len(order_blocks)} Order Blocks (ROC + Volume mode)")
    
    for ob in order_blocks:
        print(f"\\n{ob.type.value.upper()} OB:")
        print(f"  Zone: {ob.zone_low:.2f} - {ob.zone_high:.2f}")
        print(f"  ATR Multiple: {ob.impulse_strength:.2f}x")
        print(f"  ROC %: {ob.roc_value:.2f}%" if ob.roc_value else "  ROC: N/A")
        print(f"  Volume Spike: {'YES' if ob.volume_spike else 'NO'}")
        if ob.volume_ratio:
            print(f"  Volume Ratio: {ob.volume_ratio:.2f}x")


# ═══════════════════════════════════════════════════════════
# EXAMPLE 3: FULL INSTITUTIONAL MODE (All features enabled)
# ═══════════════════════════════════════════════════════════

def example_full_institutional_mode():
    """
    Enable ALL enhancements for maximum institutional context
    """
    print("\\n" + "=" * 60)
    print("EXAMPLE 3: FULL INSTITUTIONAL MODE")
    print("=" * 60)
    
    config = OrderBlockConfig(
        # Core settings
        min_atr_multiple=1.5,
        require_bos=True,
        min_score=50.0,
        max_order_blocks=5,
        
        # Enable ROC
        enable_roc=True,
        roc_period=5,
        
        # Enable Volume Spike
        enable_volume_spike=True,
        volume_sma_period=20,
        volume_spike_multiplier=1.5,
        
        # Enable Liquidity Sweep Detection
        enable_liquidity_sweep=True,
        sweep_lookback=50,
        equal_level_tolerance=0.0005,  # 0.05%
        
        # Enable FVG Alignment
        enable_fvg=True,
        fvg_lookback=50,
        fvg_min_gap_size=0.0  # Any FVG size
    )
    
    detector = SMCOrderBlockDetector(config)
    candles = generate_sample_candles()
    
    order_blocks = detector.detect(candles, htf_bias="bullish")
    
    print(f"\\nDetected {len(order_blocks)} Order Blocks (FULL mode)")
    
    # Get scored OBs for detailed analysis
    valid_zones = detector.get_valid_zones(
        candles[-1].close,
        candles,
        "bullish"
    )
    
    print(f"\\nValid zones with scores:")
    for ob, score in valid_zones:
        print(f"\\n{ob.type.value.upper()} OB | Total Score: {score.total:.1f}")
        print(f"  Zone: {ob.zone_low:.2f} - {ob.zone_high:.2f}")
        print(f"  Core Scores:")
        print(f"    - Freshness: {score.freshness:.1f}/30")
        print(f"    - Impulse: {score.impulse:.1f}/30")
        print(f"    - Location: {score.location:.1f}/20")
        print(f"    - HTF Align: {score.htf_alignment:.1f}/20")
        print(f"  Enhancement Bonuses:")
        print(f"    - ROC Bonus: +{score.roc_bonus:.1f}")
        print(f"    - Volume Bonus: +{score.volume_bonus:.1f}")
        print(f"    - Sweep Bonus: +{score.sweep_bonus:.1f}")
        print(f"    - FVG Bonus: +{score.fvg_bonus:.1f}")
        print(f"  Enhanced Features:")
        print(f"    - ROC %: {ob.roc_value:.2f}%" if ob.roc_value else "    - ROC: N/A")
        print(f"    - Volume Spike: {'YES' if ob.volume_spike else 'NO'}")
        print(f"    - Liquidity Sweep: {'YES' if ob.liquidity_sweep else 'NO'}")
        if ob.sweep_direction:
            print(f"    - Sweep Direction: {ob.sweep_direction}")
        print(f"    - FVG Alignment: {'YES' if ob.has_fvg_alignment else 'NO'}")
        if ob.fvg_zone:
            print(f"    - FVG Zone: {ob.fvg_zone[0]:.2f} - {ob.fvg_zone[1]:.2f}")


# ═══════════════════════════════════════════════════════════
# EXAMPLE 4: CUSTOM TUNING for Specific Instruments
# ═══════════════════════════════════════════════════════════

def example_custom_tuning():
    """
    Custom configuration for different instruments
    """
    print("\\n" + "=" * 60)
    print("EXAMPLE 4: CUSTOM TUNING")
    print("=" * 60)
    
    # Example: Gold (XAUUSD) - volatile, use stricter thresholds
    gold_config = OrderBlockConfig(
        min_atr_multiple=2.0,  # Higher threshold for volatile Gold
        require_bos=True,
        min_score=60.0,  # Higher quality threshold
        
        enable_roc=True,
        roc_period=3,  # Shorter ROC for faster moves
        
        enable_volume_spike=True,
        volume_spike_multiplier=2.0,  # Need 200% volume
        
        enable_liquidity_sweep=True,
        enable_fvg=True
    )
    
    print("\\nGold (XAUUSD) Config:")
    print(f"  ATR Multiple: {gold_config.min_atr_multiple}x (stricter)")
    print(f"  Min Score: {gold_config.min_score}")
    print(f"  Volume Multiplier: {gold_config.volume_spike_multiplier}x")
    
    # Example: EUR/USD - less volatile, use relaxed thresholds
    forex_config = OrderBlockConfig(
        min_atr_multiple=1.2,  # Lower threshold for forex
        require_bos=True,
        min_score=45.0,  # Slightly relaxed
        
        enable_roc=True,
        roc_period=5,
        
        enable_volume_spike=False,  # Volume less reliable in forex
        
        enable_liquidity_sweep=True,
        enable_fvg=True
    )
    
    print("\\nEUR/USD Config:")
    print(f"  ATR Multiple: {forex_config.min_atr_multiple}x (relaxed)")
    print(f"  Min Score: {forex_config.min_score}")
    print(f"  Volume Spike: DISABLED (not reliable for forex)")


# ═══════════════════════════════════════════════════════════
# EXAMPLE 5: LIVE TRADING INTEGRATION
# ═══════════════════════════════════════════════════════════

def example_live_trading_integration():
    """
    How to integrate into live trading loop
    """
    print("\\n" + "=" * 60)
    print("EXAMPLE 5: LIVE TRADING INTEGRATION")
    print("=" * 60)
    
    # Production config (balanced)
    config = OrderBlockConfig(
        min_atr_multiple=1.5,
        require_bos=True,
        min_score=55.0,  # Quality over quantity
        max_order_blocks=3,  # Only top 3 OBs
        
        enable_roc=True,
        enable_volume_spike=True,
        enable_liquidity_sweep=True,
        enable_fvg=True
    )
    
    detector = SMCOrderBlockDetector(config)
    
    print("\\nLive Trading Loop:")
    print("```python")
    print("# In your trading loop:")
    print("candles = fetch_recent_candles(symbol, timeframe, count=200)")
    print("htf_bias = analyze_htf_trend()  # 'bullish' or 'bearish'")
    print("")
    print("# Detect OBs")
    print("order_blocks = detector.detect(candles, htf_bias=htf_bias)")
    print("")
    print("# Get nearest OB for entry")
    print("current_price = candles[-1].close")
    print("nearest_bullish = detector.get_nearest_zones(")
    print("    current_price, candles, direction='bullish'")
    print(")")
    print("")
    print("if nearest_bullish:")
    print("    ob = nearest_bullish[0]")
    print("    ")
    print("    # Check if price is near OB")
    print("    if ob.is_price_in_zone(current_price, buffer=0.001):")
    print("        ")
    print("        # Additional confirmation")
    print("        if ob.liquidity_sweep and ob.has_fvg_alignment:")
    print("            print('HIGH QUALITY SETUP - Consider entry')")
    print("            # Execute trade...")
    print("```")


# ═══════════════════════════════════════════════════════════
# HELPER FUNCTIONS
# ═══════════════════════════════════════════════════════════

def generate_sample_candles() -> list:
    """Generate sample candle data for examples"""
    # In production, replace with real data from your feed
    candles = []
    base_price = 2650.0
    
    for i in range(200):
        candle = Candle(
            timestamp=datetime.now(),
            open=base_price + (i * 0.5),
            high=base_price + (i * 0.5) + 2.0,
            low=base_price + (i * 0.5) - 2.0,
            close=base_price + (i * 0.5) + 1.0,
            volume=1000 + (i * 10)
        )
        candles.append(candle)
    
    return candles


# ═══════════════════════════════════════════════════════════
# CONFIGURATION COMPARISON TABLE
# ═══════════════════════════════════════════════════════════

def print_config_comparison():
    """Print feature comparison table"""
    print("\\n" + "=" * 80)
    print("FEATURE COMPARISON TABLE")
    print("=" * 80)
    print("")
    print("| Feature                | Strict | ROC+Vol | Full | Custom |")
    print("|------------------------|--------|---------|------|--------|")
    print("| Core SMC Rules         |   ✓    |    ✓    |  ✓   |   ✓    |")
    print("| ROC % Impulse          |   ✗    |    ✓    |  ✓   |   ✓    |")
    print("| Volume Spike           |   ✗    |    ✓    |  ✓   | varies |")
    print("| Liquidity Sweep        |   ✗    |    ✗    |  ✓   |   ✓    |")
    print("| FVG Alignment          |   ✗    |    ✗    |  ✓   |   ✓    |")
    print("|------------------------|--------|---------|------|--------|")
    print("| Max Score              |  100   |   109   | 118  |  118   |")
    print("| Use Case               | Basic  | Sonarlab| Pro  | Custom |")
    print("")
    print("Scoring Breakdown:")
    print("  Core (0-100): Freshness(30) + Impulse(30) + Location(20) + HTF(20)")
    print("  Bonuses (+18): ROC(+5) + Volume(+4) + Sweep(+5) + FVG(+5)")
    print("")


# ═══════════════════════════════════════════════════════════
# MAIN - RUN ALL EXAMPLES
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("\\n")
    print("█" * 80)
    print("  ENHANCED SMC ORDER BLOCK DETECTION - COMPLETE EXAMPLES")
    print("█" * 80)
    
    # Print configuration comparison
    print_config_comparison()
    
    # Run examples
    example_strict_mode()
    example_roc_volume_mode()
    example_full_institutional_mode()
    example_custom_tuning()
    example_live_trading_integration()
    
    print("\\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print("")
    print("✓ Core SMC rules remain INTACT")
    print("✓ All enhancements are OPTIONAL and configurable")
    print("✓ Scoring system extended (max 118 vs 100 core)")
    print("✓ NO breaking changes to existing architecture")
    print("")
    print("Recommended configurations:")
    print("  - Conservative: Strict mode (core only)")
    print("  - Balanced: ROC + Volume mode")
    print("  - Aggressive: Full institutional mode")
    print("  - Custom: Tune per instrument")
    print("")
    print("=" * 80)
