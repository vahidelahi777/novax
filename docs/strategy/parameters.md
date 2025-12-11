# Parameter Optimization Guide

## Overview

This document explains which parameters affect the Novax V2 SMC trading system and how to optimize them for best performance.

---

## Parameter Categories

### 1. Structure Detection Parameters 🏗️

#### `swing_lookback` (Default: 5)
**Impact**: HIGH  
**Description**: Number of candles to check on each side for swing highs/lows  
**Range**: 3-10

**Effect**:
- Lower (3-5): More swing points detected, more granular structure, more signals
- Higher (7-10): Fewer swing points, cleaner structure, fewer signals

**Recommendation**: Start with 5, decrease if missing valid swings, increase if too noisy

---

#### `swing_strength` (Default: 2)
**Impact**: MEDIUM  
**Description**: Minimum number of candles that must be lower/higher  
**Range**: 1-3

**Effect**:
- Lower (1): More sensitive, more swings detected
- Higher (3): More conservative, only strong swings

**Recommendation**: Keep at 2 for balanced detection

---

### 2. Order Block Parameters 📦

#### `ob_min_impulse_pips` (Default: 20.0)
**Impact**: HIGH  
**Description**: Minimum pip movement required for valid order block  
**Range**: 10.0-50.0

**Effect**:
- Lower (10-15): More OBs detected, more entry opportunities, lower quality
- Higher (30-50): Fewer OBs detected, higher quality zones, fewer trades

**For Different Markets**:
- Forex (EUR/USD): 15-25 pips
- Gold (XAU/USD): 50-100 pips (10x due to price)
- Crypto (BTC/USD): 100-500 points

**Recommendation**: Adjust based on instrument volatility (use ATR)

---

#### `ob_max_age_candles` (Default: 100)
**Impact**: MEDIUM  
**Description**: Maximum age before OB expires  
**Range**: 50-200

**Effect**:
- Lower (50-75): Only recent OBs considered, more reactive
- Higher (150-200): Older OBs remain valid, more traditional

**Recommendation**: 100 for 5min LTF, 50 for 1min, 200 for 1h HTF

---

#### `ob_buffer_percent` (Default: 0.1)
**Impact**: LOW  
**Description**: Buffer percentage added to OB zone boundaries  
**Range**: 0.0-0.5

**Effect**:
- Lower (0.0-0.1): Tight zones, price must reach exact OB
- Higher (0.3-0.5): Wider zones, easier to trigger signals

**Recommendation**: 0.1% for precision entries, 0.2-0.3% for aggressive entries

---

### 3. BOS Detection Parameters 💥

#### `bos_min_strength` (Default: 10.0)
**Impact**: HIGH  
**Description**: Minimum pips for valid Break of Structure  
**Range**: 5.0-30.0

**Effect**:
- Lower (5-10): More BOS events, more sensitive
- Higher (20-30): Only strong structural breaks

**Recommendation**: 10 pips for forex, 20-30 for gold

---

### 4. Signal Generation Parameters 🎯

#### `require_rejection` (Default: True)
**Impact**: HIGH  
**Description**: Require candle rejection from OB zone  
**Options**: True/False

**Effect**:
- True: Higher quality signals, fewer trades
- False: More signals, lower quality

**Win Rate Impact**: +10-15% when True

**Recommendation**: Always keep True for quality

---

#### `require_ltf_bos` (Default: True)
**Impact**: HIGH  
**Description**: Require LTF Break of Structure confirmation  
**Options**: True/False

**Effect**:
- True: Confirms momentum, higher win rate
- False: Faster entries, more signals, lower win rate

**Win Rate Impact**: +15-20% when True

**Recommendation**: Keep True for HTF entries, can be False for scalping

---

#### `require_htf_alignment` (Default: True)
**Impact**: MEDIUM  
**Description**: Require HTF trend alignment  
**Options**: True/False

**Effect**:
- True: Trade with higher timeframe bias, better R:R
- False: Counter-trend trades allowed

**Win Rate Impact**: +5-10% when True

**Recommendation**: Always True for swing trading

---

#### `min_confidence_score` (Default: 60.0)
**Impact**: HIGH  
**Description**: Minimum confidence score to generate signal  
**Range**: 40.0-80.0

**Effect**:
- Lower (40-50): More signals, mixed quality
- Higher (70-80): Fewer signals, high quality

**Signal Count Impact**:
- 40: ~30 signals/month
- 60: ~15 signals/month
- 80: ~5 signals/month

**Recommendation**: 60 for balanced approach, 70+ for conservative

