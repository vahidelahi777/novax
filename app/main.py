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
from app.config import APIConfig, RedisConfig, TelegramConfig, SignalLoggerConfig, PostgresConfig
from app.market_data import MarketDataFetcher
from app.signal_generator import SignalGenerator
from app.telegram_notifier import TelegramNotifier
from app.outcome_monitor import OutcomeMonitor
from app.market_hours import MarketHours
from app.scheduler import AsyncDailyScheduler
from app.database import DatabaseManager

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

        # Market data fetcher
        self.market_data = MarketDataFetcher(
            self.api_config.twelve_data_api_key,
            cache=self.cache if self.cache.enabled else None,
        )

        # Signal generator (your PRO version)
        self.signal_generator = SignalGenerator()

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

            # Best practice: bulk fetch only if DB is empty, otherwise incremental fetch
            last_ts = self.database.get_last_market_data_timestamp(symbol, self.interval)
            if last_ts is None:
                # Bulk fetch (first run or gap)
                logger.info(f"No market data for {symbol} {self.interval}, bulk fetching 500 candles...")
                df = self.market_data.get_time_series(symbol, interval=self.interval, outputsize=500)
                # --- FIX: Ensure the DataFrame index is timezone-aware (UTC) for bulk fetch ---
                if df is not None and not df.empty:
                    if df.index.tz is None:
                        df.index = df.index.tz_localize('UTC')
                    else:
                        df.index = df.index.tz_convert('UTC')
            else:
                # Incremental fetch: only new candles
                logger.info(f"Last market data for {symbol} {self.interval}: {last_ts}, fetching new candles...")
                # TwelveData API does not support start_date, so fetch small batch and filter
                # ✅ FIX: Fetch more candles to ensure we don't miss any (especially on longer intervals)
                fetch_size = 20 if self.interval in ["1min", "5min"] else 50
                df = self.market_data.get_time_series(symbol, interval=self.interval, outputsize=fetch_size)
                if df is not None and len(df):
                    # Ensure index is timezone-aware (UTC)
                    try:
                        if df.index.tz is None:
                            df.index = df.index.tz_localize('UTC')
                        else:
                            df.index = df.index.tz_convert('UTC')
                    except Exception:
                        pass
                    
                    # Ensure last_ts is a pandas Timestamp and aware
                    try:
                        import pandas as _pd
                        last_ts_pd = _pd.to_datetime(last_ts)
                        if last_ts_pd.tz is None:
                             last_ts_pd = last_ts_pd.tz_localize('UTC')
                        else:
                             last_ts_pd = last_ts_pd.tz_convert('UTC')
                    except Exception:
                        last_ts_pd = last_ts

                    df = df[df.index > last_ts_pd]

            if df is None or len(df) == 0:
                logger.warning(f"No new data for {symbol}")
                return False

            # Save only new market data to database
            if not df.empty:
                try:
                    self.database.save_market_data(symbol, df, self.interval)
                    logger.debug(f"Saved {len(df)} new market data records for {symbol}")
                except Exception as e:
                    logger.warning(f"Failed to save market data for {symbol}: {e}")

            # --- FIX: Combine new data with historical data for analysis ---
            # Fetch historical data (need enough bars for EMA50 + lookback)
            # ✅ EMA50 needs 50 bars minimum, plus liquidity lookback (50), plus safety margin
            required_bars = 150  # Safe minimum for all indicators
            historical_df = self.database.get_last_n_market_data(symbol, self.interval, n=required_bars)
            
            if historical_df.empty:
                logger.warning(f"Not enough historical data for {symbol} to perform analysis.")
                # Use the newly fetched df if it's all we have, but it might not be enough
                analysis_df = df
            else:
                # --- FIX: Standardize column names from database ---
                # Rename database columns (e.g., 'open_price') to match API columns (e.g., 'open')
                historical_df = historical_df.rename(columns={
                    'open_price': 'open',
                    'high_price': 'high',
                    'low_price': 'low',
                    'close_price': 'close'
                })

                # The database function returns data with a standard range index.
                # We need to set the timestamp as the index and sort.
                historical_df['timestamp'] = pd.to_datetime(historical_df['timestamp'], utc=True)
                historical_df = historical_df.set_index('timestamp')

                # Combine historical and new data
                combined_df = pd.concat([historical_df, df])
                
                # Sort by timestamp and remove duplicates, keeping the last entry
                combined_df = combined_df.sort_index()
                analysis_df = combined_df[~combined_df.index.duplicated(keep='last')]
                logger.info(f"Combined historical and new data for {symbol}. Total bars for analysis: {len(analysis_df)}")

            # Avoid processing the same bar multiple times per minute by tracking last_processed_ts
            try:
                last_bar_ts = analysis_df.index[-1]
                # Normalize tz for comparison
                try:
                    if getattr(last_bar_ts, "tz", None) is not None:
                        last_bar_ts = last_bar_ts.tz_convert(None)
                except Exception:
                    pass
                if self.last_processed_ts.get(symbol) == last_bar_ts:
                    logger.info(f"Skipping analysis for {symbol}: already processed bar {last_bar_ts}")
                    return True
                self.last_processed_ts[symbol] = last_bar_ts
            except (IndexError, Exception):
                logger.debug("Could not determine last bar timestamp for dedupe check")

            # Run analysis
            analysis = self.signal_generator.analyze_symbol(analysis_df, symbol)
            if not analysis:
                return False

            # Cache full analysis to Redis (if cache enabled) for later inspection
            try:
                if self.cache and self.cache.enabled:
                    import json as _json

                    ts = datetime.utcnow().isoformat()
                    key = f"analysis:latest:{symbol}"
                    body_key = f"analysis:{symbol}:{ts}"
                    self.cache.set(key, _json.dumps(analysis), ex=60 * 60 * 24)
                    self.cache.set(body_key, _json.dumps(analysis), ex=60 * 60 * 48)
            except Exception:
                logger.debug("Failed to cache analysis")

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
    async def run_analysis_cycle(self):
        logger.info("🔄 Starting analysis cycle...")

        results = []
        concurrency = int(os.getenv("CONCURRENCY", "1"))
        sem = asyncio.Semaphore(concurrency)

        async def task(sym):
            async with sem:
                try:
                    # This entire block is now wrapped in a try/except to ensure
                    # that an error processing one symbol does not crash the entire cycle.
                    last_db_ts = self.database.get_last_market_data_timestamp(sym, self.interval)
                    
                    prev_ts = self.last_processed_ts.get(sym)
                    if last_db_ts and prev_ts and last_db_ts <= prev_ts:
                        logger.debug(f"Skipping {sym} — no new bar since {prev_ts}")
                        return sym, True

                    ok = await self.analyze_and_notify(sym)

                    # Update last_processed_ts from DB after analysis
                    new_ts = self.database.get_last_market_data_timestamp(sym, self.interval)
                    if new_ts:
                        self.last_processed_ts[sym] = new_ts
                    
                    return sym, ok

                except Exception as e:
                    logger.error(f"CRITICAL: Unhandled exception in analysis task for {sym}: {e}", exc_info=True)
                    # Optionally send a Telegram alert for critical failures
                    await self.telegram.send_error(f"Critical error in {sym} analysis task: {e}")
                    return sym, False

        tasks = [asyncio.create_task(task(s)) for s in self.symbols]
        results = await asyncio.gather(*tasks)

        done = sum(1 for _, ok in results if ok)
        logger.info(f"Cycle done: {done}/{len(results)} processed")

    # ------------------------------------------------------
    async def run_continuous(self, interval_minutes=1):
        self.running = True

        # startup message → goes to startup channel if set
        await self.telegram.send_startup(
            f"🤖 **NOVAX Bot Started**\n\n"
            f"📊 Symbols: {', '.join(self.symbols)}\n"
            f"⏰ Interval: {self.interval}\n"
            f"🔄 Analysis every: {interval_minutes} minutes\n"
            f"🎯 Indicators: EMA50, SR Boxes, VP Right, ATR, SL%, Sentiment\n\n"
            f"Bot is now monitoring the markets..."
        )

        logger.info("Bot started in continuous mode")

        while self.running:
            await self.run_analysis_cycle()

            # Wait until next bar (aligned)
            seconds = max(5, (interval_minutes * 60) - (time.time() % (interval_minutes * 60)))
            await asyncio.sleep(seconds)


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

    # Resume any pending monitors from previous runs so tracking continues until finish
    try:
        await bot.start_pending_monitors()
    except Exception as e:
        logger.debug("Failed to start pending monitors: %s", e)

    # Scheduler job
    async def daily_job():
        await run_daily_job(bot)

    scheduler = AsyncDailyScheduler(daily_job, hour=23, minute=0)

    # Analysis interval in minutes (from environment or default 1 minute)
    analysis_interval = int(os.getenv("ANALYSIS_INTERVAL_MINUTES", "1"))
    logger.info(f"Starting continuous analysis with {analysis_interval} minute interval")

    await asyncio.gather(bot.run_continuous(interval_minutes=analysis_interval), scheduler.start())


if __name__ == "__main__":
    os.makedirs("logs", exist_ok=True)
    asyncio.run(main_with_scheduler())
