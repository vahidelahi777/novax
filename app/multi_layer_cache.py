"""
Multi-Layer Caching System for Ultra-Fast Data Access
L1 (In-Memory) -> L2 (Redis) -> L3 (PostgreSQL)
"""

import asyncio
import logging
from collections import OrderedDict
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
import pandas as pd
import json

logger = logging.getLogger(__name__)


class MultiLayerCache:
    """
    Professional 3-layer caching system for maximum performance.
    
    L1: In-Memory Dict (1ms latency) - Latest 50 candles
    L2: Redis (5ms latency) - Latest 500 candles
    L3: PostgreSQL (20ms latency) - 1 year history
    
    Cache-aside pattern with write-through for reliability.
    """
    
    def __init__(
        self,
        redis_client=None,
        database_manager=None,
        l1_size: int = 50,  # L1 cache size per symbol
        l2_size: int = 500,  # L2 cache size per symbol
    ):
        self.redis = redis_client
        self.db = database_manager
        
        self.l1_size = l1_size
        self.l2_size = l2_size
        
        # L1: In-Memory Cache (OrderedDict for LRU)
        self.l1_cache: Dict[str, OrderedDict] = {}
        
        # Cache statistics
        self.stats = {
            "l1_hits": 0,
            "l1_misses": 0,
            "l2_hits": 0,
            "l2_misses": 0,
            "l3_hits": 0,
            "l3_misses": 0,
            "writes": 0,
        }
    
    def _get_l1_key(self, symbol: str, interval: str) -> str:
        """Get L1 cache key."""
        return f"{symbol}:{interval}"
    
    def _get_l2_key(self, symbol: str, interval: str) -> str:
        """Get L2 (Redis) cache key."""
        return f"candles:{symbol}:{interval}"
    
    async def get_candles(
        self,
        symbol: str,
        interval: str,
        n: int = 150,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
    ) -> pd.DataFrame:
        """
        Get candles with multi-layer caching.
        
        Lookup order: L1 -> L2 -> L3
        """
        try:
            # ─────────── L1: In-Memory Cache ─────────── #
            l1_key = self._get_l1_key(symbol, interval)
            
            if l1_key in self.l1_cache:
                l1_data = list(self.l1_cache[l1_key].values())
                
                if len(l1_data) >= n:
                    self.stats["l1_hits"] += 1
                    logger.debug(f"✅ L1 HIT: {symbol} {interval} ({len(l1_data)} candles)")
                    return self._list_to_dataframe(l1_data[-n:])
            
            self.stats["l1_misses"] += 1
            
            # ─────────── L2: Redis Cache ─────────── #
            if self.redis and hasattr(self.redis, 'lrange'):
                try:
                    l2_key = self._get_l2_key(symbol, interval)
                    l2_data_raw = self.redis.lrange(l2_key, -n, -1)
                    
                    if l2_data_raw:
                        l2_data = [json.loads(item) for item in l2_data_raw]
                        
                        # Populate L1 cache
                        self._populate_l1(symbol, interval, l2_data)
                        
                        self.stats["l2_hits"] += 1
                        logger.debug(f"✅ L2 HIT: {symbol} {interval} ({len(l2_data)} candles)")
                        return self._list_to_dataframe(l2_data)
                        
                except Exception as e:
                    logger.debug(f"L2 cache error: {e}")
            
            self.stats["l2_misses"] += 1
            
            # ─────────── L3: PostgreSQL Database ─────────── #
            if self.db and hasattr(self.db, 'get_last_n_market_data'):
                try:
                    l3_data = self.db.get_last_n_market_data(symbol, interval, n=n)
                    
                    if not l3_data.empty:
                        # Standardize column names
                        l3_data = self._standardize_dataframe(l3_data)
                        
                        # Convert to list for caching
                        candles_list = self._dataframe_to_list(l3_data)
                        
                        # Populate L1 and L2 caches
                        await self._populate_caches(symbol, interval, candles_list)
                        
                        self.stats["l3_hits"] += 1
                        logger.debug(f"✅ L3 HIT: {symbol} {interval} ({len(l3_data)} candles)")
                        return l3_data
                        
                except Exception as e:
                    logger.error(f"L3 cache error: {e}")
            
            self.stats["l3_misses"] += 1
            logger.warning(f"❌ CACHE MISS: {symbol} {interval} - no data found")
            return pd.DataFrame()
            
        except Exception as e:
            logger.error(f"Error in multi-layer cache get: {e}")
            return pd.DataFrame()
    
    async def add_candle(self, symbol: str, interval: str, candle: Dict[str, Any]):
        """
        Add a single candle to all cache layers (write-through).
        
        This is called when a new candle is completed in real-time.
        """
        try:
            self.stats["writes"] += 1
            
            # ─────────── L1: In-Memory ─────────── #
            l1_key = self._get_l1_key(symbol, interval)
            
            if l1_key not in self.l1_cache:
                self.l1_cache[l1_key] = OrderedDict()
            
            # Use timestamp as key for ordering
            ts = candle.get("timestamp", datetime.now().isoformat())
            self.l1_cache[l1_key][ts] = candle
            
            # LRU: Keep only last N candles
            while len(self.l1_cache[l1_key]) > self.l1_size:
                self.l1_cache[l1_key].popitem(last=False)
            
            # ─────────── L2: Redis ─────────── #
            if self.redis and hasattr(self.redis, 'rpush'):
                try:
                    l2_key = self._get_l2_key(symbol, interval)
                    candle_json = json.dumps(candle)
                    
                    # Add to Redis list
                    self.redis.rpush(l2_key, candle_json)
                    
                    # Trim to keep only last N candles
                    self.redis.ltrim(l2_key, -self.l2_size, -1)
                    
                    # Set expiry (24 hours)
                    self.redis.expire(l2_key, 86400)
                    
                except Exception as e:
                    logger.debug(f"L2 write error: {e}")
            
            # ─────────── L3: PostgreSQL (async) ─────────── #
            # Database writes are handled separately by the main loop
            # to avoid blocking real-time updates
            
            logger.debug(f"✅ Cached candle: {symbol} {interval} @ {ts}")
            
        except Exception as e:
            logger.error(f"Error adding candle to cache: {e}")
    
    async def add_candles_bulk(self, symbol: str, interval: str, candles: List[Dict[str, Any]]):
        """Add multiple candles at once (for backfilling)."""
        for candle in candles:
            await self.add_candle(symbol, interval, candle)
    
    def _populate_l1(self, symbol: str, interval: str, candles: List[Dict]):
        """Populate L1 cache from higher layer."""
        l1_key = self._get_l1_key(symbol, interval)
        self.l1_cache[l1_key] = OrderedDict()
        
        for candle in candles[-self.l1_size:]:
            ts = candle.get("timestamp", datetime.now().isoformat())
            self.l1_cache[l1_key][ts] = candle
    
    async def _populate_caches(self, symbol: str, interval: str, candles: List[Dict]):
        """Populate both L1 and L2 from L3 data."""
        # L1
        self._populate_l1(symbol, interval, candles)
        
        # L2
        if self.redis and hasattr(self.redis, 'rpush'):
            try:
                l2_key = self._get_l2_key(symbol, interval)
                
                # Clear existing
                self.redis.delete(l2_key)
                
                # Add last N candles
                for candle in candles[-self.l2_size:]:
                    self.redis.rpush(l2_key, json.dumps(candle))
                
                # Set expiry
                self.redis.expire(l2_key, 86400)
                
            except Exception as e:
                logger.debug(f"Error populating L2: {e}")
    
    def _list_to_dataframe(self, candles: List[Dict]) -> pd.DataFrame:
        """Convert list of candles to DataFrame."""
        if not candles:
            return pd.DataFrame()
        
        df = pd.DataFrame(candles)
        
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df = df.set_index('timestamp')
        
        # Ensure required columns
        required = ['open', 'high', 'low', 'close', 'volume']
        for col in required:
            if col not in df.columns:
                df[col] = 0.0
        
        return df[required]
    
    def _dataframe_to_list(self, df: pd.DataFrame) -> List[Dict]:
        """Convert DataFrame to list of candle dicts."""
        if df.empty:
            return []
        
        df_reset = df.reset_index()
        
        candles = []
        for _, row in df_reset.iterrows():
            candle = {
                "timestamp": row.get("timestamp", row.name).isoformat() if hasattr(row.get("timestamp", row.name), "isoformat") else str(row.get("timestamp", row.name)),
                "open": float(row.get("open", 0)),
                "high": float(row.get("high", 0)),
                "low": float(row.get("low", 0)),
                "close": float(row.get("close", 0)),
                "volume": float(row.get("volume", 0)),
            }
            candles.append(candle)
        
        return candles
    
    def _standardize_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Standardize column names from database."""
        rename_map = {
            "open_price": "open",
            "high_price": "high",
            "low_price": "low",
            "close_price": "close",
        }
        
        df = df.rename(columns=rename_map)
        
        # Ensure timestamp is index
        if "timestamp" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
            df = df.set_index("timestamp")
        
        return df
    
    def clear_l1(self, symbol: Optional[str] = None):
        """Clear L1 cache (for specific symbol or all)."""
        if symbol:
            keys_to_clear = [k for k in self.l1_cache.keys() if k.startswith(symbol)]
            for key in keys_to_clear:
                del self.l1_cache[key]
        else:
            self.l1_cache.clear()
        
        logger.info(f"Cleared L1 cache{' for ' + symbol if symbol else ''}")
    
    async def warm_up(self, symbol: str, interval: str, n: int = 150):
        """
        Warm up the cache by pre-loading data from database.
        
        Call this on startup to ensure fast first queries.
        """
        logger.info(f"Warming up cache for {symbol} {interval}...")
        
        try:
            # Force L3 fetch which will populate L1 and L2
            df = await self.get_candles(symbol, interval, n=n)
            
            if not df.empty:
                logger.info(f"✅ Cache warmed up: {symbol} {interval} ({len(df)} candles)")
            else:
                logger.warning(f"⚠️ No data to warm up cache for {symbol} {interval}")
                
        except Exception as e:
            logger.error(f"Error warming up cache: {e}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache performance statistics."""
        total_requests = (
            self.stats["l1_hits"] + self.stats["l1_misses"]
        )
        
        l1_hit_rate = (
            self.stats["l1_hits"] / total_requests * 100
            if total_requests > 0 else 0
        )
        
        l2_requests = self.stats["l2_hits"] + self.stats["l2_misses"]
        l2_hit_rate = (
            self.stats["l2_hits"] / l2_requests * 100
            if l2_requests > 0 else 0
        )
        
        return {
            **self.stats,
            "l1_size": sum(len(v) for v in self.l1_cache.values()),
            "l1_hit_rate": round(l1_hit_rate, 2),
            "l2_hit_rate": round(l2_hit_rate, 2),
            "total_requests": total_requests,
        }
