"""
Main Trading Bot Application
Orchestrates data fetching, analysis, and signal generation
"""

import asyncio
import logging
import sys
from app.signal_logger import SignalLogger
from datetime import datetime
from typing import List, Dict
import time
import math

from app.cache import MarketDataCache
from app.config import APIConfig, RedisConfig, TelegramConfig
from app.market_data import MarketDataFetcher
from app.signal_generator import SignalGenerator
from app.telegram_notifier import TelegramNotifier
from app.market_hours import MarketHours
from app.signal_logger import SignalLogger

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('logs/trading_bot.log')
    ]
)

logger = logging.getLogger(__name__)


class TradingBot:
    async def run_daily_journal_job(self):
        """
        Run daily outcome check, archive, and journal reporting as an internal job.
        Can be scheduled from within the app (e.g., with asyncio or APScheduler).
        """
        from app.outcome_monitor import OutcomeMonitor
        from app.journal_reporter import JournalReporter
        outcome_monitor = OutcomeMonitor(self.signal_logger, self.api_config.twelve_data_api_key)
        journal = JournalReporter(self.signal_logger, self.telegram)
        # 1. Check outcomes for all signals
        outcome_monitor.check_outcomes()
        # 2. Archive signals to SQLite
        self.signal_logger.archive_to_sqlite()
        # 3. Send daily journal
        await journal.send_daily_journal()
    """Main trading bot orchestrator"""
    
    def __init__(self, symbols: List[str], interval: str = "15min"):
        """
        Initialize trading bot
        
        Args:
            symbols: List of trading symbols to analyze
            interval: Time interval for analysis (1min, 5min, 15min, 1h, 1day)
        """
        # Load configurations
        try:
            self.telegram_config = TelegramConfig.from_env()
            self.api_config = APIConfig.from_env()
            self.redis_config = RedisConfig.from_env()
        except ValueError as e:
            logger.error(f"Configuration error: {e}")
            raise
        
        # Initialize components
        self.cache = MarketDataCache(
            host=self.redis_config.host,
            port=self.redis_config.port,
            db=self.redis_config.db,
            password=self.redis_config.password,
            enabled=self.redis_config.enabled,
        )

        self.market_data = MarketDataFetcher(
            self.api_config.twelve_data_api_key,
            cache=self.cache if self.cache.enabled else None
        )
        self.signal_generator = SignalGenerator()
        self.telegram = TelegramNotifier(
            self.telegram_config.bot_token,
            self.telegram_config.chat_id
        )
        self.signal_logger = SignalLogger(
            redis_host=self.redis_config.host,
            redis_port=self.redis_config.port,
            redis_db=self.redis_config.db
        )
        
        self.symbols = symbols
        self.interval = interval
        self.running = False
        
        logger.info(f"Trading bot initialized for symbols: {symbols}")
        logger.info(f"Analysis interval: {interval}")
    
    async def test_connections(self) -> bool:
        """
        Test all external connections
        
        Returns:
            True if all connections are working
        """
        logger.info("Testing connections...")
        
        # Test Redis (if enabled)
        if isinstance(self.cache, MarketDataCache) and self.cache.enabled:
            if self.cache.ping():
                logger.info("Redis cache reachable")
            else:
                logger.warning("Redis cache unreachable - continuing without caching")
                self.cache.enabled = False
                self.market_data.cache = None
        
        # Test Telegram
        telegram_ok = await self.telegram.test_connection()
        if not telegram_ok:
            logger.error("Telegram connection failed")
            return False
        
        # Test TwelveData (optionally skip to save requests)
        import os
        skip_price_test = os.getenv("SKIP_PRICE_TEST", "true").strip().lower() not in {"false", "0", "no"}
        if skip_price_test:
            logger.info("Skipping TwelveData price test to conserve request quota (SKIP_PRICE_TEST=true)")
        else:
            test_price = self.market_data.get_latest_price("AAPL")
            if not test_price:
                logger.error("TwelveData connection failed")
                return False
        
        logger.info("✅ All connections successful")
        return True
    
    async def analyze_and_notify(self, symbol: str) -> bool:
        """
        Analyze a symbol and send notification if signal is found
        
        Args:
            symbol: Trading symbol to analyze
            
        Returns:
            True if analysis was successful
        """
        try:
            # Check if market is open for this symbol
            market_status = MarketHours.is_market_open(symbol)
            
            if not market_status['is_open']:
                logger.info(f"⏸️  Skipping {symbol}: {market_status['reason']}")
                next_open = MarketHours.get_next_open_time(symbol)
                if next_open:
                    logger.info(f"   Next market open: {next_open}")
                return True  # Not an error, just market closed
            
            logger.info(f"✅ {symbol} market is open: {market_status['reason']}")
            if market_status.get('session'):
                logger.info(f"   Session: {market_status['session']}")
            logger.info(f"📊 Analyzing {symbol}...")
            
            # Fetch market data
            df = self.market_data.get_time_series(
                symbol=symbol,
                interval=self.interval,
                outputsize=100
            )
            
            if df is None or len(df) < 50:
                logger.warning(f"Insufficient data for {symbol}")
                return False
            
            # Generate analysis
            analysis = self.signal_generator.analyze_symbol(df, symbol)
            
            if not analysis:
                logger.warning(f"Analysis failed for {symbol}")
                return False
            
            # Check if signal should be sent
            if self.signal_generator.should_send_signal(analysis):
                # Generate and send message
                message = self.signal_generator.generate_signal_message(analysis)
                success = await self.telegram.send_signal(message)
                # Log signal if sent
                if success:
                    logger.info(f"✅ Signal sent for {symbol}: {analysis['signal']['type']}")
                    # Prepare signal log dict
                    signal_log = {
                        'symbol': symbol,
                        'entry_time': datetime.now().isoformat(),
                        'entry_price': analysis['price']['current'],
                        'stop_loss': analysis['signal'].get('stop_loss'),
                        'target1': analysis['signal'].get('target1'),
                        'target2': analysis['signal'].get('target2'),
                        'signal_type': analysis['signal'].get('type'),
                        'confidence': analysis['sentiment'].get('confidence'),
                    }
                    self.signal_logger.log_signal(signal_log)
                else:
                    logger.error(f"Failed to send signal for {symbol}")
                return success
            else:
                logger.info(f"No actionable signal for {symbol}")
                return True
                
        except Exception as e:
            logger.error(f"Error analyzing {symbol}: {e}", exc_info=True)
            await self.telegram.send_error(f"Error analyzing {symbol}: {str(e)}")
            return False
    
    async def run_analysis_cycle(self):
        """Run one complete analysis cycle for all symbols"""
        logger.info(f"{'='*50}")
        logger.info(f"Starting analysis cycle at {datetime.now()}")
        logger.info(f"{'='*50}")
        
        results = []

        import os
        concurrency = int(os.getenv("CONCURRENCY", "1"))
        request_delay = float(os.getenv("REQUEST_DELAY_SECONDS", "2"))

        if concurrency > 1:
            # Limited concurrency to reduce cycle time while respecting rate limits
            sem = asyncio.Semaphore(concurrency)

            async def _task(sym: str):
                async with sem:
                    return sym, await self.analyze_and_notify(sym)

            tasks = [asyncio.create_task(_task(s)) for s in self.symbols]
            results = await asyncio.gather(*tasks)
        else:
            for symbol in self.symbols:
                ok = await self.analyze_and_notify(symbol)
                results.append((symbol, ok))
                # Rate limiting - avoid hitting API limits
                await asyncio.sleep(request_delay)
        
        # Summary
        successful = sum(1 for _, r in results if r)
        logger.info(f"Cycle complete: {successful}/{len(results)} symbols analyzed successfully")
        logger.info(f"{'='*50}\n")
    
    async def run_continuous(self, interval_minutes: int = 15):
        """
        Run bot continuously with specified interval
        
        Args:
            interval_minutes: Minutes between analysis cycles
        """
        self.running = True
        
        # Send startup message
        await self.telegram.send_message(
            f"🤖 **Novax Trading Bot Started**\n\n"
            f"📊 Symbols: {', '.join(self.symbols)}\n"
            f"⏰ Interval: {self.interval}\n"
            f"🔄 Analysis every: {interval_minutes} minutes\n"
            f"🎯 Indicators: EMA50, SR Boxes, VP Right, ATR, SL%, Sentiment\n\n"
            f"Bot is now monitoring the markets..."
        )
        
        logger.info(f"Bot started in continuous mode (every {interval_minutes} minutes)")
        
        try:
            while self.running:
                await self.run_analysis_cycle()
                
                # Wait for next cycle, with optional alignment to bar boundary
                import os
                align = os.getenv("ALIGN_TO_BAR", "true").strip().lower() not in {"false","0","no"}
                if align:
                    # Determine seconds to next multiple of interval
                    seconds = max(5, (interval_minutes * 60) - (time.time() % (interval_minutes * 60)))
                    logger.info(f"Waiting {int(seconds)}s until next {interval_minutes}-minute bar closes...")
                    await asyncio.sleep(seconds)
                else:
                    logger.info(f"Waiting {interval_minutes} minutes until next analysis...")
                    await asyncio.sleep(interval_minutes * 60)
                
        except KeyboardInterrupt:
            logger.info("Received shutdown signal")
            self.running = False
        except Exception as e:
            logger.error(f"Fatal error in bot: {e}", exc_info=True)
            await self.telegram.send_error(f"Bot crashed: {str(e)}")
            self.running = False
        finally:
            await self.telegram.send_message("🛑 **Bot stopped**")
            logger.info("Bot stopped")
    
    async def run_once(self):
        """Run analysis once for all symbols"""
        logger.info("Running single analysis cycle...")
        await self.run_analysis_cycle()


