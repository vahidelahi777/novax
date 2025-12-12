# Strategy Worker + Paper Trader - MVP Implementation

## 📋 Overview

This MVP implementation produces **REAL signals and trades** in the database using:
- **Strategy Worker**: Analyzes market data, detects OBs, generates signals
- **Paper Trader**: Monitors signals, simulates trade execution

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│  DATABASE (PostgreSQL)                                   │
│  - market_data: OHLCV candles (already populated)       │
│  - signals: Generated trading signals                    │
│  - trades: Paper trading results                         │
│  - order_blocks: Detected SMC zones                      │
└─────────────────────────────────────────────────────────┘
                    ▲                    ▲
                    │                    │
         ┌──────────┴──────────┐        │
         │  Strategy Worker     │        │
         │  - Load candles      │        │
         │  - Detect structure  │        │
         │  - Detect OBs        │        │
         │  - Generate signals  │        │
         │  - Persist to DB     │        │
         └──────────────────────┘        │
                                         │
                              ┌──────────┴──────────┐
                              │  Paper Trader        │
                              │  - Poll signals      │
                              │  - Check entry       │
                              │  - Open trades       │
                              │  - Monitor SL/TP     │
                              │  - Close & persist   │
                              └─────────────────────┘
```

## 📁 New Files Created

```
novax/
├── config/
│   └── strategy_config.py          # Configurable thresholds
├── storage/
│   └── candle_queries.py           # DB query helpers
├── workers/
│   ├── __init__.py
│   ├── __main__.py                 # CLI entrypoint
│   └── strategy_worker.py          # Main strategy engine
└── execution/
    ├── __init__.py
    ├── __main__.py                 # CLI entrypoint
    └── paper_trader.py             # Paper trading engine
```

## ⚙️ Configuration

All thresholds are configurable via environment variables or defaults:

### Strategy Worker Config (`novax/config/strategy_config.py`)

```python
# Signal Generation
STRATEGY_MIN_OB_SCORE=60.0           # Minimum OB quality score
STRATEGY_MIN_CONFLUENCE=65.0         # Minimum confluence score
STRATEGY_MAX_SIGNALS_PER_DAY=5       # Max signals per day

# Risk/Reward
STRATEGY_MIN_RR=2.0                  # Minimum R:R ratio
STRATEGY_RR_TARGETS=2.0,3.0,4.0      # TP1, TP2, TP3 in R-multiples

# Order Block Settings
STRATEGY_MITIGATION_TYPE=wick        # "wick" or "close"
STRATEGY_OB_MAX_AGE=100              # Max candles before OB expires
STRATEGY_OB_BUFFER_PIPS=2.0          # Buffer around OB zone

# Timeframes
STRATEGY_HTF=1h                      # Higher timeframe
STRATEGY_MTF=15m                     # Mid timeframe
STRATEGY_LTF=5m                      # Lower timeframe

# Paper Trading
PAPER_INITIAL_BALANCE=10000.0        # Starting balance
PAPER_RISK_PERCENT=1.0               # Risk per trade (%)
PAPER_MAX_TRADES=3                   # Max concurrent trades
```

## 🚀 Usage

### 1. Strategy Worker (Generate Signals)

**Live Mode** - Continuous analysis:
```bash
python -m novax.workers.strategy_worker \
    --symbol "XAU/USD" \
    --live \
    --interval 300
```

**Backtest Mode** - Historical analysis:
```bash
python -m novax.workers.strategy_worker \
    --symbol "XAU/USD" \
    --backtest \
    --from 2025-12-05 \
    --to 2025-12-12
```

**With Custom Thresholds**:
```bash
python -m novax.workers.strategy_worker \
    --symbol "XAU/USD" \
    --live \
    --min-ob-score 70 \
    --min-confluence 75
```

### 2. Paper Trader (Execute Trades)

**Start Paper Trader**:
```bash
python -m novax.execution.paper_trader \
    --interval 60
```

**With Custom Balance**:
```bash
python -m novax.execution.paper_trader \
    --balance 50000 \
    --risk 2.0 \
    --interval 60
```

### 3. Run Both Together

**Terminal 1** - Strategy Worker:
```bash
python -m novax.workers.strategy_worker --symbol "XAU/USD" --live --interval 300
```

**Terminal 2** - Paper Trader:
```bash
python -m novax.execution.paper_trader --interval 60
```

## ✅ Verification

### Check Database for Results

Run the analysis script:
```bash
cd /Users/vahidelahi/git/novax
./tools/database_analysis.sh
```

**Expected Output**:
```
═══════════════════════════════════════════════════════════
🔍 NOVAX DATABASE ANALYSIS
═══════════════════════════════════════════════════════════

📊 MARKET DATA
────────────────────────────────────────────────────────────
1m: 753 candles
5m: 753 candles
15m: 753 candles
1h: 752 candles

🚦 SIGNALS SUMMARY
────────────────────────────────────────────────────────────
Total Signals: 5              ← Should be > 0 ✅
Buy Signals: 3
Sell Signals: 2

💰 TRADES SUMMARY
────────────────────────────────────────────────────────────
Total Trades: 5               ← Should be > 0 ✅
Open Trades: 1
Closed Trades: 4
```

### Manual Database Queries

```bash
# Check signals
psql $DATABASE_URL -c "SELECT signal_uid, direction, confluence_score, status FROM signals ORDER BY created_at DESC LIMIT 10;"

