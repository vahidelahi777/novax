"""
Main Trading Bot Application
Novax Bot v7 — Stable Version
"""

import asyncio
import logging
import sys
from datetime import datetime
import time
import os
import pandas as pd

from app.signal_logger import SignalLogger
from app.cache import MarketDataCache
from app.config import APIConfig, RedisConfig, TelegramConfig, SignalLoggerConfig, PostgresConfig, load_config
from app.market_data import MarketDataFetcher
from app.signal_generator import SignalGenerator
from app.telegram_notifier import TelegramNotifier
from app.outcome_monitor import OutcomeMonitor
from app.market_hours import MarketHours
from app.scheduler import AsyncDailyScheduler
from app.database import DatabaseManager
from app.hybrid_market_data import HybridMarketDataManager
from app.strategies.strategy_manager import StrategyManager
from app.strategies.strategy_manager import StrategyManager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("logs/trading_bot.log"),
    ],
)

logger = logging.getLogger(__name__)


# ----------------------------------------------------------
# DAILY JOB RUNNER (Journal + Outcome + Archive)
# ----------------------------------------------------------
async def run_daily_job(bot):
    from app.outcome_monitor import OutcomeMonitor
    from app.journal_reporter import JournalReporter

    try:
        logger.info("📘 Running Daily Outcome + Journal Job...")

        outcome_monitor = OutcomeMonitor(bot.signal_logger, bot.api_config.twelve_data_api_key, bot.database)
        journal = JournalReporter(bot.signal_logger, bot.telegram)

        # 1 — Track Outcomes
        outcome_monitor.check_outcomes()

        # 2 — Archive to SQLite
        bot.signal_logger.archive_to_sqlite()

        # 3 — Send Daily Journal
        await journal.send_daily_journal()

        logger.info("📘 Daily Job Completed Successfully")

    except Exception as e:
        logger.error(f"Daily job error: {e}", exc_info=True)
        await bot.telegram.send_error(f"Daily journal job failed: {str(e)}")


