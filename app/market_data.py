"""
Market Data Fetcher (REST API)
Provides historical and backfill data via TwelveData API.
Used as a fallback/supplement to the HybridMarketDataManager.
"""

from __future__ import annotations

import logging
import pandas as pd
from typing import Optional
from io import StringIO

logger = logging.getLogger(__name__)


class MarketDataFetcher:
    """
    Fetches market data from TwelveData REST API.
    """

    def __init__(self, api_key: Optional[str] = None, cache: Optional[object] = None):
        self.api_key = api_key
        self.cache = cache
        self.base_url = "https://api.twelvedata.com"

        try:
            import requests
            self.session = requests.Session()
            self._requests_available = True
        except ImportError:
            self._requests_available = False
            logger.warning("Requests library not found. Live data fetching disabled.")

    def get_time_series(self, symbol: str, interval: str = "5min", outputsize: int = 150) -> Optional[pd.DataFrame]:
        """
        Fetch OHLCV data for the given symbol.
        """
        # 1. Check Cache
        if self.cache and getattr(self.cache, "enabled", False):
            try:
                key = f"md:{symbol}:{interval}:{outputsize}"
                cached_data = self.cache.get(key)
                if cached_data:
                    return pd.read_json(StringIO(cached_data), convert_dates=True)
            except Exception as e:
                logger.debug(f"Cache miss/error for {symbol}: {e}")

        # 2. Fetch Live Data
        df = self._fetch_live(symbol, interval, outputsize)
        
        # 3. Cache Result
        if df is not None and not df.empty and self.cache and getattr(self.cache, "enabled", False):
            try:
                key = f"md:{symbol}:{interval}:{outputsize}"
                ttl = self._get_ttl(interval)
                self.cache.set(key, df.to_json(date_format="iso"), ex=ttl)
            except Exception as e:
                logger.debug(f"Failed to cache data for {symbol}: {e}")

        return df

    def _fetch_live(self, symbol: str, interval: str, outputsize: int) -> Optional[pd.DataFrame]:
        """
        Execute API request to TwelveData.
        """
        if not self._requests_available or not self.api_key:
            logger.warning("Cannot fetch live data: Missing API key or requests library.")
            return None

        try:
            url = f"{self.base_url}/time_series"
            params = {
                "symbol": symbol,
                "interval": interval,
                "outputsize": outputsize,
                "apikey": self.api_key,
                "format": "JSON"
            }
            
            response = self.session.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()

            if "values" not in data:
                logger.error(f"API Error for {symbol}: {data.get('message', 'Unknown error')}")
                return None

            df = pd.DataFrame(data["values"])

            # Ensure 'volume' column exists, if not, create it with 0
            if 'volume' not in df.columns:
                df['volume'] = 0
            
            # Clean and Format Data
            df = df.rename(columns={
                "datetime": "timestamp",
                "open": "open",
                "high": "high",
                "low": "low",
                "close": "close",
                "volume": "volume"
            })
            
            # Convert types
            numeric_cols = ["open", "high", "low", "close", "volume"]
            for col in numeric_cols:
                df[col] = pd.to_numeric(df[col], errors="coerce")
            
            df["timestamp"] = pd.to_datetime(df["timestamp"])
            # df.set_index("timestamp", inplace=True) # This was the problem
            df.sort_values(by="timestamp", inplace=True)
            
            return df

        except Exception as e:
            logger.error(f"Failed to fetch data for {symbol}: {e}")
            return None

    def _get_ttl(self, interval: str) -> int:
        """Return cache TTL in seconds based on interval."""
        ttl_map = {
            "1min": 60,
            "5min": 300,
            "15min": 900,
            "30min": 1800,
            "1h": 3600,
            "4h": 14400,
            "1day": 86400,
        }