# Check trades
psql $DATABASE_URL -c "SELECT trade_uid, direction, status, pnl FROM trades ORDER BY opened_at DESC LIMIT 10;"

# Check order blocks
psql $DATABASE_URL -c "SELECT COUNT(*) as total_obs FROM order_blocks;"
```

## 🔍 How It Works

### Strategy Worker Pipeline

1. **Load Candles**
   - Queries `market_data` table for HTF (1h), MTF (15m), LTF (5m)
   - Loads latest 200 candles per timeframe

2. **Detect Market Structure**
   - Identifies swing highs/lows on HTF and MTF
   - Determines trend direction (bullish/bearish/ranging)

3. **Detect Order Blocks**
   - Scans for institutional order blocks on MTF
   - Scores OBs based on:
     - Impulse strength
     - Break of structure (BOS)
     - Fresh vs mitigated
     - Volume profile

4. **Generate Signals**
   - Validates OB quality (min score: 60)
   - Checks HTF alignment
   - Calculates entry, SL, TP levels
   - Computes confluence score (0-100)
   - Filters by min confluence (65)

5. **Persist to Database**
   - Saves signals to `signals` table
   - Saves OBs to `order_blocks` table
   - Logs all metrics

### Paper Trader Pipeline

1. **Poll Pending Signals**
   - Queries `signals` table for status='pending'

2. **Check Entry Trigger**
   - Loads candles after signal creation time
   - For BUY: checks if `low <= entry_price`
   - For SELL: checks if `high >= entry_price`
   - Updates signal status to 'triggered'

3. **Open Trade**
   - Calculates position size based on risk%
   - Creates trade in `trades` table
   - Links to parent signal

4. **Monitor Open Trades**
   - Queries `trades` table for status='open'
   - Loads 1m candles for precise exit detection
   - Checks SL and TP levels

5. **Close Trade**
   - Calculates P&L
   - Updates balance
   - Sets exit reason (SL/TP)
   - Persists to database

## 📈 Success Criteria

After running in backtest mode over existing `market_data`:

✅ `./tools/database_analysis.sh` must show:
- `total_signals > 0`
- `total_trades > 0`
- Active trades might be 0 (depends on last candle)

## 🐛 Troubleshooting

### No Signals Generated

**Check 1**: Candle count
```bash
psql $DATABASE_URL -c "SELECT timeframe, COUNT(*) FROM market_data WHERE symbol='XAU/USD' GROUP BY timeframe;"
```
Need at least 50 candles per timeframe.

**Check 2**: OB detection
```bash
# Lower OB score threshold
python -m novax.workers.strategy_worker --symbol "XAU/USD" --backtest --from 2025-12-05 --to 2025-12-12 --min-ob-score 40
```

**Check 3**: Confluence threshold
```bash
# Lower confluence threshold
python -m novax.workers.strategy_worker --symbol "XAU/USD" --backtest --from 2025-12-05 --to 2025-12-12 --min-confluence 50
```

### No Trades Generated

**Check 1**: Signals exist
```bash
psql $DATABASE_URL -c "SELECT COUNT(*) FROM signals WHERE status='pending';"
```

**Check 2**: Entry price hit
```bash
# Run paper trader with verbose logging
python -m novax.execution.paper_trader --interval 30
```

**Check 3**: Timeframe mismatch
Ensure signals are generated on 5m/15m but paper trader checks 1m for entry.

### Database Connection Issues

```bash
# Test connection
psql postgresql://novax:novax@localhost:5432/novax_v2 -c "\dt"

# Check environment variables
echo $DB_HOST
echo $DB_PORT
echo $POSTGRES_DB
```

## 🎯 Next Steps

### Enhancements (Not in MVP)

1. **Live Data Integration**
   - Connect to TwelveData WebSocket
   - Auto-update market_data table

2. **Multi-Symbol Support**
   - Loop through multiple symbols
   - Symbol-specific configs

3. **Advanced Backtesting**
   - Walk-forward analysis
   - Per-candle simulation
   - Performance metrics

4. **Live Trading**
   - Broker API integration
   - Real order execution
   - Position management

5. **Integration with runner.py**
   - Add strategy_worker as async loop
   - Add paper_trader as async loop
   - Unified orchestration

## 📚 Code References

- **Strategy Worker**: `novax/workers/strategy_worker.py`
- **Paper Trader**: `novax/execution/paper_trader.py`
- **Config**: `novax/config/strategy_config.py`
- **DB Queries**: `novax/storage/candle_queries.py`
- **Signal Engine**: `novax/signals/smc_signal_engine.py` (existing)
- **OB Detector**: `novax/core/smc_order_blocks.py` (existing)
- **Structure Detector**: `novax/core/market_structure.py` (existing)

## 💡 Tips

1. **Start with backtest** to validate logic without waiting for live data
2. **Lower thresholds** if no signals generated initially
3. **Check logs** for detailed cycle information
4. **Monitor database** in real-time during runs
5. **Run paper trader separately** to see trade execution independently

---

**Result-Driven MVP**: This implementation focuses on producing tangible database results (signals + trades) using existing modules with minimal new code. Perfect for validating the full pipeline end-to-end. 🚀