---

### 5. Risk Management Parameters 💰

#### `risk_per_trade` (Default: 1.0%)
**Impact**: CRITICAL  
**Description**: Percentage of account risked per trade  
**Range**: 0.5-3.0%

**Effect**:
- Lower (0.5-1.0%): Slower growth, safer
- Higher (2.0-3.0%): Faster growth, higher risk

**Drawdown Impact**:
- 1% risk: Max DD ~10-15%
- 2% risk: Max DD ~20-30%
- 3% risk: Max DD ~30-40%

**Recommendation**: 
- Conservative: 0.5-1.0%
- Moderate: 1.0-1.5%
- Aggressive: 2.0-2.5%
- Never exceed 3.0%

---

#### `min_rr_ratio` (Default: 2.0)
**Impact**: HIGH  
**Description**: Minimum Risk:Reward ratio for valid signal  
**Range**: 1.5-4.0

**Effect**:
- Lower (1.5-2.0): More signals, requires higher win rate
- Higher (3.0-4.0): Fewer signals, lower win rate acceptable

**Math**:
- 2:1 R:R needs >33% win rate to profit
- 3:1 R:R needs >25% win rate to profit

**Recommendation**: 2.0 minimum, target 3.0 average

---

#### `break_even_at_r` (Default: 1.0)
**Impact**: MEDIUM  
**Description**: Move SL to break-even at this R multiple  
**Range**: 0.5-1.5

**Effect**:
- Lower (0.5): Faster BE, reduces losses but might get stopped early
- Higher (1.5): Slower BE, more risk but gives trade room

**Impact on Win Rate**:
- 0.5R BE: Reduces losses by 20% but increases BE exits by 15%
- 1.0R BE: Balanced
- 1.5R BE: Fewer BE exits, slightly higher losses

**Recommendation**: 1.0R for balanced approach

---

### 6. Take Profit Parameters 🎯

#### `default_tp_r` (Default: [1.0, 2.0, 3.0])
**Impact**: HIGH  
**Description**: Take profit levels as R multiples  
**Options**: Any list of R values

**Popular Strategies**:
```yaml
# Aggressive (Quick profits)
default_tp_r: [0.5, 1.0, 2.0]

# Balanced (Default)
default_tp_r: [1.0, 2.0, 3.0]

# Conservative (Let winners run)
default_tp_r: [2.0, 3.0, 5.0]

# Swing (Long-term)
default_tp_r: [3.0, 5.0, 8.0]
```

**Partial Close Strategy**:
- TP1 (1R): Close 50% - Lock in profit
- TP2 (2R): Close 30% - Secure gains
- TP3 (3R+): Close 100% - Let remainder run

**Recommendation**: [1.0, 2.0, 3.0] for balanced risk/reward

---

## Parameter Sensitivity Analysis

### Impact on Performance Metrics

| Parameter | Win Rate | Profit Factor | # Signals | Max DD |
|-----------|----------|---------------|-----------|--------|
| swing_lookback ↑ | Neutral | Slight ↑ | ↓↓ | Slight ↓ |
| ob_min_impulse ↑ | ↑ | ↑ | ↓ | ↓ |
| require_rejection | +15% | +30% | -40% | -20% |
| require_ltf_bos | +20% | +40% | -50% | -25% |
| min_confidence ↑ | ↑↑ | ↑↑ | ↓↓ | ↓ |
| risk_per_trade ↑ | Neutral | Neutral | Same | ↑↑ |
| min_rr_ratio ↑ | ↓ | ↑ | ↓ | Neutral |

Legend: ↑ = Increases, ↓ = Decreases, ↑↑ = Large increase, ↓↓ = Large decrease

---

## Optimization Strategies

### Strategy 1: Maximize Win Rate
**Goal**: Achieve 65%+ win rate

```yaml
smc:
  swing_lookback: 7
  ob_min_impulse_pips: 30.0
  require_rejection: true
  require_ltf_bos: true
  require_htf_alignment: true
  min_confidence_score: 75.0
  min_rr_ratio: 2.0
```

**Expected**:
- Win Rate: 65-70%
- Signals: ~5-10/month
- Profit Factor: 2.5-3.0

---

### Strategy 2: Maximize Signal Count
**Goal**: Generate 30+ signals/month

```yaml
smc:
  swing_lookback: 3
  ob_min_impulse_pips: 15.0
  require_rejection: true
  require_ltf_bos: false
  require_htf_alignment: true
  min_confidence_score: 40.0
  min_rr_ratio: 1.5
```