# ----------------------------------------------------------
# TRADING BOT CLASS
# ----------------------------------------------------------
class TradingBot:
    """Main trading bot orchestrator"""

    def __init__(self, symbols, interval="5min"):
        try:
            # Load main configuration
            self.config = load_config()
            
            self.telegram_config = TelegramConfig.from_env()
            self.api_config = APIConfig.from_env()
            self.redis_config = RedisConfig.from_env()
            self.postgres_config = PostgresConfig.from_env()
            self.signal_logger_config = SignalLoggerConfig.from_env()
        except ValueError as e:
            logger.error(f"Configuration error: {e}")
            raise

        # PostgreSQL database
        self.database = DatabaseManager(
            host=self.postgres_config.host,
            port=self.postgres_config.port,
            database=self.postgres_config.database,
            user=self.postgres_config.user,
            password=self.postgres_config.password,
        )

        # Redis cache
        self.cache = MarketDataCache(
            host=self.redis_config.host,
            port=self.redis_config.port,
            db=self.redis_config.db,
            password=self.redis_config.password,
            enabled=self.redis_config.enabled,
        )

        # Hybrid Market Data Manager
        self.market_data = HybridMarketDataManager(
            api_key=self.api_config.twelve_data_api_key,
            redis_client=self.cache.redis if self.cache.enabled else None,
            database_manager=self.database,
            use_websocket=True, # Enable WebSocket for real-time data
            provider="twelvedata",
            interval=interval,
            on_new_candle=self.on_new_candle # Callback for event-driven analysis
        )

        # Telegram notifier (supports separate startup channel)
        self.telegram = TelegramNotifier(
            self.telegram_config.bot_token,
            self.telegram_config.chat_id,
            startup_chat_id=self.telegram_config.startup_chat_id,
        )

        # Signal logger (Redis + SQLite)
        self.signal_logger = SignalLogger(
            redis_host=self.redis_config.host,
            redis_port=self.redis_config.port,
            redis_db=self.redis_config.db,
            outcome_policy=self.signal_logger_config.outcome_policy,
        )

        # Setup Strategy Manager
        self.strategy_manager = StrategyManager(config=self.config)

        # Setup Signal Generator
        self.signal_generator = SignalGenerator(strategy_manager=self.strategy_manager)

        self.symbols = symbols
        self.interval = interval
        self.running = False
        # Track last processed bar timestamp per symbol to avoid duplicate processing
        self.last_processed_ts = {s: None for s in symbols}

        logger.info(f"Trading bot initialized for: {symbols}")
        logger.info(f"Timeframe: {interval}")

    async def start_pending_monitors(self):
        """
        Start monitoring any unresolved signals already present in Redis.
        This helps when the process restarts to resume tracking.
        """
        try:
            signals = self.signal_logger.get_all_signals_redis()
            outcome_monitor = OutcomeMonitor(self.signal_logger, self.api_config.twelve_data_api_key, self.database)
            for s in signals:
                sid = s.get("signal_id")
                if sid and s.get("outcome") is None:
                    try:
                        asyncio.create_task(outcome_monitor.monitor_signal_by_id(sid, telegram_notifier=self.telegram))
                    except Exception:
                        logger.debug("Failed to start monitor for signal id=%s", sid)
        except Exception as e:
            logger.debug("Error starting pending monitors: %s", e)

    # ------------------------------------------------------
    async def test_connections(self):
        logger.info("Testing connections...")

        # Redis
        if self.cache.enabled and not self.cache.ping():
            logger.warning("Redis unreachable — disabling caching")
            self.cache.enabled = False
            self.market_data.cache = None
        else:
            logger.info("Redis OK")

        # Telegram
        if not await self.telegram.test_connection():
            logger.error("Telegram failed")
            return False

        logger.info("All connections OK")
        return True

    # ------------------------------------------------------
    async def analyze_and_notify(self, symbol: str):
        try:
            # Market open check
            status = MarketHours.is_market_open(symbol)
            if not status["is_open"]:
                logger.info(f"⏸️ Market closed for {symbol}")
                return True

            # Fetch latest data from Hybrid Manager (Cache/DB)
            # We need enough history for indicators (e.g., 200 EMA)
            required_bars = 250 
            df = await self.market_data.cache.get_candles(symbol, self.interval, n=required_bars)
            
            if df is None or df.empty:
                logger.warning(f"Not enough data for analysis of {symbol}")
                return False

            # Run analysis
            signals = self.signal_generator.analyze_symbol(df, symbol)
            if not signals:
                logger.info(f"Analysis complete for {symbol}: No signals found.")
                return False

            # Process signals
            for signal in signals:
                logger.info(f"🔥 SIGNAL FOUND: {signal['type']} on {symbol} via {signal['strategy']}")
                
                # Log signal
                self.signal_logger.log_signal(signal)
                
                # Send notification
                await self.telegram.send_signal(signal)
                
                # Start monitoring outcome
                outcome_monitor = OutcomeMonitor(
                    self.signal_logger, 
                    self.api_config.twelve_data_api_key, 
                    self.database,
                    market_data_provider=self.market_data.rest_fetcher
                )
                asyncio.create_task(outcome_monitor.monitor_signal_by_id(signal['signal_id'], telegram_notifier=self.telegram))

            return True

        except Exception as e:
            logger.error(f"Error in analysis cycle for {symbol}: {e}", exc_info=True)
            await self.telegram.send_error(f"Analysis failed for {symbol}: {str(e)}")
            return False

            if self.signal_generator.should_send_signal(analysis):
                msg = self.signal_generator.generate_signal_message(analysis)
                message_id = await self.telegram.send_signal(msg)

                success = message_id is not None

                if success:
                    # Log signal in Redis & SQLite and get signal_id for monitoring
                    signal_id = self.signal_logger.log_signal(
                        {
                            "symbol": symbol,
                            "entry_time": datetime.utcnow().isoformat(),
                            "entry_price": analysis["price"]["current"],
                            "stop_loss": analysis["signal"].get("stop_loss"),
                            "target1": analysis["signal"].get("take_profit", (None, None))[0],
                            "target2": analysis["signal"].get("take_profit", (None, None))[1],
                            "signal_type": analysis["signal"]["type"],
                            "confidence": analysis["sentiment"]["confidence"],
                        },
                        message_id=str(message_id),
                    )

                    # Save to PostgreSQL database
                    if signal_id:
                        db_signal_data = {
                            "signal_id": signal_id,
                            "symbol": symbol,
                            "entry_time": datetime.utcnow().isoformat(),
                            "entry_price": analysis["price"]["current"],
                            "stop_loss": analysis["signal"].get("stop_loss"),
                            "target1": analysis["signal"].get("take_profit", (None, None))[0],
                            "target2": analysis["signal"].get("take_profit", (None, None))[1],
                            "signal_type": analysis["signal"]["type"],
                            "confidence": analysis["sentiment"]["confidence"],
                            "message_id": str(message_id),
                            "outcome": None,
                        }
                        self.database.save_signal(db_signal_data)

                    # Spawn an async monitor task for this signal (best-effort)
                    try:
                        outcome_monitor = OutcomeMonitor(
                            self.signal_logger, self.api_config.twelve_data_api_key, self.database
                        )
                        # run but don't await
                        if signal_id:
                            asyncio.create_task(
                                outcome_monitor.monitor_signal_by_id(signal_id, telegram_notifier=self.telegram)
                            )
                    except Exception:
                        logger.debug("Failed to start per-signal outcome monitor")

                return success

            return True

        except Exception as e:
            logger.error(f"Error analyzing {symbol}: {e}", exc_info=True)
            await self.telegram.send_error(f"Error analyzing {symbol}: {str(e)}")
            return False

    # ------------------------------------------------------
    async def run_continuous(self):
        """
        Main execution loop (Event-Driven).
        """
        if not await self.test_connections():
            logger.error("Connection test failed. Exiting.")
            return

        await self.telegram.send_startup(f"🚀 **Novax Bot Started**\nTimeframe: {self.interval}\nSymbols: {self.symbols}")
        
        # Start Hybrid Market Data Manager
        logger.info("Starting Hybrid Market Data Manager...")
        await self.market_data.start(self.symbols)
        
        # Start pending monitors
        logger.info("Starting pending outcome monitors...")
        await self.start_pending_monitors()

        # Start Scheduler
        logger.info("Starting Daily Scheduler...")
        scheduler = AsyncDailyScheduler(self)
        asyncio.create_task(scheduler.start())

        logger.info("Bot started in event-driven mode. Waiting for market data...")
        
        # Keep the loop alive and handle global errors
        while True:
            try:
                await asyncio.sleep(60)
            except asyncio.CancelledError:
                logger.info("Bot stopping...")
                await self.market_data.stop()
                break
            except Exception as e:
                logger.critical(f"Global error in main loop: {e}", exc_info=True)
                await self.telegram.send_error(f"Global error: {e}")
                await asyncio.sleep(10) # Prevent tight loop on error

    # ------------------------------------------------------
    async def on_new_candle(self, symbol: str, candle: dict):
        """
        Callback triggered when a new candle is completed (Event-Driven).
        """
        logger.info(f"⚡ New candle received for {symbol} @ {candle.get('timestamp')}")
        await self.analyze_and_notify(symbol)

# ----------------------------------------------------------
# MAIN EXECUTION ENTRY
# ----------------------------------------------------------
async def main_with_scheduler():
    symbols = ["XAU/USD"]  # default
    timeframe = os.getenv("TIMEFRAME", "5min").strip()

    bot = TradingBot(symbols=symbols, interval=timeframe)

    # Test external connections
    ok = await bot.test_connections()
    if not ok:
        logger.error("Startup failed — check API keys and Telegram")
        return

    await bot.run_continuous()


if __name__ == "__main__":
    os.makedirs("logs", exist_ok=True)
    asyncio.run(main_with_scheduler())
