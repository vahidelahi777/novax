"""
Novax Database Usage Examples

Complete examples showing:
1. Initializing database and creating tables
2. Saving Order Blocks from SMC engine
3. Generating and persisting signals
4. Opening and closing trades with P&L tracking
5. Adding journal entries
6. Creating ML feature snapshots
7. Querying for reports and analytics
8. Exporting ML datasets

Author: Novax Team
Date: 2025
"""

from datetime import datetime, timedelta
from decimal import Decimal
from sqlalchemy import create_engine
import logging

# Novax imports
from novax.storage.models import Base, Symbol, Timeframe, SymbolType
from novax.storage.models import OrderBlockDirection, OrderBlockStatus
from novax.storage.models_extended import SignalDirection, TradeStatus, ExitReason
from novax.storage.repositories import OrderBlockRepository, SignalRepository
from novax.storage.repositories_extended import (
    TradeRepository, JournalingRepository, MLFeatureRepository,
    RepositoryFactory
)

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════
# 1. DATABASE INITIALIZATION
# ═══════════════════════════════════════════════════════════

def initialize_database(database_url: str):
    """
    Initialize database schema and reference data
    
    Example:
        engine = initialize_database("postgresql://user:pass@localhost:5432/novax")
    """
    logger.info("🔧 Initializing database...")
    
    # Create engine
    engine = create_engine(database_url, echo=False)
    
    # Create all tables
    Base.metadata.create_all(engine)
    logger.info("✅ All tables created")
    
    # Create session for seed data
    from sqlalchemy.orm import Session
    session = Session(engine)
    
    # Seed symbols
    symbols_data = [
        {"name": "XAUUSD", "type": SymbolType.METAL, "tick_size": Decimal("0.01"), "lot_size": Decimal("1")},
        {"name": "EURUSD", "type": SymbolType.FOREX, "tick_size": Decimal("0.00001"), "lot_size": Decimal("100000")},
        {"name": "US30", "type": SymbolType.INDEX, "tick_size": Decimal("1"), "lot_size": Decimal("1")},
    ]
    
    for sym_data in symbols_data:
        existing = session.query(Symbol).filter_by(name=sym_data["name"]).first()
        if not existing:
            symbol = Symbol(**sym_data)
            session.add(symbol)
            logger.info(f"✅ Created symbol: {sym_data['name']}")
    
    # Seed timeframes
    timeframes_data = [
        {"name": "M1", "seconds": 60, "display_name": "1 Minute", "sort_order": 1},
        {"name": "M5", "seconds": 300, "display_name": "5 Minutes", "sort_order": 2},
        {"name": "M15", "seconds": 900, "display_name": "15 Minutes", "sort_order": 3},
        {"name": "M30", "seconds": 1800, "display_name": "30 Minutes", "sort_order": 4},
        {"name": "H1", "seconds": 3600, "display_name": "1 Hour", "sort_order": 5},
        {"name": "H4", "seconds": 14400, "display_name": "4 Hours", "sort_order": 6},
        {"name": "D1", "seconds": 86400, "display_name": "Daily", "sort_order": 7},
    ]
    
    for tf_data in timeframes_data:
        existing = session.query(Timeframe).filter_by(name=tf_data["name"]).first()
        if not existing:
            timeframe = Timeframe(**tf_data)
            session.add(timeframe)
            logger.info(f"✅ Created timeframe: {tf_data['name']}")
    
    session.commit()
    session.close()
    
    logger.info("✅ Database initialized successfully")
    return engine


# ═══════════════════════════════════════════════════════════
# 2. SAVING ORDER BLOCKS
# ═══════════════════════════════════════════════════════════

