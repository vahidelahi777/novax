# 🎯 Professional SMC Order Block Detection Engine

## 📖 Overview

This is an **institutional-grade Order Block detection system** following strict ICT/Smart Money Concepts principles. It's designed for live trading, backtesting, journaling, and ML training.

**Quality > Quantity** - This engine produces FEW but HIGH-QUALITY Order Blocks.

---

## 🏗️ Architecture

```
novax/core/
├── smc_order_blocks.py    # Main detection engine
├── displacement.py         # Impulse/displacement detection
├── filters.py              # Quality scoring & filtering
├── market_structure.py     # BOS/CHoCH detection (existing)
└── types.py                # Data models (existing)
```

---

## 📘 SMC Order Block Definition

### What is an Order Block?

An Order Block is the **last opposite candle before a strong directional move** (displacement) that breaks market structure.

- **Bullish OB**: Last bearish candle before bullish displacement + BOS
- **Bearish OB**: Last bullish candle before bearish displacement + BOS

### Why This Matters

Order Blocks represent zones where smart money (institutions) placed large orders. When price returns to these zones, it often reacts due to unfilled orders.

---

## ✅ Detection Requirements (STRICT)

An Order Block is ONLY valid if ALL conditions are met:

###  1. **Displacement Move**
- Consecutive candles in same direction (default: ≥2)
- Size ≥ ATR × 1.5 (configurable)
- Strong directional momentum

### 2. **Break of Structure (BOS)**
- Bullish: Price closes above previous swing high
- Bearish: Price closes below previous swing low
- **NO BOS = NO Order Block**

### 3. **Last Opposite Candle**
- Bullish OB: Last bearish candle before bullish impulse
- Bearish OB: Last bullish candle before bearish impulse

---

## 🎯 Quality Scoring System

Each Order Block is scored on **4 criteria** (0-100 total):

### 1. Freshness (0-30 points)
- **0 touches**: 30 points ⭐
- **1 touch**: 20 points
- **2 touches**: 10 points
- **3+ touches**: 5 points
- **Mitigated**: 0 points ❌

### 2. Impulse Strength (0-30 points)
Based on displacement size relative to ATR:
- **≥3.0× ATR**: 30 points ⭐
- **≥2.5× ATR**: 25 points
- **≥2.0× ATR**: 20 points
- **≥1.5× ATR**: 15 points
- **<1.5× ATR**: 10 points

### 3. Location (0-20 points)
Relative to recent price structure:
- **Bullish OB in discount zone**: 20 points ⭐
- **Bearish OB in premium zone**: 20 points ⭐
- **In equilibrium**: 10 points
- **Wrong zone**: 5 points

### 4. HTF Alignment (0-20 points)
- **Aligned with HTF bias**: 20 points ⭐
- **Ranging/unknown**: 10 points
- **Against HTF bias**: 0 points ❌

**Minimum Passing Score**: 50/100

---

## 🔧 Configuration

```python
from novax.core.smc_order_blocks import SMCOrderBlockDetector, OrderBlockConfig

config = OrderBlockConfig(
    # Displacement detection
    min_atr_multiple=1.5,          # Minimum displacement size
    min_consecutive_candles=2,      # Minimum impulse candles
    atr_period=14,                  # ATR calculation period
    
    # Structure requirements
    require_bos=True,               # STRICT: Must break structure
    swing_lookback=10,              # Swing detection period
    
    # Zone definition
    use_candle_body=True,           # True = body, False = full range
    
    # Filtering
    min_score=50.0,                 # Minimum quality score
    max_order_blocks=5,             # Maximum active OBs
    merge_threshold=0.5,            # Merge close zones
)

detector = SMCOrderBlockDetector(config)
```

---

## 💻 Usage Examples

### Basic Detection

```python
from novax.core.smc_order_blocks import SMCOrderBlockDetector
from novax.core.types import Candle

# Initialize detector
detector = SMCOrderBlockDetector()

# Prepare candle data
candles = [
    Candle(
        timestamp=datetime(2025, 12, 11, 10, 0),
        open=2650.0,
        high=2652.0,
        low=2648.0,
        close=2649.0,
        volume=1000
    ),
    # ... more candles (need 50+ for reliable detection)
]

# Detect Order Blocks
order_blocks = detector.detect(
    candles=candles,
    htf_bias="bullish"  # From HTF analysis
)

print(f"Detected {len(order_blocks)} Order Blocks")

for ob in order_blocks:
    print(f"{ob.type.upper()}: {ob.low:.2f} - {ob.high:.2f}")
    print(f"  ATR Multiple: {ob.atr_multiple:.2f}x")
    print(f"  Touches: {ob.touch_count}")
```

### Get Valid Zones with Scores

```python
# Get valid (non-mitigated) zones with quality scores
current_price = candles[-1].close
valid_zones = detector.get_valid_zones(
    current_price,
    candles,
    htf_bias="bullish"
)

print(f"\\nValid zones (score ≥ 50):")
for ob, score in valid_zones:
    print(f"{ob.type}: {ob.low:.2f}-{ob.high:.2f} | Score: {score:.1f}")
```

### Find Nearest Support/Resistance