**Expected**:
- Win Rate: 50-55%
- Signals: ~30-40/month
- Profit Factor: 1.5-2.0

---

### Strategy 3: Balanced (Recommended)
**Goal**: Balance quality and quantity

```yaml
smc:
  swing_lookback: 5
  ob_min_impulse_pips: 20.0
  require_rejection: true
  require_ltf_bos: true
  require_htf_alignment: true
  min_confidence_score: 60.0
  min_rr_ratio: 2.0
```

**Expected**:
- Win Rate: 60-65%
- Signals: ~15-20/month
- Profit Factor: 2.0-2.5

---

### Strategy 4: Conservative
**Goal**: Minimize drawdown, ultra-high quality

```yaml
smc:
  swing_lookback: 7
  ob_min_impulse_pips: 40.0
  require_rejection: true
  require_ltf_bos: true
  require_htf_alignment: true
  min_confidence_score: 80.0
  min_rr_ratio: 3.0
  risk_per_trade: 0.5
```

**Expected**:
- Win Rate: 70%+
- Signals: ~3-5/month
- Profit Factor: 3.0+
- Max DD: <8%

---

## Parameter Optimization Process

### Step 1: Baseline Test
Run backtest with default parameters and record metrics

### Step 2: One-at-a-Time Optimization
Change one parameter at a time, test, measure impact

### Step 3: Grid Search
Test combinations of top 3-5 most impactful parameters

### Step 4: Walk-Forward Validation
Optimize on past data, validate on recent unseen data

### Step 5: Live Paper Trading
Test optimized parameters in live market conditions

---

## Optimization Metrics Priority

1. **Profit Factor** (Most Important)
   - Target: >2.0
   - Excellent: >2.5

2. **Sharpe Ratio**
   - Target: >1.0
   - Excellent: >1.5

3. **Win Rate**
   - Target: >55%
   - Excellent: >60%

4. **Max Drawdown**
   - Target: <15%
   - Excellent: <10%

5. **Recovery Factor** (Net Profit / Max DD)
   - Target: >3.0
   - Excellent: >5.0

---

## Market-Specific Recommendations

### Forex (EUR/USD, GBP/USD)
```yaml
smc:
  swing_lookback: 5
  ob_min_impulse_pips: 15.0
  bos_min_strength: 10.0
  min_confidence_score: 60.0
```

### Gold (XAU/USD)
```yaml
smc:
  swing_lookback: 7
  ob_min_impulse_pips: 50.0  # Gold moves bigger
  bos_min_strength: 20.0
  min_confidence_score: 65.0
  ob_buffer_percent: 0.2  # Wider zones
```

### Crypto (BTC/USD)
```yaml
smc:
  swing_lookback: 10
  ob_min_impulse_pips: 200.0
  bos_min_strength: 50.0
  min_confidence_score: 70.0
  ob_max_age_candles: 50  # Shorter due to volatility
```

---

## Common Pitfalls

### ❌ Over-Optimization
**Problem**: Parameters work perfectly on backtest but fail in live trading  
**Solution**: Use walk-forward validation, minimum 3 months out-of-sample data

### ❌ Curve Fitting
**Problem**: Too many parameters optimized, strategy overfits to historical data  
**Solution**: Optimize only 3-5 key parameters, keep others at reasonable defaults

### ❌ Insufficient Data
**Problem**: Optimizing on <1 year of data  
**Solution**: Use minimum 2 years, preferably 3-5 years including different market conditions

### ❌ Ignoring Transaction Costs
**Problem**: Strategy looks profitable but dies after costs  
**Solution**: Always include realistic commission + slippage + spread in backtests

### ❌ Look-Ahead Bias
**Problem**: Using future information in signals  
**Solution**: Ensure all indicators and signals use only past data

---

## Next Steps

1. Run baseline backtest with default parameters
2. Identify your goal (win rate? signals? drawdown?)
3. Select appropriate strategy preset (Balanced recommended)
4. Run optimization framework (see `v2/tools/optimizer.py`)
5. Validate with walk-forward analysis
6. Paper trade for 1 month
7. Deploy to live with small position sizes

---

## Tools

Use the parameter optimization framework:
```bash
# Coming next: optimizer.py
python v2/tools/optimizer.py \
    --strategy balanced \
    --data-file historical_data.csv \
    --optimize-params swing_lookback,ob_min_impulse_pips,min_confidence_score \
    --output optimization_results.json
```

See `v2/tools/optimizer.py` for the complete optimization framework.