def example_save_order_block():
    """Example: Save Order Block from SMC engine to database"""
    
    # Assume we have an engine
    engine = create_engine("postgresql://localhost/novax")
    factory = RepositoryFactory(engine)
    ob_repo, _, _, _, _, session = factory.get_repositories()
    
    try:
        # Simulate OrderBlock from SMC engine
        from novax.core.types import OrderBlock as OrderBlockType
        
        # Create OB (normally from SMC detector)
        ob = OrderBlockType(
            type="bullish",
            zone_high=2650.50,
            zone_low=2648.30,
            creation_time=datetime.now(),
            creation_price=2649.00,
            creation_index=100,
            impulse_strength=8.5,
            roc_value=2.45,
            volume_spike=True,
            volume_ratio=2.3,
            liquidity_sweep=True,
            sweep_direction="buy_side",
            has_fvg_alignment=True,
            fvg_zone=(2648.00, 2648.50),
            touch_count=0
        )
        
        # Score breakdown from SMC engine
        score_breakdown = {
            "total": 85.5,
            "freshness": 20,
            "impulse": 17,
            "location": 12,
            "htf_alignment": 15,
            "roc_bonus": 10,
            "volume_bonus": 5,
            "sweep_bonus": 3,
            "fvg_bonus": 3.5
        }
        
        # Save to database
        db_ob = ob_repo.save_order_block(
            ob=ob,
            symbol_name="XAUUSD",
            timeframe_name="M15",
            ob_score_breakdown=score_breakdown
        )
        
        logger.info(f"✅ Saved OrderBlock: ID={db_ob.id}, Score={db_ob.ob_score}")
        
        # Query active OBs
        active_obs = ob_repo.get_active_order_blocks(
            symbol_name="XAUUSD",
            timeframe_name="M15",
            min_score=70.0
        )
        
        logger.info(f"📊 Found {len(active_obs)} active OBs with score >= 70")
        
        return db_ob
        
    finally:
        session.close()


# ═══════════════════════════════════════════════════════════
# 3. GENERATING AND PERSISTING SIGNALS
# ═══════════════════════════════════════════════════════════

def example_generate_signal(ob_id: int):
    """Example: Generate signal and persist to database"""
    
    engine = create_engine("postgresql://localhost/novax")
    factory = RepositoryFactory(engine)
    _, signal_repo, _, _, _, session = factory.get_repositories()
    
    try:
        # Simulate Signal from signal engine
        from novax.core.types import Signal as SignalType, ConfluenceScore
        
        signal = SignalType(
            signal_uid=f"SIG_{int(datetime.now().timestamp())}",
            direction="long",
            entry_type="limit",
            created_at=datetime.now(),
            entry_price=2649.00,
            stop_loss=2647.50,
            take_profit=[2651.00, 2653.00, 2655.00],
            risk_reward=2.0,
            ob_score=85.5,
            confluence=ConfluenceScore(
                total=82.5,
                htf_alignment=15,
                ob_quality=18,
                location=12,
                mitigation=10,
                liquidity_sweep=10,
                fvg_alignment=10,
                risk_reward=7.5
            ),
            reasons=["HTF bullish trend", "Fresh OB", "Liquidity sweep", "FVG alignment"],
            tags=["high_confluence", "session_open"],
            htf_trend="bullish",
            ltf_confirmation="BOS"
        )
        
        # Save to database
        db_signal = signal_repo.save_signal(
            signal=signal,
            symbol_name="XAUUSD",
            timeframe_name="M15",
            htf_timeframe_name="H1",
            ob_id=ob_id
        )
        
        logger.info(f"✅ Saved Signal: UID={db_signal.signal_uid}, Confluence={db_signal.confluence_score}")
        
        # List active signals
        active_signals = signal_repo.list_active_signals(
            symbol_name="XAUUSD",
            min_confluence=70.0
        )
        
        logger.info(f"📊 Found {len(active_signals)} active signals with confluence >= 70")
        
        return db_signal
        
    finally:
        session.close()


# ═══════════════════════════════════════════════════════════
# 4. OPENING AND CLOSING TRADES
# ═══════════════════════════════════════════════════════════

