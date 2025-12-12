"""
Twelve Data Feed Integration
Real-time market data via WebSocket and REST API
"""

import asyncio
import websockets
import json
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Callable
from datetime import datetime, timedelta
from pathlib import Path
import logging
import requests
from collections import deque

from ..core.types import Timeframe
from .credit_tracker import APICreditsTracker

logger = logging.getLogger(__name__)


class TwelveDataFeed:
    """
    Real-time market data feed using Twelve Data API
    
    Features:
    - WebSocket streaming for real-time candles
    - REST API for historical data
    - Automatic reconnection
    - Data buffering and validation
    """
    
    def __init__(
        self,
        api_key: str,
        symbols: List[str],
        timeframes: List[Timeframe],
        use_websocket: bool = True,
        database = None,
        fallback_api_keys: Optional[List[str]] = None
    ):
        """
        Args:
            api_key: Primary Twelve Data API key
            symbols: List of symbols to track (e.g., ["XAU/USD", "EUR/USD"])
            timeframes: List of timeframes to track
            use_websocket: Use WebSocket for real-time data
            database: Database instance for storing candle data
            fallback_api_keys: List of backup API keys to use if primary fails
        """
        # API Key Management
        self.api_keys = [api_key]
        if fallback_api_keys:
            self.api_keys.extend(fallback_api_keys)
        
        self.current_key_index = 0
        self.api_key = self.api_keys[0]
        
        logger.info(f"🔑 Initialized with {len(self.api_keys)} API key(s)")
        
        self.symbols = symbols
        self.timeframes = timeframes
        self.use_websocket = use_websocket
        self.database = database
        
        # API Credit Tracker per key
        self.credit_trackers = {}
        for idx, key in enumerate(self.api_keys):
            self.credit_trackers[idx] = APICreditsTracker(
                daily_limit=800,
                cache_file=str(Path.home() / ".novax" / f"api_credits_key_{idx}.json")
            )
        
        self.credit_tracker = self.credit_trackers[0]
        
        # Data buffers
        self.candle_buffers: Dict[str, Dict[str, deque]] = {}
        self._initialize_buffers()
        
        # Price cache (from WebSocket) - avoid REST API calls
        self.price_cache: Dict[str, Dict] = {}  # {symbol: {price, timestamp}}
        
        # WebSocket
        self.ws_connection = None
        self.ws_task = None
        self.is_connected = False
        self.reconnect_count = 0
        self.max_reconnects = 5
        self.reconnect_delay = 10  # seconds
        
        # Callbacks
        self.candle_callbacks: List[Callable] = []
        
        # REST API endpoints
        self.base_url = "https://api.twelvedata.com"
        
    def _initialize_buffers(self):
        """Initialize data buffers for each symbol and timeframe"""
        for symbol in self.symbols:
            self.candle_buffers[symbol] = {}
            for tf in self.timeframes:
                # Keep last 500 candles
                self.candle_buffers[symbol][tf.value] = deque(maxlen=500)
    
    def switch_api_key(self) -> bool:
        """
        Switch to next available API key
        
        Returns:
            True if switched successfully, False if no more keys available
        """
        if len(self.api_keys) <= 1:
            logger.warning("⚠️ No fallback API keys available")
            return False
        
        # Try next key
        old_index = self.current_key_index
        self.current_key_index = (self.current_key_index + 1) % len(self.api_keys)
        
        # Check if we've cycled through all keys
        if self.current_key_index == 0:
            logger.error("❌ All API keys exhausted")
            return False
        
        # Switch to new key
        self.api_key = self.api_keys[self.current_key_index]
        self.credit_tracker = self.credit_trackers[self.current_key_index]
        
        # Mask key for logging (show only first 8 chars)
        masked_key = self.api_key[:8] + "..." if len(self.api_key) > 8 else "***"
        
        logger.info(
            f"🔄 Switched API key: #{old_index} → #{self.current_key_index} ({masked_key})"
        )
        
        # Log new key's credit status
        self.credit_tracker.log_usage()
        
        return True
    
    def _handle_api_error(self, error_data: Dict) -> bool:
        """
        Handle API error and switch key if needed
        
        Args:
            error_data: Error response from API
            
        Returns:
            True if recovered by switching key, False otherwise
        """
        error_code = error_data.get("code")
        error_msg = error_data.get("message", "")
        
        # Check if error is due to credit limit
        if error_code == 429 or "credit" in error_msg.lower() or "limit" in error_msg.lower():
            logger.warning(f"⚠️ API credit limit reached on key #{self.current_key_index}")
            
            # Try to switch to next key
            if self.switch_api_key():
                logger.info("✅ Switched to backup API key")
                return True
            else:
                logger.error("❌ No more API keys available")
                return False
        
        return False
    
    def register_candle_callback(self, callback: Callable):
        """
        Register callback for new candles
        
        Args:
            callback: Function to call when new candle arrives
                     Signature: callback(symbol, timeframe, candle_data)
        """
        self.candle_callbacks.append(callback)
    
    async def connect_websocket(self):
        """Connect to Twelve Data WebSocket"""
        logger.info("🔌 Connecting to Twelve Data WebSocket...")
        
        ws_url = "wss://ws.twelvedata.com/v1/quotes/price?apikey=" + self.api_key
        
        try:
            self.ws_connection = await websockets.connect(ws_url)
            self.is_connected = True
            
            # Subscribe to symbols
            subscribe_msg = {
                "action": "subscribe",
                "params": {
                    "symbols": ",".join(self.symbols)
                }
            }
            
            await self.ws_connection.send(json.dumps(subscribe_msg))
            logger.info(f"✅ WebSocket connected, subscribed to: {', '.join(self.symbols)}")
            
            # Reset reconnect counter on successful connection
            self.reconnect_count = 0
            
            # Start listening
            await self._listen_websocket()
            
        except Exception as e:
            logger.error(f"❌ WebSocket connection error: {e}")
            self.is_connected = False
            
            # Retry with exponential backoff and limit
            if self.reconnect_count < self.max_reconnects:
                self.reconnect_count += 1
                delay = self.reconnect_delay * self.reconnect_count
                logger.info(f"⏳ Retrying in {delay} seconds (attempt {self.reconnect_count}/{self.max_reconnects})...")
                await asyncio.sleep(delay)
                await self.connect_websocket()
            else:
                logger.error(f"❌ Max reconnection attempts ({self.max_reconnects}) reached. WebSocket disabled.")
                self.use_websocket = False
    
    async def _listen_websocket(self):
        """Listen to WebSocket messages"""
        try:
            async for message in self.ws_connection:
                data = json.loads(message)
                
                if data.get("event") == "price":
                    await self._handle_price_update(data)
                elif data.get("event") == "heartbeat":
                    logger.debug("💓 Heartbeat received")
                    
        except websockets.exceptions.ConnectionClosed:
            logger.warning("⚠️ WebSocket connection closed")
            self.is_connected = False
            
            # Reconnect with limit
            if self.reconnect_count < self.max_reconnects:
                self.reconnect_count += 1
                delay = self.reconnect_delay
                logger.info(f"⏳ Reconnecting in {delay} seconds (attempt {self.reconnect_count}/{self.max_reconnects})...")
                await asyncio.sleep(delay)
                await self.connect_websocket()
            else:
                logger.error(f"❌ Max reconnection attempts reached. WebSocket disabled.")
                self.use_websocket = False
        except Exception as e:
            logger.error(f"❌ WebSocket error: {e}")
            self.is_connected = False
    
    async def _handle_price_update(self, data: Dict):
        """Handle incoming price update"""
        try:
            symbol = data.get("symbol")
            price = float(data.get("price", 0))
            timestamp = data.get("timestamp")
            
            # Cache price from WebSocket (FREE - no credits used)
            self.price_cache[symbol] = {
                "price": price,
                "timestamp": datetime.utcnow()
            }
            
            # Track WebSocket usage (free)
            self.credit_tracker.track_websocket()
            
            logger.debug(f"📊 {symbol}: {price} @ {timestamp}")
            
            # Notify callbacks
            for callback in self.candle_callbacks:
                try:
                    await callback(symbol, price, timestamp)
                except Exception as e:
                    logger.error(f"Error in callback: {e}")
                    
        except Exception as e:
            logger.error(f"Error handling price update: {e}")
    
    def get_historical_data(
        self,
        symbol: str,
        interval: str,
        outputsize: int = 500,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        force: bool = False
    ) -> pd.DataFrame:
        """
        Get historical candle data via REST API
        
        Args:
            symbol: Trading symbol (e.g., "XAU/USD")
            interval: Timeframe (1min, 5min, 15min, 1h, 4h, 1day)
            outputsize: Number of candles (max 5000)
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
            force: Force API call even if over limit (use carefully)
            
        Returns:
            DataFrame with OHLCV data
        """
        # Check if we have buffered data first
        if not force and symbol in self.candle_buffers and interval in self.candle_buffers[symbol]:
            buffer = self.candle_buffers[symbol][interval]
            if len(buffer) >= outputsize * 0.8:  # If we have 80% of requested data
                logger.info(f"📦 Using buffered data: {symbol} {interval} ({len(buffer)} candles)")
                df = pd.DataFrame(list(buffer)[-outputsize:])
                return df
        
        # Check API credit limit before making call
        if not force and not self.credit_tracker.can_make_call(credits_needed=4 if outputsize <= 500 else 8):
            logger.warning(f"⚠️ API credit limit reached, using buffered data for {symbol} {interval}")
            # Return buffered data if available
            if symbol in self.candle_buffers and interval in self.candle_buffers[symbol]:
                buffer = self.candle_buffers[symbol][interval]
                if len(buffer) > 0:
                    return pd.DataFrame(list(buffer)[-outputsize:])
            return pd.DataFrame()
        
        logger.info(f"📥 Fetching historical data: {symbol} {interval} (last {outputsize} candles)")
        
        url = f"{self.base_url}/time_series"
        
        params = {
            "symbol": symbol,
            "interval": interval,
            "outputsize": outputsize,
            "apikey": self.api_key,
            "format": "JSON",
            "timezone": "UTC"  # Force UTC timezone
        }
        
        if start_date:
            params["start_date"] = start_date
        if end_date:
            params["end_date"] = end_date
        
        try:
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            # Check for API errors
            if data.get("status") == "error":
                logger.error(f"❌ API Error: {data}")
                
                # Try to recover by switching key
                if self._handle_api_error(data):
                    # Retry with new key
                    params["apikey"] = self.api_key
                    response = requests.get(url, params=params, timeout=30)
                    response.raise_for_status()
                    data = response.json()
                else:
                    return pd.DataFrame()
            
            # Track API usage
            self.credit_tracker.track_historical_call(outputsize)
            
            if "values" not in data:
                logger.error(f"❌ No data returned: {data}")
                return pd.DataFrame()
            
            # Convert to DataFrame
            df = pd.DataFrame(data["values"])
            
            # Convert types
            df['datetime'] = pd.to_datetime(df['datetime'])
            df['open'] = df['open'].astype(float)
            df['high'] = df['high'].astype(float)
            df['low'] = df['low'].astype(float)
            df['close'] = df['close'].astype(float)
            
            # Volume is optional (not available for some instruments like Gold Spot)
            if 'volume' in df.columns:
                df['volume'] = df['volume'].astype(float)
            else:
                df['volume'] = 0.0  # Default to 0 for instruments without volume
            
            # Sort by time (oldest first)
            df = df.sort_values('datetime').reset_index(drop=True)
            
            # Rename datetime to timestamp
            df = df.rename(columns={'datetime': 'timestamp'})
            
            logger.info(f"✅ Loaded {len(df)} candles: {df['timestamp'].min()} to {df['timestamp'].max()}")
            
            # Store in buffer
            if symbol in self.candle_buffers:
                self.candle_buffers[symbol][interval] = deque(df.to_dict('records'), maxlen=500)
            
            # Save to database for ML training
            if self.database and not df.empty:
                try:
                    candles = df.to_dict('records')
                    success = self.database.save_candles(symbol, interval, candles)
                    if success:
                        logger.info(f"💾 Saved {len(candles)} candles to database: {symbol} {interval}")
                    else:
                        logger.warning(f"⚠️ Failed to save candles to database: {symbol} {interval}")
                except Exception as e:
                    logger.error(f"❌ Database save error: {e}")
            
            return df
            
        except requests.exceptions.RequestException as e:
            logger.error(f"❌ API request error: {e}")
            return pd.DataFrame()
        except Exception as e:
            logger.error(f"❌ Error fetching historical data: {e}")
            return pd.DataFrame()
    
    def get_buffered_data(
        self,
        symbol: str,
        timeframe: Timeframe,
        count: int = 500
    ) -> pd.DataFrame:
        """
        Get buffered candle data
        
        Args:
            symbol: Trading symbol
            timeframe: Timeframe enum
            count: Number of recent candles
            
        Returns:
            DataFrame with recent candles
        """
        if symbol not in self.candle_buffers:
            logger.warning(f"No buffer for {symbol}")
            return pd.DataFrame()
        
        if timeframe.value not in self.candle_buffers[symbol]:
            logger.warning(f"No buffer for {symbol} {timeframe.value}")
            return pd.DataFrame()
        
        buffer = self.candle_buffers[symbol][timeframe.value]
        
        if len(buffer) == 0:
            return pd.DataFrame()
        
        # Convert deque to DataFrame
        df = pd.DataFrame(list(buffer)[-count:])
        
        return df
    
    def get_current_price(self, symbol: str, max_age_seconds: int = 60, force_api: bool = False) -> Optional[float]:
        """
        Get current market price
        
        Strategy:
        1. Check WebSocket price cache first (FREE - no credits)
        2. Fall back to REST API only if cache is stale or missing
        
        Args:
            symbol: Trading symbol
            max_age_seconds: Maximum age of cached price in seconds
            force_api: Force REST API call (use carefully)
            
        Returns:
            Current price or None
        """
        # Try WebSocket cache first (FREE)
        if not force_api and symbol in self.price_cache:
            cached = self.price_cache[symbol]
            age = (datetime.utcnow() - cached["timestamp"]).total_seconds()
            
            if age <= max_age_seconds:
                logger.debug(f"💰 Using cached price for {symbol}: {cached['price']} ({age:.0f}s old)")
                return cached["price"]
        
        # Check if we can make REST API call
        if not force_api and not self.credit_tracker.can_make_call(credits_needed=1):
            logger.warning(f"⚠️ API credit limit reached, using last cached price for {symbol}")
            if symbol in self.price_cache:
                return self.price_cache[symbol]["price"]
            return None
        
        # Fall back to REST API (costs 1 credit)
        url = f"{self.base_url}/price"
        
        params = {
            "symbol": symbol,
            "apikey": self.api_key
        }
        
        try:
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            # Check for API errors
            if data.get("status") == "error":
                logger.error(f"❌ API Error: {data}")
                
                # Try to recover by switching key
                if self._handle_api_error(data):
                    # Retry with new key
                    params["apikey"] = self.api_key
                    response = requests.get(url, params=params, timeout=10)
                    response.raise_for_status()
                    data = response.json()
                else:
                    # Return cached price if available
                    if symbol in self.price_cache:
                        return self.price_cache[symbol]["price"]
                    return None
            
            price = float(data.get("price", 0))
            
            # Track API usage
            self.credit_tracker.track_price_call()
            
            # Update cache
            self.price_cache[symbol] = {
                "price": price,
                "timestamp": datetime.utcnow()
            }
            
            return price
            
        except Exception as e:
            logger.error(f"Error fetching current price: {e}")
            # Return cached price if available
            if symbol in self.price_cache:
                return self.price_cache[symbol]["price"]
            return None
    
    async def start(self):
        """Start the data feed"""
        logger.info("🚀 Starting Twelve Data feed...")
        
        # Log initial credit status
        self.credit_tracker.log_usage()
        
        # Load initial historical data - use smaller outputsize to save credits
        # We only need recent data, WebSocket will keep it updated
        for symbol in self.symbols:
            for tf in self.timeframes:
                # Use smaller initial load: 100 candles = 1 credit (vs 500 = 4 credits)
                self.get_historical_data(symbol, tf.value, outputsize=100)
        
        # Start WebSocket if enabled (FREE - no credits)
        if self.use_websocket:
            self.ws_task = asyncio.create_task(self.connect_websocket())
        
        # Log credit usage after initial load
        self.credit_tracker.log_usage()
        logger.info("✅ Data feed started")
    
    async def stop(self):
        """Stop the data feed"""
        logger.info("🛑 Stopping data feed...")
        
        if self.ws_connection:
            await self.ws_connection.close()
        
        if self.ws_task:
            self.ws_task.cancel()
        
        self.is_connected = False
        logger.info("✅ Data feed stopped")


