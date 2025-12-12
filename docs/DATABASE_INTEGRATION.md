# Novax Database Integration Guide

Complete guide for integrating the Novax database layer into your trading system.

## Table of Contents

1. [Quick Start](#quick-start)
2. [Architecture Overview](#architecture-overview)
3. [Core Workflows](#core-workflows)
4. [Integration Patterns](#integration-patterns)
5. [Query Examples](#query-examples)
6. [Performance Tips](#performance-tips)

---

## Quick Start

### 1. Database Setup

```python
from sqlalchemy import create_engine
from novax.storage.models import Base, Symbol, Timeframe, SymbolType
from novax.storage.repositories_extended import RepositoryFactory

# Create engine
DATABASE_URL = "postgresql://user:password@localhost:5432/novax"
engine = create_engine(DATABASE_URL, echo=False)

# Create all tables
Base.metadata.create_all(engine)

# Initialize repository factory
factory = RepositoryFactory(engine)
ob_repo, signal_repo, trade_repo, journal_repo, ml_repo, session = factory.get_repositories()
```

### 2. Seed Reference Data

```python
from sqlalchemy.orm import Session
from decimal import Decimal

session = Session(engine)

# Add symbols
symbols = [
    Symbol(name="XAUUSD", type=SymbolType.METAL, tick_size=Decimal("0.01"), lot_size=Decimal("1")),
    Symbol(name="EURUSD", type=SymbolType.FOREX, tick_size=Decimal("0.00001"), lot_size=Decimal("100000")),
]
session.add_all(symbols)

# Add timeframes
timeframes = [
    Timeframe(name="M5", seconds=300, display_name="5 Minutes", sort_order=1),
    Timeframe(name="M15", seconds=900, display_name="15 Minutes", sort_order=2),
    Timeframe(name="H1", seconds=3600, display_name="1 Hour", sort_order=3),
]
session.add_all(timeframes)

session.commit()
```

---

## Architecture Overview

### Entity Relationships

```
Symbol ──┬── OrderBlock
         ├── MarketStructureState
         ├── Signal
         ├── Trade
         └── MLFeatureSnapshot

Timeframe ──┬── OrderBlock
            ├── MarketStructureState
            ├── Signal
            └── MLFeatureSnapshot

OrderBlock ──┬── Signal
             └── MLFeatureSnapshot

Signal ──┬── Trade
         └── MLFeatureSnapshot

Trade ──┬── JournalingEntry
        └── MLFeatureSnapshot
```

### Repository Pattern

```python
# All repositories share a session for transaction consistency
ob_repo, signal_repo, trade_repo, journal_repo, ml_repo, session = factory.get_repositories()

try:
    # Do work
    db_ob = ob_repo.save_order_block(...)
    db_signal = signal_repo.save_signal(...)
    session.commit()
except Exception as e:
    session.rollback()
    raise
finally:
    session.close()
```

---

## Core Workflows

### Workflow 1: Order Block Detection → Database

```python
from novax.smc.order_block_detector import OrderBlockDetector
from novax.storage.repositories import OrderBlockRepository

# Detect OBs (from your SMC engine)
detector = OrderBlockDetector(...)
obs = detector.detect_order_blocks(candles, timeframe="M15")

# Save to database
ob_repo = OrderBlockRepository(session)

for ob in obs:
    score_breakdown = {
        "total": ob.total_score,
        "freshness": ob.freshness_score,
        "impulse": ob.impulse_score,
        # ... other scores
    }
    
    db_ob = ob_repo.save_order_block(
        ob=ob,
        symbol_name="XAUUSD",
        timeframe_name="M15",
        ob_score_breakdown=score_breakdown
    )
    
    print(f"✅ Saved OB: ID={db_ob.id}, Score={db_ob.ob_score}")
```

### Workflow 2: Signal Generation → Database

```python
from novax.signals.smc_signal_engine import SMCSignalEngine
from novax.storage.repositories import SignalRepository

# Generate signal (from your signal engine)
signal_engine = SMCSignalEngine(...)
signal = signal_engine.generate_signal(...)

# Save to database
signal_repo = SignalRepository(session)

db_signal = signal_repo.save_signal(
    signal=signal,
    symbol_name="XAUUSD",
    timeframe_name="M15",
    htf_timeframe_name="H1",
    ob_id=db_ob.id  # Link to OrderBlock
)

print(f"✅ Saved Signal: UID={db_signal.signal_uid}, Confluence={db_signal.confluence_score}")
```

### Workflow 3: Trade Execution → P&L Tracking

```python
from novax.storage.repositories_extended import TradeRepository
from decimal import Decimal

trade_repo = TradeRepository(session)

# Open trade
trade = trade_repo.open_trade(
    signal_uid=db_signal.signal_uid,
    symbol_name="XAUUSD",
    direction="long",
    entry_price=Decimal("2649.00"),
    position_size=Decimal("0.1"),
    stop_loss=Decimal("2647.50"),
    take_profit=Decimal("2651.00"),
    balance_before=Decimal("10000.00"),
    equity_before=Decimal("10000.00"),
    commission=Decimal("5.00")
)

# Update MAE/MFE during trade (on every tick)
trade_repo.update_mae_mfe(trade.trade_uid, current_price)

# Close trade
closed_trade = trade_repo.close_trade(
    trade_uid=trade.trade_uid,
    exit_price=Decimal("2651.00"),
    exit_reason=ExitReason.TP1_HIT,
    balance_after=Decimal("10200.00"),
    equity_after=Decimal("10200.00"),
    commission_exit=Decimal("5.00")
)

print(f"P&L: {closed_trade.pnl_r_multiple:.2f}R")
```

### Workflow 4: Trade Journaling

```python
from novax.storage.repositories_extended import JournalingRepository

journal_repo = JournalingRepository(session)

# Pre-trade journal
journal_repo.add_journal_entry(
    trade_uid=trade.trade_uid,
    entry_type="pre_trade",
    note="Setup looks clean with all confluence factors aligned.",
    emotion="confident",
    confidence_level=8,
    tags=["high_probability"]
)

# Post-trade journal with lessons
journal_repo.add_journal_entry(
    trade_uid=trade.trade_uid,
    entry_type="post_trade",
    note="Trade executed perfectly according to plan.",
    emotion="satisfied",
    confidence_level=9,
    tags=["winner", "followed_plan"],
    screenshots={
        "entry_url": "https://imgur.com/entry.png",
        "exit_url": "https://imgur.com/exit.png"
    },
    lessons={
        "what_went_well": "Perfect entry timing",
        "lessons_learned": "Trust the process",
        "action_items": ["Review session statistics"]
    }
)
```

### Workflow 5: ML Feature Store

```python
from novax.storage.repositories_extended import MLFeatureRepository

ml_repo = MLFeatureRepository(session)

# Snapshot at signal generation
snapshot = ml_repo.save_feature_snapshot(
    symbol_name="XAUUSD",
    timeframe_name="M15",
    snapshot_type="signal_generation",
    features={
        "current_price": 2649.00,
        "atr_14": 12.34,
        "roc_5": 2.45,
        "signal_confluence": 82.5,
        "htf_alignment_score": 15,
        "ob_quality_score": 18,
        # ... many more features
    },
    label_name="signal_outcome_r_multiple",
    label_value=2.1,  # Outcome: 2.1R
    label_categorical="winner",
    horizon_seconds=7200,
    dataset_version="v1",
    split="train",
    signal_uid=db_signal.signal_uid
)

# Export dataset for ML training
train_df = ml_repo.export_ml_dataset(
    dataset_version="v1",
    split="train",
    label_name="signal_outcome_r_multiple"
)

train_df.to_csv("ml_training_data.csv", index=False)
```

---

## Integration Patterns

### Pattern 1: Background Task for OB Updates

```python
import schedule
import time

def update_order_block_status():
    """Background task to update OB status based on price action"""
    
    engine = create_engine(DATABASE_URL)
    ob_repo = OrderBlockRepository(Session(engine))
    
    # Get active OBs
    active_obs = ob_repo.get_active_order_blocks("XAUUSD")
    
    # Check each OB against current price
    for ob in active_obs:
        if is_mitigated(ob, current_price):
            ob_repo.update_ob_status(
                ob_id=ob.id,
                status=OrderBlockStatus.MITIGATED,
                mitigation_time=datetime.now()
            )

# Schedule every 5 minutes
schedule.every(5).minutes.do(update_order_block_status)

while True:
    schedule.run_pending()
    time.sleep(1)
```

### Pattern 2: Signal Scanner with Database Integration

```python
def scan_and_generate_signals():
    """Scan for signals and persist to database"""
    
    engine = create_engine(DATABASE_URL)
    factory = RepositoryFactory(engine)
    ob_repo, signal_repo, _, _, _, session = factory.get_repositories()
    
    try:
        # Get fresh OBs
        fresh_obs = ob_repo.get_active_order_blocks(
            symbol_name="XAUUSD",
            min_score=70.0
        )
        
        # Generate signals
        signal_engine = SMCSignalEngine(...)
        
        for ob in fresh_obs:
            signal = signal_engine.check_signal(ob, ...)
            
            if signal:
                db_signal = signal_repo.save_signal(
                    signal=signal,
                    symbol_name="XAUUSD",
                    timeframe_name="M15",
                    htf_timeframe_name="H1",
                    ob_id=ob.id
                )
                
                # Send notification
                send_telegram_notification(db_signal)
        
        session.commit()
        
    except Exception as e:
        session.rollback()
        logger.error(f"Error: {e}")
    finally:
        session.close()
```

### Pattern 3: Trade Monitor with MAE/MFE Updates

```python
def monitor_open_trades():
    """Monitor open trades and update MAE/MFE"""
    
    engine = create_engine(DATABASE_URL)
    trade_repo = TradeRepository(Session(engine))
    
    # Get open trades
    open_trades = trade_repo.list_trades(status=TradeStatus.OPEN)
    
    for trade in open_trades:
        # Get current price
        current_price = get_current_price(trade.symbol.name)
        
        # Update MAE/MFE
        trade_repo.update_mae_mfe(trade.trade_uid, current_price)
        
        # Check exit conditions
        if should_close_trade(trade, current_price):
            trade_repo.close_trade(
                trade_uid=trade.trade_uid,
                exit_price=current_price,
                exit_reason=determine_exit_reason(trade, current_price),
                balance_after=get_account_balance(),
                equity_after=get_account_equity()
            )
```

---

## Query Examples

### Get Active OBs with High Quality

```python
from novax.storage.models import OrderBlock, Symbol, Timeframe, OrderBlockStatus

active_obs = session.query(OrderBlock).join(Symbol).join(Timeframe).filter(
    Symbol.name == "XAUUSD",
    Timeframe.name == "M15",
    OrderBlock.status.in_([OrderBlockStatus.FRESH, OrderBlockStatus.TOUCHED]),
    OrderBlock.ob_score >= 80.0,
    OrderBlock.deleted_at.is_(None)
).order_by(OrderBlock.ob_score.desc()).all()
```

### Get Recent Signals with Confluence > 75

```python
from novax.storage.models_extended import Signal, SignalStatus

recent_signals = session.query(Signal).join(Symbol).filter(
    Symbol.name == "XAUUSD",
    Signal.confluence_score >= 75.0,
    Signal.status == SignalStatus.PENDING,
    Signal.created_at >= datetime.now() - timedelta(days=7)
).order_by(Signal.confluence_score.desc()).limit(10).all()
```

### Get Winning Trades Last Month

```python
from novax.storage.models_extended import Trade, TradeStatus

winners = session.query(Trade).join(Symbol).filter(
    Symbol.name == "XAUUSD",
    Trade.status == TradeStatus.CLOSED,
    Trade.pnl_r_multiple > 0,
    Trade.opened_at >= datetime.now() - timedelta(days=30)
).order_by(Trade.pnl_r_multiple.desc()).all()

for trade in winners:
    print(f"Trade: {trade.trade_uid}, R: {trade.pnl_r_multiple:.2f}R")
```

### Export ML Dataset for Specific Label

```python
from novax.storage.models_extended import MLFeatureSnapshot

snapshots = session.query(MLFeatureSnapshot).filter(
    MLFeatureSnapshot.label_name == "signal_outcome_r_multiple",
    MLFeatureSnapshot.split == "train",
    MLFeatureSnapshot.dataset_version == "v1"
).all()

# Convert to DataFrame
import pandas as pd
rows = [{"id": s.id, "snapshot_time": s.snapshot_time, **s.features, "label": s.label_value} for s in snapshots]
df = pd.DataFrame(rows)
```

---

## Performance Tips

### 1. Use Indexes for Time-Series Queries

All models have indexes on `(symbol_id, created_at)` for fast time-series queries.

```python
# This query will use index
session.query(OrderBlock).filter(
    OrderBlock.symbol_id == 1,
    OrderBlock.created_at >= start_date
).order_by(OrderBlock.created_at.desc())
```

### 2. Use JSONB Queries Efficiently

```python
# Fast JSONB query (uses GIN index)
from sqlalchemy.dialects.postgresql import JSONB

snapshots = session.query(MLFeatureSnapshot).filter(
    MLFeatureSnapshot.features['current_price'].astext.cast(Float) > 2650.0
).all()
```

### 3. Batch Inserts for Bulk Data

```python
# Instead of adding one by one
for ob in obs:
    session.add(OrderBlock(...))
    session.commit()  # Slow!

# Use bulk insert
obs_list = [OrderBlock(...) for ob in obs]
session.bulk_save_objects(obs_list)
session.commit()  # Fast!
```

### 4. Use Eager Loading for Relationships

```python
from sqlalchemy.orm import joinedload

# Avoid N+1 queries
signals = session.query(Signal).options(
    joinedload(Signal.order_block),
    joinedload(Signal.symbol),
    joinedload(Signal.timeframe)
).filter(Signal.status == SignalStatus.PENDING).all()
```

### 5. Connection Pooling

```python
from sqlalchemy.pool import QueuePool

engine = create_engine(
    DATABASE_URL,
    poolclass=QueuePool,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True  # Check connection before using
)
```

---

## Migration Strategy

### From Existing Database

If you have existing data, use Alembic for migrations:

```bash
# Initialize Alembic
alembic init alembic

# Create migration
alembic revision --autogenerate -m "Initial schema"

# Apply migration
alembic upgrade head
```

### Gradual Migration

```python
# Phase 1: Run both systems in parallel
old_db = ExistingDatabaseManager()
new_db = RepositoryFactory(engine)

# Save to both
old_db.save_signal(signal)
signal_repo.save_signal(signal)

# Phase 2: Read from new, write to both
# Phase 3: Fully migrate to new system
```

---

## Next Steps

1. ✅ **Database Schema**: Complete (8 core entities, 1,150+ lines)
2. ✅ **Repository Layer**: Complete (CRUD operations, query helpers)
3. ✅ **Usage Examples**: Complete (end-to-end workflows)
4. 🔄 **Alembic Migrations**: Setup migration system
5. 🔄 **Integration**: Connect to signal engine and telegram notifier
6. 🔄 **Testing**: Unit tests for repositories and queries

---

## Support

For questions or issues:
- Review `examples/database_usage.py` for complete examples
- Check repository methods in `novax/storage/repositories.py`
- Refer to model definitions in `novax/storage/models.py`

---

**Happy Trading! 🚀**