def example_trade_lifecycle(signal_uid: str):
    """Example: Complete trade lifecycle with P&L tracking"""
    
    engine = create_engine("postgresql://localhost/novax")
    factory = RepositoryFactory(engine)
    _, _, trade_repo, _, _, session = factory.get_repositories()
    
    try:
        # ===== OPEN TRADE =====
        trade = trade_repo.open_trade(
            signal_uid=signal_uid,
            symbol_name="XAUUSD",
            direction="long",
            entry_price=Decimal("2649.00"),
            position_size=Decimal("0.1"),  # 0.1 lot
            stop_loss=Decimal("2647.50"),
            take_profit=Decimal("2651.00"),
            balance_before=Decimal("10000.00"),
            equity_before=Decimal("10000.00"),
            commission=Decimal("5.00"),
            opened_at=datetime.now()
        )
        
        logger.info(f"✅ Opened Trade: UID={trade.trade_uid}, Entry={trade.entry_price}")
        
        # ===== SIMULATE PRICE UPDATES (MAE/MFE) =====
        # During trade, update MAE/MFE on every tick
        trade_repo.update_mae_mfe(trade.trade_uid, Decimal("2648.00"))  # Adverse move
        trade_repo.update_mae_mfe(trade.trade_uid, Decimal("2651.50"))  # Favorable move
        trade_repo.update_mae_mfe(trade.trade_uid, Decimal("2652.00"))  # New MFE
        
        # ===== CLOSE TRADE =====
        closed_trade = trade_repo.close_trade(
            trade_uid=trade.trade_uid,
            exit_price=Decimal("2651.00"),  # Hit TP1
            exit_reason=ExitReason.TP1_HIT,
            balance_after=Decimal("10200.00"),
            equity_after=Decimal("10200.00"),
            commission_exit=Decimal("5.00"),
            swap=Decimal("0.50"),
            slippage=Decimal("0.50"),
            closed_at=datetime.now() + timedelta(hours=2)
        )
        
        logger.info(
            f"✅ Closed Trade: UID={closed_trade.trade_uid}\n"
            f"   P&L: ${closed_trade.pnl_absolute} ({closed_trade.pnl_percent:.2f}%)\n"
            f"   R-Multiple: {closed_trade.pnl_r_multiple:.2f}R\n"
            f"   MAE: {closed_trade.mae_r:.2f}R, MFE: {closed_trade.mfe_r:.2f}R\n"
            f"   Holding Time: {closed_trade.holding_time_hours:.1f}h"
        )
        
        # ===== PERFORMANCE METRICS =====
        metrics = trade_repo.get_performance_metrics(
            symbol_name="XAUUSD",
            start_date=datetime.now() - timedelta(days=30)
        )
        
        logger.info(
            f"📊 Performance (Last 30 Days):\n"
            f"   Total Trades: {metrics['total_trades']}\n"
            f"   Win Rate: {metrics['win_rate']}%\n"
            f"   Avg R-Multiple: {metrics['avg_r_multiple']}R\n"
            f"   Total P&L: ${metrics['total_pnl']}"
        )
        
        return closed_trade
        
    finally:
        session.close()


# ═══════════════════════════════════════════════════════════
# 5. JOURNALING
# ═══════════════════════════════════════════════════════════

def example_journaling(trade_uid: str):
    """Example: Add journal entries for trade"""
    
    engine = create_engine("postgresql://localhost/novax")
    factory = RepositoryFactory(engine)
    _, _, _, journal_repo, _, session = factory.get_repositories()
    
    try:
        # ===== PRE-TRADE JOURNAL =====
        pre_entry = journal_repo.add_journal_entry(
            trade_uid=trade_uid,
            entry_type="pre_trade",
            note="Setup looks clean. Fresh OB with liquidity sweep and FVG alignment. "
                 "HTF trend is bullish. Waiting for price to reach OB zone.",
            emotion="confident",
            confidence_level=8,
            tags=["high_probability", "patient_entry"]
        )
        
        logger.info(f"✅ Pre-trade journal added")
        
        # ===== POST-TRADE JOURNAL =====
        post_entry = journal_repo.add_journal_entry(
            trade_uid=trade_uid,
            entry_type="post_trade",
            note="Trade hit TP1 as expected. Price respected the OB zone perfectly. "
                 "Should have held for TP2 but stuck to plan.",
            emotion="satisfied",
            confidence_level=9,
            tags=["winner", "followed_plan"],
            screenshots={
                "before_url": "https://imgur.com/screenshot1.png",
                "entry_url": "https://imgur.com/screenshot2.png",
                "exit_url": "https://imgur.com/screenshot3.png"
            },
            lessons={
                "what_went_well": "Perfect entry timing, respected stop loss placement",
                "what_went_wrong": "Could have used trailing stop after TP1",
                "lessons_learned": "Trust the process when all confluence factors align",
                "action_items": ["Practice trailing stops", "Review session statistics"]
            }
        )
        
        logger.info(f"✅ Post-trade journal added")
        
        # ===== RETRIEVE ALL ENTRIES =====
        entries = journal_repo.get_journal_entries_for_trade(trade_uid)
        logger.info(f"📖 Found {len(entries)} journal entries for trade")
        
        return entries
        
    finally:
        session.close()


