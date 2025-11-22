"""
Main Trading Bot Application
Orchestrates data fetching, analysis, and signal generation
"""

import asyncio
import logging
import sys
from datetime import datetime
from typing import List, Dict
import time

from app.cache import MarketDataCache
from app.config import APIConfig, RedisConfig, TelegramConfig
from app.market_data import MarketDataFetcher
from app.signal_generator import SignalGenerator
from app.telegram_notifier import TelegramNotifier
from app.market_hours import MarketHours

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
        
        # Test TwelveData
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
                
                if success:
                    logger.info(f"✅ Signal sent for {symbol}: {analysis['signal']['type']}")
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
        
        for symbol in self.symbols:
            result = await self.analyze_and_notify(symbol)
            results.append((symbol, result))
            
            # Rate limiting - avoid hitting API limits
            await asyncio.sleep(2)
        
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
                
                # Wait for next cycle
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
    # You can customize this list or set via SYMBOLS env variable
    # For free plan: Only 2 symbols to avoid API limits
    symbols = [
        "XAU/USD",   # Gold (طلا) 🥇
        "BTC/USD",   # Bitcoin (بیت کوین) ₿
    ]
    
    # Initialize bot
    try:
        bot = TradingBot(symbols=symbols, interval="15min")
        
        # Test connections
        if not await bot.test_connections():
            logger.error("Connection tests failed. Exiting...")
            return
        
        # Choose mode
        import os
        mode = os.getenv("BOT_MODE", "continuous").lower()
        
        if mode == "once":
            await bot.run_once()
        else:
            # Run continuously (every 30 minutes by default for free plan)
            analysis_interval = int(os.getenv("ANALYSIS_INTERVAL", "30"))
            await bot.run_continuous(interval_minutes=analysis_interval)
            
    except Exception as e:
        logger.error(f"Failed to start bot: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    # Create logs directory if it doesn't exist
    import os
    os.makedirs("logs", exist_ok=True)
    
    # Run the bot
    asyncio.run(main())
