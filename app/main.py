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

from app.signal_logger import SignalLogger
from app.cache import MarketDataCache
from app.config import APIConfig, RedisConfig, TelegramConfig
from app.market_data import MarketDataFetcher
from app.signal_generator import SignalGenerator
from app.telegram_notifier import TelegramNotifier
from app.market_hours import MarketHours
from app.scheduler import AsyncDailyScheduler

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

        outcome_monitor = OutcomeMonitor(bot.signal_logger, bot.api_config.twelve_data_api_key)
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
        except ValueError as e:
            logger.error(f"Configuration error: {e}")
            raise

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
        )

        self.symbols = symbols
        self.interval = interval
        self.running = False

        logger.info(f"Trading bot initialized for: {symbols}")
        logger.info(f"Timeframe: {interval}")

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

            # Fetch data
            df = self.market_data.get_time_series(symbol, interval=self.interval, outputsize=150)
            if df is None or len(df) < 60:
                logger.warning(f"Not enough data for {symbol}")
                return False

            # Run analysis
            analysis = self.signal_generator.analyze_symbol(df, symbol)
            if not analysis:
                return False

            if self.signal_generator.should_send_signal(analysis):
                msg = self.signal_generator.generate_signal_message(analysis)
                success = await self.telegram.send_signal(msg)

                if success:
                    self.signal_logger.log_signal({
                        "symbol": symbol,
                        "entry_time": datetime.utcnow().isoformat(),
                        "entry_price": analysis["price"]["current"],
                        "stop_loss": analysis["signal"].get("stop_loss"),
                        "target1": analysis["signal"].get("take_profit", (None, None))[0],
                        "target2": analysis["signal"].get("take_profit", (None, None))[1],
                        "signal_type": analysis["signal"]["type"],
                        "confidence": analysis["sentiment"]["confidence"],
                    })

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
                return sym, await self.analyze_and_notify(sym)

        tasks = [asyncio.create_task(task(s)) for s in self.symbols]
        results = await asyncio.gather(*tasks)

        done = sum(1 for _, ok in results if ok)
        logger.info(f"Cycle done: {done}/{len(results)} processed")

    # ------------------------------------------------------
    async def run_continuous(self, interval_minutes=5):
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

    # Scheduler job
    async def daily_job():
        await run_daily_job(bot)

    scheduler = AsyncDailyScheduler(daily_job, hour=23, minute=0)

    await asyncio.gather(
        bot.run_continuous(interval_minutes=5),
        scheduler.start()
    )


if __name__ == "__main__":
    os.makedirs("logs", exist_ok=True)
    asyncio.run(main_with_scheduler())