# ═══════════════════════════════════════════════════════════
# 6. ML FEATURE SNAPSHOTS
# ═══════════════════════════════════════════════════════════

def example_ml_features(ob_id: int, signal_uid: str, trade_uid: str):
    """Example: Create ML feature snapshots for training"""
    
    engine = create_engine("postgresql://localhost/novax")
    factory = RepositoryFactory(engine)
    _, _, _, _, ml_repo, session = factory.get_repositories()
    
    try:
        # ===== SNAPSHOT AT OB CREATION =====
        ob_snapshot = ml_repo.save_feature_snapshot(
            symbol_name="XAUUSD",
            timeframe_name="M15",
            snapshot_type="ob_creation",
            features={
                "current_price": 2649.00,
                "atr_14": 12.34,
                "roc_5": 2.45,
                "htf_trend": "bullish",
                "ob_direction": "bullish",
                "ob_score": 85.5,
                "ob_touches": 0,
                "ob_volume_spike": True,
                "ob_liquidity_sweep": True,
                "ob_fvg_alignment": True,
                "premium_discount": "discount",
                "distance_from_range_mid": -25.5,
                "hour_of_day": 14,
                "day_of_week": 2,
                "session": "new_york",
                "market_structure": "bullish",
                "last_bos_type": "bullish_bos"
            },
            label_name="ob_quality_after_24h",
            label_value=1.0,  # 1 = OB worked, 0 = OB failed
            label_categorical="success",
            horizon_seconds=86400,  # 24 hours
            horizon_candles=96,  # 96 x M15 candles
            dataset_version="v1",
            split="train",
            ob_id=ob_id
        )
        
        logger.info(f"✅ Saved ML snapshot: OB creation")
        
        # ===== SNAPSHOT AT SIGNAL GENERATION =====
        signal_snapshot = ml_repo.save_feature_snapshot(
            symbol_name="XAUUSD",
            timeframe_name="M15",
            snapshot_type="signal_generation",
            features={
                "current_price": 2649.00,
                "atr_14": 12.34,
                "roc_5": 2.45,
                "signal_direction": "long",
                "signal_confluence": 82.5,
                "htf_alignment_score": 15,
                "ob_quality_score": 18,
                "location_score": 12,
                "mitigation_score": 10,
                "liquidity_sweep_score": 10,
                "fvg_alignment_score": 10,
                "risk_reward_score": 7.5,
                "risk_reward_ratio": 2.0,
                "ob_freshness": "fresh",
                "time_since_ob_creation": 300,  # seconds
                "hour_of_day": 14,
                "session": "new_york"
            },
            label_name="signal_outcome_r_multiple",
            label_value=2.1,  # 2.1R gain
            label_categorical="winner",
            horizon_seconds=7200,  # 2 hours
            horizon_candles=8,
            dataset_version="v1",
            split="train",
            ob_id=ob_id,
            signal_uid=signal_uid
        )
        
        logger.info(f"✅ Saved ML snapshot: Signal generation")
        
        # ===== SNAPSHOT AT TRADE ENTRY =====
        entry_snapshot = ml_repo.save_feature_snapshot(
            symbol_name="XAUUSD",
            timeframe_name="M15",
            snapshot_type="trade_entry",
            features={
                "entry_price": 2649.00,
                "stop_loss": 2647.50,
                "take_profit": 2651.00,
                "risk_reward": 2.0,
                "position_size": 0.1,
                "current_atr": 12.34,
                "sl_in_atr": 0.12,
                "account_balance": 10000.00,
                "risk_percent": 1.5,
                "time_in_session": 120,  # minutes
                "open_trades_count": 0
            },
            label_name="trade_outcome_r_multiple",
            label_value=2.0,
            label_categorical="tp1_hit",
            horizon_seconds=7200,
            horizon_candles=8,
            dataset_version="v1",
            split="train",
            ob_id=ob_id,
            signal_uid=signal_uid,
            trade_uid=trade_uid
        )
        
        logger.info(f"✅ Saved ML snapshot: Trade entry")
        
        return [ob_snapshot, signal_snapshot, entry_snapshot]
        
    finally:
        session.close()