```python
# Find nearest bullish OBs below price (support)
support_zones = detector.get_nearest_zones(
    current_price=2650.0,
    direction='below',
    max_distance=50.0  # Within 50 points
)

# Find nearest bearish OBs above price (resistance)
resistance_zones = detector.get_nearest_zones(
    current_price=2650.0,
    direction='above',
    max_distance=50.0
)
```

### Update on New Candle

```python
# On each new candle
new_candle = Candle(...)
candles.append(new_candle)

# Re-detect (updates mitigation status)
order_blocks = detector.detect(candles, htf_bias="bullish")
```

---

## 📊 Data Model

### OrderBlock Structure

```python
@dataclass
class OrderBlock:
    type: str              # "bullish" or "bearish"
    high: float            # Zone upper boundary
    low: float             # Zone lower boundary
    created_at: datetime   # Timestamp of OB candle
    timeframe: str         # "15m", "5m", etc.
    mitigated: bool        # Has price entered zone?
    touch_count: int       # Number of times price touched
    atr_multiple: float    # Displacement size / ATR
```

---

## 🔄 Integration with Existing System

### In Signal Generation

```python
from novax.core.smc_order_blocks import SMCOrderBlockDetector

class SMCSignalGenerator:
    def __init__(self):
        self.ob_detector = SMCOrderBlockDetector()
    
    def analyze(self, candles, htf_trend):
        # Detect Order Blocks
        obs = self.ob_detector.detect(candles, htf_bias=htf_trend)
        
        # Get valid zones
        current_price = candles[-1].close
        valid_zones = self.ob_detector.get_valid_zones(
            current_price, candles, htf_trend
        )
        
        # Check for entries near OBs
        for ob, score in valid_zones:
            if self._price_near_zone(current_price, ob):
                # Generate signal
                signal = self._create_signal(ob, score)
                return signal
```

### In Notification System

```python
# Send Order Block report
supply_zones = [ob for ob in obs if ob.type == "bearish" and not ob.mitigated]
demand_zones = [ob for ob in obs if ob.type == "bullish" and not ob.mitigated]

notifier.send_order_blocks_report(
    report_type="daily",
    supply_zones=[{
        'high': z.high,
        'low': z.low,
        'score': score
    } for z, score in valid_zones if z.type == "bearish"],
    demand_zones=[{
        'high': z.high,
        'low': z.low,
        'score': score
    } for z, score in valid_zones if z.type == "bullish"],
    current_price=current_price
)
```

---

## 🎓 Key Concepts Explained

### Displacement vs Regular Move

**Regular Move**:
- Small candles
- No clear direction
- Doesn't break structure

**Displacement** (creates OB):
- Strong consecutive candles
- Size ≥ 1.5× ATR
- Breaks previous swing
- Shows institutional activity

### Mitigation

An OB is "mitigated" when price enters the zone:
- **Bullish OB**: Price closes within or below zone
- **Bearish OB**: Price closes within or above zone

Mitigated OBs can still be valid but have lower scores.

### Premium vs Discount

Based on recent range (last 50 candles):
- **Premium**: Above midpoint + 15% (sell zones preferred)
- **Discount**: Below midpoint - 15% (buy zones preferred)
- **Equilibrium**: Near midpoint

### Zone Merging

Zones closer than `ATR × 0.5` are merged to avoid clutter:
- Combines overlapping OBs of same type
- Keeps the strongest properties
- Maintains highest score

---

## 🚀 Performance Considerations

### For Live Trading

- Run detection every new candle
- Keep active OB list updated
- Monitor mitigation status
- Use HTF bias for filtering

### For ML Training

- Store all detected OBs with scores
- Track mitigation outcomes
- Record price reactions at zones
- Build feature set from scores

### For Backtesting

- Run detection on historical data
- Test different thresholds
- Measure OB reaction rate
- Optimize scoring weights

---

## 📏 Price vs Pip Handling

**CRITICAL**: This system uses **price-based calculations**, not pips.

### Why?

Different instruments have different pip definitions:
- Forex: 0.0001 (or 0.01 for JPY)
- Gold (XAUUSD): 0.01
- Crypto: Varies

### Solution

All thresholds are **ATR-relative**:
```python
min_displacement = ATR × 1.5  # Works for any instrument
```

This ensures the system works correctly on:
- XAUUSD (Gold)
- Forex majors
- Crypto
- Indices

---

## ⚠️ Important Notes

### Quality Over Quantity

This system is designed to produce **FEW but HIGH-QUALITY** Order Blocks:
- Not every swing is an OB
- Strict BOS requirement
- Minimum score threshold
- Maximum active zones

### False Positives

Even with strict rules, not all detected OBs will work:
- Market conditions change
- News events invalidate structure
- Always use with other confirmations

### Continuous Improvement

Monitor these metrics:
- OB detection rate
- Mitigation success rate
- Signal win rate from OBs
- Average score of winning OBs

Adjust thresholds based on performance.

---

## 🔗 Related Modules

- `market_structure.py`: Swing detection, BOS/CHoCH
- `displacement.py`: Impulse detection, ATR calculations
- `filters.py`: Scoring system, quality filters
- `types.py`: Data models (OrderBlock, Candle, etc.)

---

## 📞 Support

For questions or issues:
1. Check this documentation
2. Review example code
3. Test with sample data
4. Adjust configuration parameters

---

**Remember**: This is a professional trading tool. Always backtest thoroughly before live trading.
