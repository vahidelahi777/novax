"""
Hybrid Market Data Manager
Combines WebSocket (real-time) + REST API (backfill) + Multi-Layer Cache
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import pandas as pd

from app.websocket_manager import TwelveDataWebSocket, BinanceWebSocket
from app.candle_aggregator import CandleAggregator
from app.multi_layer_cache import MultiLayerCache
from app.market_data import MarketDataFetcher

logger = logging.getLogger(__name__)


class HybridMarketDataManager:
    """
    Professional hybrid market data manager.
    
    Architecture:
    - WebSocket: Real-time tick/candle data (primary)
    - REST API: Historical backfill and gap recovery (fallback)
    - Multi-Layer Cache: Ultra-fast data access
    - Candle Aggregator: Build 5min candles from ticks
    
    Features:
    - Sub-second latency for current candle
    - Automatic gap detection and recovery
    - Seamless fallback to REST API
    - 1 year historical data in PostgreSQL
    - Hot data in Redis and memory
    """
    
    def __init__(
        self,
        api_key: str,
        redis_client=None,
        database_manager=None,
        use_websocket: bool = True,
        provider: str = "twelvedata",  # "twelvedata" or "binance"
        interval: str = "5min",
        on_new_candle=None,  # Callback for when a new candle is ready
    ):
        self.api_key = api_key
        self.use_websocket = use_websocket
        self.provider = provider
        self.interval = interval
        self.on_new_candle_callback = on_new_candle
        
        # Convert interval to seconds for aggregator
        self.interval_seconds = self._interval_to_seconds(interval)
        
        # REST API Fetcher (backup)
        self.rest_fetcher = MarketDataFetcher(
            api_key=api_key,
            cache=redis_client if redis_client else None
        )
        
        # Multi-Layer Cache
        self.cache = MultiLayerCache(
            redis_client=redis_client,
            database_manager=database_manager,
            l1_size=50,
            l2_size=500,
        )
        
        # Candle Aggregator
        self.aggregator = CandleAggregator(
            interval_seconds=self.interval_seconds,
            on_candle_complete=self._on_candle_complete
        )
        
        # WebSocket Manager
        self.ws_manager: Optional[Any] = None
        if use_websocket:
            if provider == "binance":
                self.ws_manager = BinanceWebSocket(
                    on_candle=self._on_ws_candle,
                    on_tick=self._on_ws_tick
                )
            else:
                self.ws_manager = TwelveDataWebSocket(
                    api_key=api_key,
                    on_candle=self._on_ws_candle,
                    on_tick=self._on_ws_tick
                )
        
        self.subscribed_symbols = set()
        self.running = False
        self.db = database_manager
        
        # Statistics
        self.stats = {
            "ws_candles": 0,
            "ws_ticks": 0,
            "rest_fetches": 0,
            "gaps_detected": 0,
            "gaps_recovered": 0,
        }
    
    def _interval_to_seconds(self, interval: str) -> int:
        """Convert interval string to seconds."""
        mapping = {
            "1min": 60,
            "5min": 300,
            "15min": 900,
            "30min": 1800,
            "1h": 3600,
            "4h": 14400,
            "1d": 86400,
        }
        return mapping.get(interval, 300)
    
    async def start(self, symbols: list):
        """Start the hybrid data manager."""
        self.running = True
        logger.info("🚀 Starting Hybrid Market Data Manager")
        logger.info(f"   Provider: {self.provider}")
        logger.info(f"   WebSocket: {'✅ Enabled' if self.use_websocket else '❌ Disabled'}")
        logger.info(f"   Interval: {self.interval}")
        logger.info(f"   Symbols: {', '.join(symbols)}")
        
        # Warm up cache for all symbols
        logger.info("🔥 Warming up cache...")
        for symbol in symbols:
            await self.cache.warm_up(symbol, self.interval, n=150)
        
        # Start WebSocket if enabled
        if self.use_websocket and self.ws_manager:
            # Start WebSocket connection
            asyncio.create_task(self.ws_manager.connect())
            
            # Wait a bit for connection
            await asyncio.sleep(2)
            
            # Subscribe to symbols
            for symbol in symbols:
                await self.ws_manager.subscribe(symbol, interval=self.interval)
                self.subscribed_symbols.add(symbol)
            
            # Start auto-completion monitor
            asyncio.create_task(self.aggregator.start_auto_completion_monitor())
            
        logger.info("✅ Hybrid Market Data Manager started successfully")
    
    async def _on_ws_tick(self, tick: Dict[str, Any]):
        """Handle WebSocket tick data."""
        try:
            self.stats["ws_ticks"] += 1
            
            # Feed to aggregator to build candles
            await self.aggregator.process_tick(tick)
            
        except Exception as e:
            logger.error(f"Error processing WS tick: {e}")
    
    async def _on_ws_candle(self, candle: Dict[str, Any]):
        """Handle complete WebSocket candle."""
        try:
            self.stats["ws_candles"] += 1
            
            symbol = candle.get("symbol")
            
            # Add to cache
            await self.cache.add_candle(symbol, self.interval, candle)
            
            # Save to database (async, non-blocking)
            if self.db:
                asyncio.create_task(self._save_candle_to_db(symbol, candle))
            
            logger.debug(f"✅ Received WS candle: {symbol} @ {candle.get('timestamp')}")
            
            # Trigger external callback
            if self.on_new_candle_callback:
                if asyncio.iscoroutinefunction(self.on_new_candle_callback):
                    await self.on_new_candle_callback(symbol, candle)
                else:
                    self.on_new_candle_callback(symbol, candle)
            
        except Exception as e:
            logger.error(f"Error processing WS candle: {e}")
    
    async def _on_candle_complete(self, candle: Dict[str, Any]):
        """Called when aggregator completes a candle from ticks."""
        try:
            symbol = candle.get("symbol")
            
            # Add to cache
            await self.cache.add_candle(symbol, self.interval, candle)
            
            # Save to database
            if self.db:
                asyncio.create_task(self._save_candle_to_db(symbol, candle))
            
            logger.info(f"✅ Candle completed: {symbol} @ {candle.get('timestamp')}")
            
            # Trigger external callback
            if self.on_new_candle_callback:
                if asyncio.iscoroutinefunction(self.on_new_candle_callback):
                    await self.on_new_candle_callback(symbol, candle)
                else:
                    self.on_new_candle_callback(symbol, candle)
            
        except Exception as e:
            logger.error(f"Error in candle complete callback: {e}")
    
    async def _save_candle_to_db(self, symbol: str, candle: Dict[str, Any]):
        """Save candle to PostgreSQL database (async)."""
        try:
            # Convert to DataFrame for database
            df = pd.DataFrame([{
                "timestamp": pd.to_datetime(candle["timestamp"]),
                "open": candle["open"],
                "high": candle["high"],
                "low": candle["low"],
                "close": candle["close"],
                "volume": candle.get("volume", 0),
            }])
            df.set_index("timestamp", inplace=True)
            
            self.db.save_market_data(symbol, df, self.interval)
            
        except Exception as e:
            logger.debug(f"Error saving candle to DB: {e}")
    
    async def get_candles(
        self,
        symbol: str,
        n: int = 150,
        include_current: bool = False
    ) -> pd.DataFrame:
        """
        Get candles with hybrid approach.
        
        Order:
        1. Try cache (L1 -> L2 -> L3)
        2. If cache miss or insufficient, fetch from REST API
        3. Return combined result
        """
        try:
            # Try cache first
            df = await self.cache.get_candles(symbol, self.interval, n=n)
            
            # Check if we have enough data
            if len(df) >= n:
                # Add current incomplete candle if requested
                if include_current and self.use_websocket:
                    current = self.aggregator.get_current_candle(symbol)
                    if current:
                        current_df = pd.DataFrame([{
                            "timestamp": pd.to_datetime(current["timestamp"]),
                            "open": current["open"],
                            "high": current["high"],
                            "low": current["low"],
                            "close": current["close"],
                            "volume": current.get("volume", 0),
                        }]).set_index("timestamp")
                        df = pd.concat([df, current_df])
                
                return df
            
            # Cache miss or insufficient - fetch from REST API
            logger.info(f"Cache insufficient for {symbol}, fetching from REST API...")
            self.stats["rest_fetches"] += 1
            
            rest_df = self.rest_fetcher.get_time_series(
                symbol=symbol,
                interval=self.interval,
                outputsize=n
            )
            
            if rest_df is not None and not rest_df.empty:
                # Backfill cache
                candles_list = self.cache._dataframe_to_list(rest_df)
                await self.cache.add_candles_bulk(symbol, self.interval, candles_list)
                
                # Save to database
                if self.db:
                    self.db.save_market_data(symbol, rest_df, self.interval)
                
                return rest_df
            
            return df
            
        except Exception as e:
            logger.error(f"Error getting candles: {e}")
            return pd.DataFrame()
    
    async def detect_and_recover_gaps(self, symbol: str):
        """
        Detect gaps in data and recover using REST API.
        
        This is called periodically to ensure data continuity.
        """
        try:
            # Get last timestamp from database
            if not self.db:
                return
            
            last_ts = self.db.get_last_market_data_timestamp(symbol, self.interval)
            
            if last_ts is None:
                # No data, do initial backfill
                logger.info(f"No historical data for {symbol}, doing initial backfill...")
                await self._initial_backfill(symbol)
                return
            
            # Check for gaps (more than 2x interval)
            now = datetime.now()
            expected_interval = timedelta(seconds=self.interval_seconds)
            max_gap = expected_interval * 2
            
            time_since_last = now - pd.to_datetime(last_ts)
            
            if time_since_last > max_gap:
                self.stats["gaps_detected"] += 1
                logger.warning(
                    f"⚠️ Gap detected for {symbol}: last data {time_since_last.total_seconds():.0f}s ago"
                )
                
                # Recover gap using REST API
                gap_df = self.rest_fetcher.get_time_series(
                    symbol=symbol,
                    interval=self.interval,
                    outputsize=100
                )
                
                if gap_df is not None and not gap_df.empty:
                    # Filter only new data
                    gap_df = gap_df[gap_df.index > pd.to_datetime(last_ts)]
                    
                    if not gap_df.empty:
                        # Save to database
                        self.db.save_market_data(symbol, gap_df, self.interval)
                        
                        # Update cache
                        candles_list = self.cache._dataframe_to_list(gap_df)
                        await self.cache.add_candles_bulk(symbol, self.interval, candles_list)
                        
                        self.stats["gaps_recovered"] += 1
                        logger.info(f"✅ Recovered {len(gap_df)} candles for {symbol}")
                
        except Exception as e:
            logger.error(f"Error detecting/recovering gaps: {e}")
    
    async def _initial_backfill(self, symbol: str, days: int = 365):
        """Do initial backfill of historical data (1 year)."""
        try:
            logger.info(f"Starting initial backfill for {symbol} ({days} days)...")
            
            # Calculate how many candles we need
            candles_needed = int((days * 24 * 3600) / self.interval_seconds)
            
            # TwelveData max outputsize is 5000, so we may need multiple requests
            batch_size = 5000
            total_fetched = 0
            
            while total_fetched < candles_needed:
                batch = min(batch_size, candles_needed - total_fetched)
                
                df = self.rest_fetcher.get_time_series(
                    symbol=symbol,
                    interval=self.interval,
                    outputsize=batch
                )
                
                if df is None or df.empty:
                    break
                
                # Save to database
                if self.db:
                    self.db.save_market_data(symbol, df, self.interval)
                
                total_fetched += len(df)
                logger.info(f"Backfilled {total_fetched}/{candles_needed} candles for {symbol}")
                
                # If we got less than requested, we reached the limit
                if len(df) < batch:
                    break
                
                # Small delay to avoid rate limits
                await asyncio.sleep(1)
            
            # Warm up cache with recent data
            await self.cache.warm_up(symbol, self.interval, n=150)
            
            logger.info(f"✅ Backfill complete for {symbol}: {total_fetched} candles")
            
        except Exception as e:
            logger.error(f"Error in initial backfill: {e}")
    
    async def stop(self):
        """Stop the hybrid data manager."""
        self.running = False
        
        logger.info("Stopping Hybrid Market Data Manager...")
        
        # Complete all pending candles
        if self.aggregator:
            await self.aggregator.force_complete_all()
        
        # Disconnect WebSocket
        if self.ws_manager:
            await self.ws_manager.disconnect()
        
        logger.info("✅ Hybrid Market Data Manager stopped")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get comprehensive statistics."""
        stats = {
            "manager": self.stats,
            "cache": self.cache.get_stats(),
        }
        
        if self.aggregator:
            stats["aggregator"] = self.aggregator.get_stats()
        
        if self.ws_manager:
            stats["websocket"] = self.ws_manager.get_stats()
        
        return stats
    
    def get_current_price(self, symbol: str) -> Optional[float]:
        """Get current price (from incomplete candle) with zero latency!"""
        if not self.use_websocket:
            return None
        
        current_candle = self.aggregator.get_current_candle(symbol)
        if current_candle:
            return current_candle.get("close")
        
        return None