# ═══════════════════════════════════════════════════════════
# 7. EXPORTING ML DATASETS
# ═══════════════════════════════════════════════════════════

def example_export_ml_dataset():
    """Example: Export ML dataset for training"""
    
    engine = create_engine("postgresql://localhost/novax")
    factory = RepositoryFactory(engine)
    _, _, _, _, ml_repo, session = factory.get_repositories()
    
    try:
        # ===== EXPORT TRAINING DATA =====
        train_df = ml_repo.export_ml_dataset(
            dataset_version="v1",
            split="train",
            label_name="signal_outcome_r_multiple",
            start_date=datetime.now() - timedelta(days=90)
        )
        
        logger.info(
            f"✅ Exported Training Dataset:\n"
            f"   Rows: {len(train_df)}\n"
            f"   Features: {len(train_df.columns)}\n"
            f"   Columns: {list(train_df.columns[:10])}..."
        )
        
        # ===== EXPORT VALIDATION DATA =====
        val_df = ml_repo.export_ml_dataset(
            dataset_version="v1",
            split="val",
            label_name="signal_outcome_r_multiple"
        )
        
        logger.info(f"✅ Exported Validation Dataset: {len(val_df)} rows")
        
        # Save to CSV for training
        train_df.to_csv("ml_train_data.csv", index=False)
        val_df.to_csv("ml_val_data.csv", index=False)
        
        logger.info("✅ Datasets saved to CSV files")
        
        return train_df, val_df
        
    finally:
        session.close()


# ═══════════════════════════════════════════════════════════
# 8. COMPLETE WORKFLOW EXAMPLE
# ═══════════════════════════════════════════════════════════

def complete_workflow_example():
    """
    Complete end-to-end workflow:
    OB Detection → Signal Generation → Trade Execution → Journaling → ML Features
    """
    
    logger.info("\n" + "="*60)
    logger.info("COMPLETE NOVAX DATABASE WORKFLOW")
    logger.info("="*60 + "\n")
    
    # Initialize database
    engine = initialize_database("postgresql://localhost/novax")
    
    # 1. Save Order Block
    logger.info("\n📍 Step 1: Save Order Block")
    db_ob = example_save_order_block()
    
    # 2. Generate Signal
    logger.info("\n🎯 Step 2: Generate Signal")
    db_signal = example_generate_signal(ob_id=db_ob.id)
    
    # 3. Execute Trade
    logger.info("\n💰 Step 3: Execute Trade")
    db_trade = example_trade_lifecycle(signal_uid=db_signal.signal_uid)
    
    # 4. Add Journal Entries
    logger.info("\n📖 Step 4: Add Journal Entries")
    journal_entries = example_journaling(trade_uid=db_trade.trade_uid)
    
    # 5. Create ML Snapshots
    logger.info("\n🤖 Step 5: Create ML Feature Snapshots")
    ml_snapshots = example_ml_features(
        ob_id=db_ob.id,
        signal_uid=db_signal.signal_uid,
        trade_uid=db_trade.trade_uid
    )
    
    # 6. Export ML Dataset
    logger.info("\n📊 Step 6: Export ML Dataset")
    train_df, val_df = example_export_ml_dataset()
    
    logger.info("\n" + "="*60)
    logger.info("✅ WORKFLOW COMPLETED SUCCESSFULLY")
    logger.info("="*60 + "\n")


# ═══════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    # Run complete workflow
    complete_workflow_example()
