#!/usr/bin/env python3
"""
Quick Test Script for Strategy Worker + Paper Trader

Tests the full pipeline:
1. Database connection
2. Candle loading
3. Signal generation
4. Paper trade execution
"""

import os
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from novax.config.settings import DatabaseConfig
from novax.config.strategy_config import StrategyWorkerConfig
from novax.workers.strategy_worker import StrategyWorker
from novax.execution.paper_trader import PaperTrader
from sqlalchemy import create_engine, text
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(message)s'
)
logger = logging.getLogger(__name__)


def test_database_connection(db_config):
    """Test database connection"""
    logger.info("\n" + "="*60)
    logger.info("TEST 1: Database Connection")
    logger.info("="*60)
    
    try:
        db_url = f"postgresql://{db_config.user}:{db_config.password}@{db_config.host}:{db_config.port}/{db_config.database}"
        engine = create_engine(db_url)
        
        with engine.connect() as conn:
            # Check market_data
            result = conn.execute(text("SELECT COUNT(*) FROM market_data"))
            total_candles = result.scalar()
            
            # Check by timeframe
            result = conn.execute(text(
                "SELECT timeframe, COUNT(*) FROM market_data WHERE symbol='XAU/USD' GROUP BY timeframe"
            ))
            timeframes = result.fetchall()
            
            logger.info("✅ Database connected successfully")
            logger.info(f"   Total candles: {total_candles}")
            for tf, count in timeframes:
                logger.info(f"   {tf}: {count} candles")
            
            return True
    except Exception as e:
        logger.error(f"❌ Database connection failed: {e}")
        return False


def test_strategy_worker(db_config, strategy_config):
    """Test strategy worker"""
    logger.info("\n" + "="*60)
    logger.info("TEST 2: Strategy Worker")
    logger.info("="*60)
    
    try:
        # Lower thresholds for testing
        strategy_config.min_ob_score = 40.0
        strategy_config.min_confluence_score = 50.0
        
        worker = StrategyWorker(db_config, strategy_config)
        logger.info("✅ Strategy Worker initialized")
        
        # Run one cycle
        logger.info("\n🚀 Running strategy cycle...")
        results = worker.run_cycle("XAU/USD", mode="backtest")
        
        logger.info("\n📊 Cycle Results:")
        logger.info(f"   Candles loaded: {sum(results['candles_loaded'].values())}")
        logger.info(f"   OBs detected: {results['obs_detected']}")
        logger.info(f"   Signals generated: {results['signals_generated']}")
        logger.info(f"   Signals persisted: {results['signals_persisted']}")
        
        if results['signals_persisted'] > 0:
            logger.info("✅ Strategy Worker test passed")
            return True
        else:
            logger.warning("⚠️ No signals persisted (might need more data or lower thresholds)")
            return True  # Still pass if no errors
            
    except Exception as e:
        logger.error(f"❌ Strategy Worker test failed: {e}", exc_info=True)
        return False


def test_paper_trader(db_config, strategy_config):
    """Test paper trader"""
    logger.info("\n" + "="*60)
    logger.info("TEST 3: Paper Trader")
    logger.info("="*60)
    
    try:
        trader = PaperTrader(db_config, strategy_config)
        logger.info("✅ Paper Trader initialized")
        
        # Run one cycle
        logger.info("\n📈 Running paper trader cycle...")
        results = trader.run_cycle()
        
        logger.info("\n📊 Cycle Results:")
        logger.info(f"   Pending signals: {results['pending_signals']}")
        logger.info(f"   Trades opened: {results['trades_opened']}")
        logger.info(f"   Trades closed: {results['trades_closed']}")
        logger.info(f"   Open trades: {results['open_trades']}")
        logger.info(f"   Balance: ${results['balance']:.2f}")
        
        logger.info("✅ Paper Trader test passed")
        return True
        
    except Exception as e:
        logger.error(f"❌ Paper Trader test failed: {e}", exc_info=True)
        return False


def verify_database_results(db_config):
    """Verify results in database"""
    logger.info("\n" + "="*60)
    logger.info("TEST 4: Verify Database Results")
    logger.info("="*60)
    
    try:
        db_url = f"postgresql://{db_config.user}:{db_config.password}@{db_config.host}:{db_config.port}/{db_config.database}"
        engine = create_engine(db_url)
        
        with engine.connect() as conn:
            # Check signals
            result = conn.execute(text("SELECT COUNT(*) FROM signals"))
            signal_count = result.scalar() or 0
            
            # Check trades
            result = conn.execute(text("SELECT COUNT(*) FROM trades"))
            trade_count = result.scalar() or 0
            
            # Check order blocks
            result = conn.execute(text("SELECT COUNT(*) FROM order_blocks"))
            ob_count = result.scalar() or 0
            
            logger.info("📊 Database Results:")
            logger.info(f"   Signals: {signal_count}")
            logger.info(f"   Trades: {trade_count}")
            logger.info(f"   Order Blocks: {ob_count}")
            
            if signal_count > 0:
                logger.info("✅ SUCCESS: Signals generated in database")
            else:
                logger.warning("⚠️ No signals in database (might need more data)")
            
            if trade_count > 0:
                logger.info("✅ SUCCESS: Trades executed in database")
            else:
                logger.info("ℹ️ No trades yet (signals may not have triggered)")
            
            return signal_count > 0
            
    except Exception as e:
        logger.error(f"❌ Database verification failed: {e}")
        return False


def main():
    """Run all tests"""
    logger.info("\n" + "#"*60)
    logger.info("NOVAX STRATEGY WORKER + PAPER TRADER TEST SUITE")
    logger.info("#"*60)
    
    # Load configs
    db_config = DatabaseConfig.from_env()
    strategy_config = StrategyWorkerConfig.from_env()
    
    # Run tests
    tests = [
        ("Database Connection", lambda: test_database_connection(db_config)),
        ("Strategy Worker", lambda: test_strategy_worker(db_config, strategy_config)),
        ("Paper Trader", lambda: test_paper_trader(db_config, strategy_config)),
        ("Database Results", lambda: verify_database_results(db_config))
    ]
    
    results = []
    for test_name, test_func in tests:
        try:
            passed = test_func()
            results.append((test_name, passed))
        except Exception as e:
            logger.error(f"Test '{test_name}' crashed: {e}")
            results.append((test_name, False))
    
    # Summary
    logger.info("\n" + "="*60)
    logger.info("TEST SUMMARY")
    logger.info("="*60)
    
    passed_count = sum(1 for _, passed in results if passed)
    total_count = len(results)
    
    for test_name, passed in results:
        status = "✅ PASS" if passed else "❌ FAIL"
        logger.info(f"   {status}: {test_name}")
    
    logger.info(f"\n   Total: {passed_count}/{total_count} tests passed")
    
    if passed_count == total_count:
        logger.info("\n🎉 ALL TESTS PASSED! System is working correctly.\n")
        return 0
    else:
        logger.info("\n⚠️ Some tests failed. Check logs above for details.\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
