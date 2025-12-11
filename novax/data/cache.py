"""
Redis Cache Manager
Caches market structure, order blocks, and recent data
"""

import redis
import json
import pickle
from typing import Any, Optional, List
from datetime import timedelta
import logging

from ..config.settings import RedisConfig
from ..core.types import MarketStructure, OrderBlock

logger = logging.getLogger(__name__)


class CacheManager:
    """
    Redis cache manager for fast data access
    
    Cached Data:
    - Market structure state (per symbol/timeframe)
    - Order blocks (active OBs)
    - Recent candles (rolling window)
    - Signal generation state
    """
    
    def __init__(self, config: RedisConfig):
        """
        Args:
            config: Redis configuration
        """
        self.config = config
        self.client = None
        self.enabled = config.enabled
        
        if self.enabled:
            self._connect()
    
    def _connect(self):
        """Connect to Redis"""
        try:
            self.client = redis.Redis(
                host=self.config.host,
                port=self.config.port,
                db=self.config.db,
                password=self.config.password,
                decode_responses=False,  # We'll handle encoding
                socket_timeout=5,
                socket_connect_timeout=5
            )
            
            # Test connection
            self.client.ping()
            
            logger.info(f"✅ Redis connected: {self.config.host}:{self.config.port}")
            
        except Exception as e:
            logger.error(f"❌ Redis connection failed: {e}")
            self.enabled = False
            self.client = None
    
    def _make_key(self, *parts: str) -> str:
        """Create cache key from parts"""
        return ":".join(["novax_v2"] + list(parts))
    
    def set(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None
    ) -> bool:
        """
        Set cache value
        
        Args:
            key: Cache key
            value: Value to cache (will be pickled)
            ttl: Time to live in seconds (None = default TTL)
            
        Returns:
            True if successful
        """
        if not self.enabled or not self.client:
            return False
        
        try:
            # Pickle the value
            pickled = pickle.dumps(value)
            
            # Set with TTL
            ttl_seconds = ttl or self.config.ttl_seconds
            
            self.client.setex(
                self._make_key(key),
                ttl_seconds,
                pickled
            )
            
            return True
            
        except Exception as e:
            logger.error(f"Cache set error: {e}")
            return False
    
    def get(self, key: str) -> Optional[Any]:
        """
        Get cache value
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None
        """
        if not self.enabled or not self.client:
            return None
        
        try:
            pickled = self.client.get(self._make_key(key))
            
            if pickled is None:
                return None
            
            return pickle.loads(pickled)
            
        except Exception as e:
            logger.error(f"Cache get error: {e}")
            return None
    
    def delete(self, key: str) -> bool:
        """Delete cache key"""
        if not self.enabled or not self.client:
            return False
        
        try:
            self.client.delete(self._make_key(key))
            return True
        except Exception as e:
            logger.error(f"Cache delete error: {e}")
            return False
    
    def exists(self, key: str) -> bool:
        """Check if key exists"""
        if not self.enabled or not self.client:
            return False
        
        try:
            return bool(self.client.exists(self._make_key(key)))
        except Exception as e:
            logger.error(f"Cache exists error: {e}")
            return False
    
    # ========================================================================
    # Specialized methods for trading data
    # ========================================================================
    
    def cache_market_structure(
        self,
        symbol: str,
        timeframe: str,
        structure: MarketStructure
    ) -> bool:
        """Cache market structure state"""
        key = f"structure:{symbol}:{timeframe}"
        return self.set(key, structure, ttl=3600)  # 1 hour
    
    def get_market_structure(
        self,
        symbol: str,
        timeframe: str
    ) -> Optional[MarketStructure]:
        """Get cached market structure"""
        key = f"structure:{symbol}:{timeframe}"
        return self.get(key)
    
    def cache_order_blocks(
        self,
        symbol: str,
        timeframe: str,
        order_blocks: List[OrderBlock]
    ) -> bool:
        """Cache order blocks"""
        key = f"orderblocks:{symbol}:{timeframe}"
        return self.set(key, order_blocks, ttl=3600)
    
    def get_order_blocks(
        self,
        symbol: str,
        timeframe: str
    ) -> Optional[List[OrderBlock]]:
        """Get cached order blocks"""
        key = f"orderblocks:{symbol}:{timeframe}"
        return self.get(key)
    
    def cache_signal_state(
        self,
        symbol: str,
        state: dict
    ) -> bool:
        """Cache signal generation state"""
        key = f"signal_state:{symbol}"
        return self.set(key, state, ttl=1800)  # 30 minutes
    
    def get_signal_state(
        self,
        symbol: str
    ) -> Optional[dict]:
        """Get cached signal state"""
        key = f"signal_state:{symbol}"
        return self.get(key)
    
    def increment_counter(
        self,
        counter_name: str,
        amount: int = 1
    ) -> int:
        """
        Increment a counter
        
        Args:
            counter_name: Name of counter
            amount: Amount to increment
            
        Returns:
            New counter value
        """
        if not self.enabled or not self.client:
            return 0
        
        try:
            key = self._make_key("counter", counter_name)
            return self.client.incrby(key, amount)
        except Exception as e:
            logger.error(f"Counter increment error: {e}")
            return 0
    
    def get_counter(self, counter_name: str) -> int:
        """Get counter value"""
        if not self.enabled or not self.client:
            return 0
        
        try:
            key = self._make_key("counter", counter_name)
            value = self.client.get(key)
            return int(value) if value else 0
        except Exception as e:
            logger.error(f"Counter get error: {e}")
            return 0
    
    def set_flag(
        self,
        flag_name: str,
        value: bool,
        ttl: Optional[int] = None
    ) -> bool:
        """Set a boolean flag"""
        key = f"flag:{flag_name}"
        return self.set(key, value, ttl=ttl)
    
    def get_flag(self, flag_name: str) -> bool:
        """Get a boolean flag"""
        key = f"flag:{flag_name}"
        value = self.get(key)
        return bool(value) if value is not None else False
    
    def clear_all(self, pattern: str = "novax_v2:*"):
        """Clear all cache keys matching pattern"""
        if not self.enabled or not self.client:
            return
        
        try:
            keys = self.client.keys(pattern)
            if keys:
                self.client.delete(*keys)
                logger.info(f"🗑️ Cleared {len(keys)} cache keys")
        except Exception as e:
            logger.error(f"Cache clear error: {e}")
    
    def get_stats(self) -> dict:
        """Get cache statistics"""
        if not self.enabled or not self.client:
            return {}
        
        try:
            info = self.client.info()
            return {
                "connected": True,
                "keys": self.client.dbsize(),
                "memory_used": info.get("used_memory_human"),
                "hits": info.get("keyspace_hits", 0),
                "misses": info.get("keyspace_misses", 0),
            }
        except Exception as e:
            logger.error(f"Cache stats error: {e}")
            return {"connected": False}
    
    def close(self):
        """Close Redis connection"""
        if self.client:
            self.client.close()
            logger.info("✅ Redis connection closed")
