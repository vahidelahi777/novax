"""
Production Runner
Main service that orchestrates all components for live trading
"""

import asyncio
import signal
import sys
from typing import Dict, List, Optional
from datetime import datetime, timedelta
import logging
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from novax.config.settings import get_config, SystemConfig
from novax.core.signals import SMCSignalGenerator
from novax.core.types import Timeframe, TradingSignal, Trade, TradeStatus
from novax.data.feed import TwelveDataFeed
from novax.storage.database import DatabaseManager
from novax.data.cache import CacheManager
from novax.notifications.telegram import TelegramNotifier

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ProductionRunner:
    """
    Main production trading service
    
    Responsibilities:
    - Connect to live data feeds
    - Generate trading signals
    - Manage trades
    - Store data in database
    - Cache for performance
    - Send notifications
    - Monitor system health
    """
    
    def __init__(self, config: SystemConfig):
        """
        Args:
            config: System configuration
        """
        self.config = config
        
        # Initialize components
        logger.info("🚀 Initializing Novax V2 Production System...")
        
        # Signal generator
        self.signal_generator = SMCSignalGenerator(config.smc)
        logger.info("✅ Signal generator initialized")
        
        # Database
        self.database = DatabaseManager(config.database)
        logger.info("✅ Database connected")
        
        # Cache
        self.cache = CacheManager(config.redis)
        logger.info("✅ Cache initialized")
        
        # Telegram
        self.notifier = TelegramNotifier(config.telegram)
        logger.info("✅ Telegram notifier ready")
        
        # Data feed - Multi-timeframe: 1h (trend), 15m (structure), 5m (entry), 1m (precision)
        self.data_feed = TwelveDataFeed(
            api_key=config.market_data.api_key,
            symbols=config.symbols,
            timeframes=[Timeframe.H1, Timeframe.M15, Timeframe.M5, Timeframe.M1],
            use_websocket=config.market_data.use_websocket,
            database=self.database,  # Pass database for storing candles for ML
            fallback_api_keys=config.market_data.fallback_api_keys  # Backup API keys
        )
        logger.info("✅ Data feed configured (multi-timeframe: 1h, 15m, 5m, 1m)")
        
        # Notification managers
        from ..notifications.sessions import TradingSessionManager
        from ..notifications.reporter import OrderBlockReporter
        from ..notifications.price_monitor import PriceChangeMonitor
        
        self.session_manager = TradingSessionManager(self.notifier, self.data_feed)
        self.ob_reporter = OrderBlockReporter(self.notifier, self.data_feed)
        self.price_monitor = PriceChangeMonitor(self.notifier, min_change_pct=0.5)
        logger.info("✅ Notification managers initialized")
        
        # State
        self.active_trades: Dict[str, Trade] = {}
        self.is_running = False
        self.last_signal_check: Dict[str, datetime] = {}
        
        # Performance tracking
        self.daily_pnl = 0.0
        self.daily_trades = 0
        
    async def start(self):
        """Start the production system"""
        logger.info("=" * 80)
        logger.info("🚀 NOVAX V2 PRODUCTION SYSTEM STARTING")
        logger.info("=" * 80)
        
        self.is_running = True
        
        # Start data feed
        await self.data_feed.start()
        
        # Get current prices for all symbols
        current_prices = {}
        for symbol in self.config.symbols:
            price = self.data_feed.get_current_price(symbol)
            if price:
                current_prices[symbol] = price
        
        # Send session start notification with prices
        timeframes_str = ["1h", "15m", "5m", "1m"]
        self.notifier.send_session_start(
            symbols=self.config.symbols,
            timeframes=timeframes_str,
            current_prices=current_prices,
            version="2.0"
        )
        
        # Load active trades from database
        self._load_active_trades()
        
        # Register data callback
        self.data_feed.register_candle_callback(self._on_new_candle)
        
        # Start main loops
        await asyncio.gather(
            self._signal_generation_loop(),
            self._trade_management_loop(),
            self._performance_tracking_loop(),
            self._health_check_loop(),
            self._price_alert_loop(),           # Periodic price updates (4h)
            self._session_notification_loop(),  # Trading session alerts
            self._order_block_report_loop(),    # Daily/weekly OB reports
            self._price_change_monitor_loop()   # Real-time price change alerts
        )
    
    def _load_active_trades(self):
        """Load active trades from database"""
        try:
            trades = self.database.get_active_trades()
            logger.info(f"📊 Loaded {len(trades)} active trades from database")
            
            # TODO: Convert database records back to Trade objects
            # For now, just log
            for trade in trades:
                logger.info(f"  - {trade['symbol']} {trade['side']} @ {trade['entry_price']}")
                
        except Exception as e:
            logger.error(f"Error loading active trades: {e}")
    
    async def _on_new_candle(self, symbol: str, price: float, timestamp: str):
        """
        Callback for new price updates
        
        Args:
            symbol: Symbol name
            price: Current price
            timestamp: Timestamp
        """
        logger.debug(f"📊 {symbol}: {price} @ {timestamp}")
        
        # Update trade stop losses if needed
        await self._update_trade_stops(symbol, price)
    
    async def _signal_generation_loop(self):
        """Main loop for signal generation"""
        logger.info("🎯 Signal generation loop started")
        
        while self.is_running:
            try:
                for symbol in self.config.symbols:
                    await self._check_for_signals(symbol)
                
                # Check every 5 minutes for responsive signal generation
                # Using cached prices and buffered data to minimize API calls
                await asyncio.sleep(300)
                
            except Exception as e:
                logger.error(f"Error in signal generation loop: {e}")
                self.database.log_system_event(
                    "ERROR",
                    "signal_generation",
                    "Signal generation loop error",
                    str(e)
                )
                await asyncio.sleep(60)
    
    async def _check_for_signals(self, symbol: str):
        """
        Check for trading signals for a symbol
        
        Args:
            symbol: Trading symbol
        """
        try:
            # Don't check too frequently
            last_check = self.last_signal_check.get(symbol)
            if last_check and datetime.utcnow() - last_check < timedelta(minutes=5):
                return
            
            self.last_signal_check[symbol] = datetime.utcnow()
            
            # Get current price
            current_price = self.data_feed.get_current_price(symbol)
            if not current_price:
                logger.warning(f"⚠️ Could not get current price for {symbol}")
                return
            
            # Multi-timeframe strategy:
            # 1h → Overall trend direction
            # 15m → Market structure & Order Blocks
            # 5m → Entry confirmation & LTF BOS
            # 1m → Precision entry timing
            
            h1_data = self.data_feed.get_buffered_data(symbol, Timeframe.H1)
            m15_data = self.data_feed.get_buffered_data(symbol, Timeframe.M15)
            m5_data = self.data_feed.get_buffered_data(symbol, Timeframe.M5)
            m1_data = self.data_feed.get_buffered_data(symbol, Timeframe.M1)
            
            # Check data availability
            if h1_data.empty or m15_data.empty or m5_data.empty:
                logger.warning(f"⚠️ Insufficient multi-timeframe data for {symbol}")
                return
            
            logger.info(f"🔍 Checking signals for {symbol} (MTF: 1h trend + 15m structure + 5m entry)...")
            
            # Generate signals using multi-timeframe analysis
            signals = self.signal_generator.generate_signals(
                htf_data=h1_data,      # 1h for trend
                ltf_data=m5_data,      # 5m for entry
                symbol=symbol,
                htf_timeframe=Timeframe.H1,
                ltf_timeframe=Timeframe.M5,
                current_price=current_price
            )
            
            # Process signals
            for signal in signals:
                await self._process_new_signal(signal)
            
            if not signals:
                logger.info(f"  No signals generated for {symbol}")
                
        except Exception as e:
            logger.error(f"Error checking signals for {symbol}: {e}")
    
    async def _process_new_signal(self, signal: TradingSignal):
        """
        Process a new trading signal
        
        Args:
            signal: TradingSignal object
        """
        logger.info(f"🎯 NEW SIGNAL: {signal.symbol} {signal.side.value} @ {signal.entry_price:.5f}")
        logger.info(f"   Confidence: {signal.confidence_score:.1f}% | R:R: {signal.risk_reward_ratio:.2f}")
        
        # Save to database
        self.database.save_signal(signal)
        
        # Cache signal state
        self.cache.set_flag(f"signal_active_{signal.signal_id}", True, ttl=3600)
        
        # Send Telegram notification
        self.notifier.send_signal_alert(signal)
        
        # Auto-execute trade if configured
        # TODO: Implement actual trade execution via exchange API
        # For now, just log
        logger.info(f"  ⚠️ Auto-execution not yet implemented (paper trading mode)")
        
    async def _trade_management_loop(self):
        """Loop for managing active trades"""
        logger.info("💼 Trade management loop started")
        
        while self.is_running:
            try:
                await self._manage_active_trades()
                
                # Check every 30 seconds
                await asyncio.sleep(30)
                
            except Exception as e:
                logger.error(f"Error in trade management loop: {e}")
                await asyncio.sleep(60)
    
    async def _manage_active_trades(self):
        """Manage all active trades"""
        if not self.active_trades:
            return
        
        for trade_id, trade in list(self.active_trades.items()):
            try:
                # Get current price
                current_price = self.data_feed.get_current_price(trade.signal.symbol)
                if not current_price:
                    continue
                
                # Check for exit conditions
                await self._check_trade_exit(trade, current_price)
                
            except Exception as e:
                logger.error(f"Error managing trade {trade_id}: {e}")
    
    async def _update_trade_stops(self, symbol: str, current_price: float):
        """
        Update trailing stops for active trades
        
        Args:
            symbol: Symbol
            current_price: Current market price
        """
        # Filter trades for this symbol
        symbol_trades = [
            t for t in self.active_trades.values()
            if t.signal.symbol == symbol
        ]
        
        if not symbol_trades:
            return
        
        for trade in symbol_trades:
            # TODO: Implement trailing stop logic
            # Use RiskManager.update_trade_stops()
            pass
    
    async def _check_trade_exit(self, trade: Trade, current_price: float):
        """
        Check if trade should be exited
        
        Args:
            trade: Trade object
            current_price: Current market price
        """
        # TODO: Implement exit logic
        # - Check stop loss hit
        # - Check take profit hit
        # - Check time-based exit
        pass
    
    async def _performance_tracking_loop(self):
        """Loop for tracking performance metrics"""
        logger.info("📊 Performance tracking loop started")
        
        while self.is_running:
            try:
                # Daily summary at midnight
                now = datetime.utcnow()
                if now.hour == 0 and now.minute == 0:
                    await self._generate_daily_summary()
                
                # Check every hour
                await asyncio.sleep(3600)
                
            except Exception as e:
                logger.error(f"Error in performance tracking: {e}")
                await asyncio.sleep(3600)
    
    async def _generate_daily_summary(self):
        """Generate and send daily performance summary"""
        try:
            # TODO: Calculate daily metrics from database
            metrics = {
                'total_trades': self.daily_trades,
                'total_pnl': self.daily_pnl,
                'win_rate': 0.0,
                'profit_factor': 0.0,
            }
            
            # Send to Telegram
            self.notifier.send_performance_summary("Daily", metrics)
            
            # Reset daily counters
            self.daily_trades = 0
            self.daily_pnl = 0.0
            
        except Exception as e:
            logger.error(f"Error generating daily summary: {e}")
    
    async def _price_alert_loop(self):
        """Periodic price alert loop - sends price updates every 8 hours"""
        logger.info("💰 Price alert loop started")
        
        while self.is_running:
            try:
                # Wait 8 hours before next alert (reduced from 4h to save credits)
                await asyncio.sleep(8 * 3600)  # 8 hours
                
                if not self.is_running:
                    break
                
                # Send price updates for all symbols
                for symbol in self.config.symbols:
                    # Use cached price (max 60s old) to avoid REST API calls
                    price = self.data_feed.get_current_price(symbol, max_age_seconds=60)
                    if price:
                        # Get 24h data from buffered candles (no API call)
                        h1_data = self.data_feed.get_buffered_data(symbol, Timeframe.H1)
                        
                        high_24h = None
                        low_24h = None
                        change_24h = None
                        
                        if not h1_data.empty and len(h1_data) >= 24:
                            # Last 24 candles (24 hours)
                            recent_data = h1_data.tail(24)
                            high_24h = float(recent_data['high'].max())
                            low_24h = float(recent_data['low'].min())
                            
                            # Calculate 24h change
                            open_24h = float(recent_data.iloc[0]['open'])
                            if open_24h > 0:
                                change_24h = ((price - open_24h) / open_24h) * 100
                        
                        self.notifier.send_price_update(
                            symbol=symbol,
                            price=price,
                            change_24h=change_24h,
                            high_24h=high_24h,
                            low_24h=low_24h
                        )
                        
                        logger.info(f"💰 Sent price alert: {symbol} @ {price:.5f}")
                
            except Exception as e:
                logger.error(f"Error in price alert loop: {e}")
                await asyncio.sleep(3600)  # Wait 1 hour on error
    
    async def _health_check_loop(self):
        """Loop for system health monitoring"""
        logger.info("💊 Health check loop started")
        
        while self.is_running:
            try:
                # Check data feed connection
                if self.data_feed.use_websocket and not self.data_feed.is_connected:
                    logger.warning("⚠️ Data feed disconnected!")
                    self.notifier.send_error_alert(
                        "DataFeed",
                        "WebSocket connection lost",
                        "Attempting to reconnect..."
                    )
                
                # Check cache
                cache_stats = self.cache.get_stats()
                logger.debug(f"Cache: {cache_stats}")
                
                # Log API credit usage
                self.data_feed.credit_tracker.log_usage()
                
                # Check every 10 minutes (increased from 2 minutes)
                await asyncio.sleep(600)
                
            except Exception as e:
                logger.error(f"Error in health check: {e}")
                await asyncio.sleep(600)
    
    async def _session_notification_loop(self):
        """Trading session notification loop"""
        logger.info("🌍 Session notification loop started")
        
        while self.is_running:
            try:
                # Check every minute
                await asyncio.sleep(60)
                
                if not self.is_running:
                    break
                
                # Check and send session alerts
                await self.session_manager.check_and_send_session_alerts(
                    symbols=self.config.symbols
                )
                
            except Exception as e:
                logger.error(f"Error in session notification loop: {e}")
                await asyncio.sleep(60)
    
    async def _order_block_report_loop(self):
        """Order Block daily/weekly report loop"""
        logger.info("📊 Order Block report loop started")
        
        while self.is_running:
            try:
                # Check every 5 minutes
                await asyncio.sleep(300)
                
                if not self.is_running:
                    break
                
                # Check for daily report (00:30 UTC)
                if self.ob_reporter.should_send_daily_report():
                    for symbol in self.config.symbols:
                        await self.ob_reporter.send_daily_report(symbol)
                
                # Check for weekly report (Monday 01:00 UTC)
                if self.ob_reporter.should_send_weekly_report():
                    for symbol in self.config.symbols:
                        await self.ob_reporter.send_weekly_report(symbol)
                
            except Exception as e:
                logger.error(f"Error in OB report loop: {e}")
                await asyncio.sleep(300)
    
    async def _price_change_monitor_loop(self):
        """Monitor price changes and send alerts"""
        logger.info("💹 Price change monitor loop started")
        
        while self.is_running:
            try:
                # Check every 30 seconds
                await asyncio.sleep(30)
                
                if not self.is_running:
                    break
                
                # Check price changes for all symbols
                for symbol in self.config.symbols:
                    current_price = self.data_feed.get_current_price(symbol)
                    if current_price:
                        await self.price_monitor.check_and_alert(
                            symbol=symbol,
                            current_price=current_price,
                            timeframe="5min"
                        )
                
            except Exception as e:
                logger.error(f"Error in price change monitor: {e}")
                await asyncio.sleep(30)
    
    async def stop(self):
        """Stop the production system"""
        logger.info("🛑 Stopping Novax V2...")
        
        self.is_running = False
        
        # Stop data feed
        await self.data_feed.stop()
        
        # Close connections
        self.database.close()
        self.cache.close()
        
        # Send shutdown notification
        self.notifier.send_system_shutdown()
        
        logger.info("✅ System stopped successfully")


async def main():
    """Main entry point"""
    # Load configuration
    config = get_config()
    
    # Create runner
    runner = ProductionRunner(config)
    
    # Setup signal handlers for graceful shutdown
    def signal_handler(sig, frame):
        logger.info("\n🛑 Shutdown signal received")
        asyncio.create_task(runner.stop())
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Start system
    try:
        await runner.start()
    except KeyboardInterrupt:
        logger.info("\n🛑 Keyboard interrupt")
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        runner.notifier.send_error_alert("System", "Fatal error", str(e))
    finally:
        await runner.stop()


if __name__ == "__main__":
    asyncio.run(main())
