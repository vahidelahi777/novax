"""
Redis Cache Module
Handles caching of market data time series to reduce API calls
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any, Optional

import pandas as pd

try:
    import redis
except ImportError:  # pragma: no cover - dependency should be installed
    redis = None  # type: ignore

logger = logging.getLogger(__name__)


class MarketDataCache:
    """Simple Redis-backed cache for market data time series."""

    def __init__(
        self,
        host: str = "localhost",
        port: int = 6379,
        db: int = 0,
        password: Optional[str] = None,
        enabled: bool = True,
        ttl_fallback: int = 600,
    ) -> None:
        self.enabled = enabled and redis is not None
        self.ttl_fallback = ttl_fallback
        self._client: Optional[Any] = None

        if not self.enabled:
            if redis is None:
                logger.warning("Redis python client not installed; caching disabled")
            else:
                logger.info("Redis caching explicitly disabled via configuration")
            return

        try:
            self._client = redis.Redis(
                host=host,
                port=port,
                db=db,
                password=password,
                socket_connect_timeout=5,
                socket_timeout=5,
                decode_responses=True,
            )
            # lazy connection; ping will check later
            logger.info("Redis cache configured at %s:%s (db=%s)", host, port, db)
        except redis.RedisError as exc:  # pragma: no cover
            logger.error("Failed to initialise Redis cache: %s", exc)
            self._client = None
            self.enabled = False

    # ------------------------------------------------------------------
    def ping(self) -> bool:
        """Check connectivity to Redis."""
        if not self.enabled or not self._client:
            return False

        try:
            return bool(self._client.ping())
        except redis.RedisError as exc:
            logger.error("Redis ping failed: %s", exc)
            return False

    # ------------------------------------------------------------------
    def get_time_series(self, symbol: str, interval: str) -> Optional[pd.DataFrame]:
        """Retrieve cached time series for symbol/interval."""
        if not self.enabled or not self._client:
            return None

        cache_key = self._build_key(symbol, interval)
        try:
            payload = self._client.get(cache_key)
            if not payload:
                return None

            envelope = json.loads(payload)
            frame_json = envelope.get("frame")
            if not frame_json:
                return None

            df = pd.read_json(frame_json, orient="split")
            # Ensure datetime index after round-trip
            if not isinstance(df.index, pd.DatetimeIndex):
                df.index = pd.to_datetime(df.index)

            logger.debug(
                "Cache hit for %s/%s (updated %s)",
                symbol,
                interval,
                envelope.get("cached_at"),
            )
            return df.sort_index()
        except (json.JSONDecodeError, ValueError) as exc:
            logger.warning("Failed to decode cached time series for %s/%s: %s", symbol, interval, exc)
            return None
        except redis.RedisError as exc:  # pragma: no cover - network issues
            logger.error("Redis error during get for %s/%s: %s", symbol, interval, exc)
            return None

    # ------------------------------------------------------------------
    def set_time_series(self, symbol: str, interval: str, data: pd.DataFrame) -> None:
        """Store time series data in cache."""
        if not self.enabled or not self._client:
            return

        cache_key = self._build_key(symbol, interval)
        payload = {
            "frame": data.to_json(orient="split", date_format="iso"),
            "cached_at": datetime.utcnow().isoformat(),
        }

        ttl = self._derive_ttl(interval)
        try:
            self._client.set(cache_key, json.dumps(payload), ex=ttl)
            logger.debug("Cached %s bars for %s/%s with ttl=%s", len(data), symbol, interval, ttl)
        except redis.RedisError as exc:  # pragma: no cover
            logger.error("Redis error during set for %s/%s: %s", symbol, interval, exc)

    # ------------------------------------------------------------------
    def _build_key(self, symbol: str, interval: str) -> str:
        return f"novax:ts:{symbol.replace('/', '_').upper()}:{interval.lower()}"

    def _derive_ttl(self, interval: str) -> int:
        interval = interval.lower()
        try:
            if interval.endswith("min"):
                minutes = int(interval[:-3])
                return max(minutes * 120, 120)  # keep roughly two interval lengths
            if interval.endswith("h"):
                hours = int(interval[:-1])
                return max(hours * 7200, 3600)
            if interval in {"1day", "1d", "1day"}:
                return 60 * 60 * 25  # 25 hours
        except ValueError:
            logger.debug("Unable to parse interval '%s' for TTL", interval)

        return self.ttl_fallback