async def main():
    """Main entry point"""
    logger.info("="*60)
    logger.info("🚀 NOVAX TRADING BOT v6.0")
    logger.info("="*60)
    logger.info("")
    
    # Define symbols to track
    # Default set tuned per request; can be overridden via SYMBOLS env (comma-separated)
    # Example: SYMBOLS="NVDA,SHOP,AMD,XAU/USD,BTC/USD"
    default_symbols = [
        "NVDA",      # NVIDIA (NYSE/NASDAQ)
        "SHOP",      # Shopify (NYSE)
        "AMD",       # Advanced Micro Devices (NASDAQ)
        "XAU/USD",   # Gold (طلا) 🥇
        "BTC/USD",   # Bitcoin (بیت کوین) ₿
    ]

    import os
    env_symbols = os.getenv("SYMBOLS", "").strip()
    if env_symbols:
        # Support both commas and whitespace separation
        parts = [p.strip() for p in env_symbols.replace("\n", ",").replace(" ",",").split(",") if p.strip()]
        symbols = parts if parts else default_symbols
    else:
        symbols = default_symbols
    
    # Helper: parse timeframe string to minutes (e.g., '5min'->5, '1h'->60)
    def _parse_timeframe_minutes(tf: str) -> int:
        tf = tf.strip().lower()
        if tf.endswith('min'):
            try:
                return int(''.join(ch for ch in tf if ch.isdigit()))
            except ValueError:
                return 5
        if tf.endswith('h'):
            try:
                return int(''.join(ch for ch in tf if ch.isdigit())) * 60
            except ValueError:
                return 60
        if tf.endswith('d'):
            try:
                return int(''.join(ch for ch in tf if ch.isdigit())) * 1440
            except ValueError:
                return 1440
        # default fallback
        try:
            return int(tf)
        except Exception:
            return 5

    # Helper: compute minimum interval minutes to stay under TD limit
    def _min_interval_for_limit(symbol_count: int, daily_limit: int, utilization: float) -> int:
        if symbol_count <= 0 or daily_limit <= 0:
            return 5
        effective_cap = max(1, int(daily_limit * max(0.1, min(utilization, 1.0))))
        # requests per day ~ (1440 / interval) * symbol_count
        # -> interval >= (1440 * symbol_count) / effective_cap
        required = math.ceil((1440 * symbol_count) / effective_cap)
        return max(1, required)

    # Initialize bot
    try:
        # Timeframe for data fetch (TwelveData intervals). Default to 5min as requested.
        timeframe = os.getenv("TIMEFRAME", "5min").strip()
        bot = TradingBot(symbols=symbols, interval=timeframe)
        
        # Test connections
        if not await bot.test_connections():
            logger.error("Connection tests failed. Exiting...")
            return
        
        # Choose mode
        mode = os.getenv("BOT_MODE", "continuous").lower()
        
        if mode == "once":
            await bot.run_once()
        else:
            # Run continuously (default 5 minutes per request; can override with ANALYSIS_INTERVAL)
            analysis_interval = int(os.getenv("ANALYSIS_INTERVAL", "5"))

            # Rate guard: auto-adjust interval to respect TwelveData daily limits
            auto_adjust = os.getenv("AUTO_ADJUST_INTERVAL", "true").strip().lower() not in {"false","0","no"}
            td_daily_limit = int(os.getenv("TD_DAILY_LIMIT", "800"))
            td_target_util = float(os.getenv("TD_TARGET_UTILIZATION", "0.85"))

            # Ensure not faster than timeframe bars
            tf_minutes = _parse_timeframe_minutes(timeframe)
            if analysis_interval < tf_minutes:
                logger.info(f"Adjusting ANALYSIS_INTERVAL from {analysis_interval} to timeframe boundary {tf_minutes} minutes")
                analysis_interval = tf_minutes

            if auto_adjust:
                min_needed = _min_interval_for_limit(len(symbols), td_daily_limit, td_target_util)
                if analysis_interval < min_needed:
                    logger.info(
                        "Rate guard: increasing ANALYSIS_INTERVAL from %d to %d minutes to stay under ~%d/day (utilization %.0f%%, symbols=%d)",
                        analysis_interval, min_needed, td_daily_limit, td_target_util*100, len(symbols)
                    )
                    analysis_interval = min_needed

            await bot.run_continuous(interval_minutes=analysis_interval)
            
    except Exception as e:
        logger.error(f"Failed to start bot: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    # Create logs directory if it doesn't exist
    import os
    os.makedirs("logs", exist_ok=True)

    async def main_with_scheduler():
        bot = TradingBot(symbols=["XAU/USD"], interval="5min")
        from app.scheduler import AsyncDailyScheduler
        async def daily_job():
            await bot.run_daily_journal_job()
        scheduler = AsyncDailyScheduler(daily_job, hour=23, minute=0)
        await asyncio.gather(
            bot.run_continuous(interval_minutes=5),
            scheduler.start()
        )

    asyncio.run(main_with_scheduler())
