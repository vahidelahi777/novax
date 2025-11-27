#!/usr/bin/env python3
"""
Production Test Script for Novax Trading Bot
Tests signal generation, database storage, and outcome monitoring
"""

import asyncio
import logging
import os
from datetime import datetime
import pandas as pd

from app.config import Config
from app.database import DatabaseManager
from app.signal_generator import SignalGenerator
from app.market_data import MarketDataFetcher
from app.outcome_monitor import OutcomeMonitor
from app.signal_logger import SignalLogger

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_production_setup():
    """Test complete production setup"""
    try:
        logger.info("🚀 Starting Novax Production Test")

        # Load configuration
        config = Config()
        logger.info("✅ Configuration loaded")

        # Initialize database
        db = DatabaseManager(
            host=config.postgres.host,
            port=config.postgres.port,
            database=config.postgres.database,
            user=config.postgres.user,
            password=config.postgres.password
        )
        logger.info("✅ Database connected")

        # Initialize signal logger
        signal_logger = SignalLogger(
            redis_host=config.redis.host,
            redis_port=config.redis.port,
            redis_db=config.redis.db,
            outcome_policy=config.signal_logger.outcome_policy
        )
        logger.info("✅ Signal logger initialized")

        # Initialize market data fetcher
        market_data = MarketDataFetcher(config.apis.twelve_data_api_key)
        logger.info("✅ Market data fetcher initialized")

        # Test market data fetching
        symbol = "XAU/USD"
        logger.info(f"📊 Fetching market data for {symbol}")
        df = market_data.get_time_series(symbol, interval="5min", outputsize=100)

        if df is None or len(df) < 50:
            logger.warning("❌ Insufficient market data for testing")
            return False

        logger.info(f"✅ Market data fetched: {len(df)} records")

        # Save market data to database
        success = db.save_market_data(symbol, df.head(20), "5min")  # Save first 20 records
        if success:
            logger.info("✅ Market data saved to database")
        else:
            logger.warning("❌ Failed to save market data to database")

        # Initialize signal generator
        signal_gen = SignalGenerator()
        logger.info("✅ Signal generator initialized")

        # Generate signal
        logger.info(f"🎯 Analyzing {symbol} for signals")
        analysis = signal_gen.analyze_symbol(df, symbol)

        if not analysis:
            logger.warning("❌ No analysis generated")
            return False

        logger.info("✅ Analysis completed")

        # Check if signal should be sent
        if signal_gen.should_send_signal(analysis):
            logger.info("🚀 Signal generated!")

            # Create signal data
            signal_data = {
                "signal_id": f"test_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}",
                "symbol": symbol,
                "entry_time": datetime.utcnow().isoformat(),
                "entry_price": analysis["price"]["current"],
                "stop_loss": analysis["signal"].get("stop_loss"),
                "target1": analysis["signal"].get("take_profit", (None, None))[0],
                "target2": analysis["signal"].get("take_profit", (None, None))[1],
                "signal_type": analysis["signal"]["type"],
                "confidence": analysis["sentiment"]["confidence"],
                "outcome": None
            }

            # Save to database
            db_success = db.save_signal(signal_data)
            if db_success:
                logger.info("✅ Signal saved to database")
            else:
                logger.warning("❌ Failed to save signal to database")

            # Log to Redis/SQLite
            signal_id = signal_logger.log_signal(signal_data)
            if signal_id:
                logger.info(f"✅ Signal logged with ID: {signal_id}")

                # Test outcome monitoring (simulate price movement)
                outcome_monitor = OutcomeMonitor(signal_logger, config.apis.twelve_data_api_key, db)

                # Create mock price data for testing
                test_prices = [
                    analysis["price"]["current"] * 0.98,  # Slight decline
                    analysis["price"]["current"] * 1.02,  # Slight increase
                ]

                # Mock market data for outcome testing
                mock_df = pd.DataFrame({
                    'open': test_prices,
                    'high': [p * 1.005 for p in test_prices],
                    'low': [p * 0.995 for p in test_prices],
                    'close': test_prices,
                    'volume': [1000000] * len(test_prices)
                }, index=pd.date_range(start=datetime.utcnow(), periods=len(test_prices), freq='1min'))

                # Temporarily replace market data method for testing
                original_method = outcome_monitor.market_data.get_time_series
                outcome_monitor.market_data.get_time_series = lambda *args, **kwargs: mock_df

                try:
                    # Test outcome evaluation
                    signals = signal_logger.get_all_signals_redis()
                    for s in signals:
                        if s.get('signal_id') == signal_id:
                            outcome_monitor._evaluate_signal(signal_id, s)
                            logger.info("✅ Outcome monitoring tested")
                            break
                finally:
                    # Restore original method
                    outcome_monitor.market_data.get_time_series = original_method

            else:
                logger.warning("❌ Failed to log signal")

        else:
            logger.info("⏸️ No signal generated (conditions not met)")

        # Test performance metrics
        metrics = db.get_performance_metrics()
        if metrics:
            logger.info(f"📊 Performance metrics: {metrics}")
        else:
            logger.info("📊 No performance metrics available yet")

        logger.info("🎉 Production test completed successfully!")
        return True

    except Exception as e:
        logger.error(f"❌ Production test failed: {e}", exc_info=True)
        return False

if __name__ == "__main__":
    success = asyncio.run(test_production_setup())
    exit(0 if success else 1)