class DataValidator:
    """Validates incoming market data for quality"""
    
    @staticmethod
    def validate_candle(candle: Dict) -> bool:
        """
        Validate candle data quality
        
        Args:
            candle: Candle dictionary with OHLC
            
        Returns:
            True if valid, False otherwise
        """
        try:
            # Check required fields
            required = ['open', 'high', 'low', 'close']
            if not all(k in candle for k in required):
                return False
            
            o, h, l, c = candle['open'], candle['high'], candle['low'], candle['close']
            
            # Check values are positive
            if any(x <= 0 for x in [o, h, l, c]):
                return False
            
            # Check high is highest
            if h < max(o, c) or h < l:
                return False
            
            # Check low is lowest
            if l > min(o, c) or l > h:
                return False
            
            return True
            
        except Exception:
            return False
    
    @staticmethod
    def detect_outliers(prices: List[float], threshold: float = 3.0) -> List[int]:
        """
        Detect price outliers using z-score
        
        Args:
            prices: List of prices
            threshold: Z-score threshold
            
        Returns:
            List of outlier indices
        """
        if len(prices) < 10:
            return []
        
        prices_array = np.array(prices)
        mean = np.mean(prices_array)
        std = np.std(prices_array)
        
        if std == 0:
            return []
        
        z_scores = np.abs((prices_array - mean) / std)
        outliers = np.where(z_scores > threshold)[0]
        
        return outliers.tolist()
