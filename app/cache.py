"""Simple Redis-backed MarketDataCache used by the bot.
Provides a thin wrapper with the API required by `app.main` and `MarketDataFetcher`.
This is minimal and safe: if Redis isn't available it will gracefully disable caching.
"""

import logging
from typing import Optional

logger = logging.getLogger(__name__)


class MarketDataCache:
    def __init__(
        self, host: str = "localhost", port: int = 6379, db: int = 0, password: Optional[str] = None, enabled: bool = True
    ):
        self.host = host
        self.port = int(port)
        self.db = int(db)
        self.password = password
        self.enabled = enabled
        self._client = None

        if not self.enabled:
            logger.info("MarketDataCache disabled by configuration")
            return

        try:
            import redis

            self._client = redis.Redis(
                host=self.host, port=self.port, db=self.db, password=self.password, decode_responses=True
            )
            # Test connection
            self._client.ping()
            logger.info(f"Connected to Redis at {self.host}:{self.port}/{self.db}")
        except Exception as e:
            logger.warning(f"Could not connect to Redis ({self.host}:{self.port}): {e} — disabling cache")
            self.enabled = False
            self._client = None

    @property
    def redis(self):
        return self._client

    def ping(self) -> bool:
        if not self.enabled or self._client is None:
            return False
        try:
            return bool(self._client.ping())
        except Exception:
            return False

    def get(self, key: str) -> Optional[str]:
        if not self.enabled or self._client is None:
            return None
        try:
            return self._client.get(key)
        except Exception as e:
            logger.debug(f"Cache get error for {key}: {e}")
            return None

    def set(self, key: str, value: str, ex: Optional[int] = None) -> bool:
        if not self.enabled or self._client is None:
            return False
        try:
            if ex:
                return bool(self._client.set(key, value, ex=ex))
            return bool(self._client.set(key, value))
        except Exception as e:
            logger.debug(f"Cache set error for {key}: {e}")
            return False

    def delete(self, key: str) -> bool:
        if not self.enabled or self._client is None:
            return False
        try:
            return bool(self._client.delete(key))
        except Exception as e:
            logger.debug(f"Cache delete error for {key}: {e}")
            return False
