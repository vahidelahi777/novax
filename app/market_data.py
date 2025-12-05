"""Market data fetcher (minimal)
Provides MarketDataFetcher.get_time_series which returns a pandas DataFrame with
columns: open, high, low, close, volume. This implementation returns deterministic
synthetic data when external API is not configured, enabling local tests and CI.
"""

from __future__ import annotations

import hashlib
from typing import Optional
import logging
import numpy as np
import pandas as pd
from datetime import datetime
from io import StringIO

logger = logging.getLogger(__name__)


class MarketDataFetcher:
    """Minimal market data provider.

    - If a TwelveData API key is provided and requests is available, this can be
      extended to call the real API. For testability we return synthetic data.
    """

    def __init__(self, api_key: Optional[str] = None, cache: Optional[object] = None):
        self.api_key = api_key
        self.cache = cache

        # Import requests lazily so local tests without the package can still run
        try:
            import requests  # noqa: F401

            self._requests_available = True
        except Exception:
            self._requests_available = False

    def _interval_to_pandas(self, interval: str) -> str:
        mapping = {
            "1min": "T",
            "5min": "5T",
            "15min": "15T",
            "30min": "30T",
            "1h": "H",
            "4h": "4H",
            "1day": "D",
            "1d": "D",
            "D": "D",
        }
        return mapping.get(interval, "5T")

    def get_time_series(self, symbol: str, interval: str = "5min", outputsize: int = 150) -> Optional[pd.DataFrame]:
        """Return synthetic OHLCV DataFrame for the given symbol.

        The function produces deterministic random-walk data seeded by the symbol
        so results are reproducible across runs for the same symbol.
        """
        try:
            # Check cache
            if self.cache is not None and getattr(self.cache, "enabled", False):
                try:
                    key = f"md:{symbol}:{interval}:{outputsize}"
                    raw = self.cache.get(key)
                    if raw:
                        # assume cache stores JSON string; read safely (wrap literal string in StringIO)
                        try:
                            buf = StringIO(raw)
                            df = pd.read_json(buf, convert_dates=True)
                        except Exception:
                            # fallback: let pandas try directly
                            df = pd.read_json(raw, convert_dates=True)
                        return df
                except Exception:
                    # ignore cache errors
                    pass

            # Try live market data if an API key is configured and requests is available
            live_df = self._fetch_live(symbol, interval, outputsize)
            if live_df is not None and not live_df.empty:
                # Cache live data for reuse with appropriate TTL based on interval
                if self.cache is not None and getattr(self.cache, "enabled", False):
                    try:
                        key = f"md:{symbol}:{interval}:{outputsize}"
                        # ✅ Set cache TTL based on interval to avoid stale data
                        ttl_map = {
                            "1min": 60,      # 1 minute
                            "5min": 300,     # 5 minutes
                            "15min": 900,    # 15 minutes
                            "30min": 1800,   # 30 minutes
                            "1h": 3600,      # 1 hour
                            "4h": 14400,     # 4 hours
                            "1d": 86400,     # 1 day
                        }
                        ttl = ttl_map.get(interval, 300)  # Default 5 minutes
                        self.cache.set(key, live_df.to_json(date_format="iso"), ex=ttl)
                        logger.debug(f"Cached market data for {symbol} with TTL={ttl}s")
                    except Exception as e:
                        logger.debug(f"Cache set failed: {e}")
                        pass
                return live_df

            # Generate deterministic synthetic series
            freq = self._interval_to_pandas(interval)
            end = datetime.utcnow()
            # Create datetime index ending at 'end'
            periods = int(outputsize)
            idx = pd.date_range(end=end, periods=periods, freq=freq)

            # Seed RNG deterministically from symbol
            seed = int(hashlib.sha256(symbol.encode()).hexdigest(), 16) % (2**32)
            rng = np.random.default_rng(seed)

            # Base price derived from symbol hash
            base = 100.0 + (seed % 1000) / 10.0
            # Random walk
            steps = rng.normal(loc=0, scale=0.5, size=periods)
            price = base + np.cumsum(steps)

            # Construct OHLC
            open_ = price + rng.normal(0, 0.1, size=periods)
            close = price + rng.normal(0, 0.1, size=periods)
            high = np.maximum(open_, close) + np.abs(rng.normal(0, 0.5, size=periods))
            low = np.minimum(open_, close) - np.abs(rng.normal(0, 0.5, size=periods))
            volume = rng.integers(1000, 10000, size=periods)

            df = pd.DataFrame({"datetime": idx, "open": open_, "high": high, "low": low, "close": close, "volume": volume})
            df.set_index("datetime", inplace=True)

            # Save to cache if available
            if self.cache is not None and getattr(self.cache, "enabled", False):
                try:
                    key = f"md:{symbol}:{interval}:{outputsize}"
                    # store as json string
                    self.cache.set(key, df.to_json(date_format="iso"))
                except Exception:
                    pass

            return df

        except Exception as e:
            logger.warning(f"MarketDataFetcher error for {symbol}: {e}")
            return None

    # ------------------------------------------------------------------ #
    # Live data (TwelveData minimal)
    # ------------------------------------------------------------------ #
    def _fetch_live(self, symbol: str, interval: str, outputsize: int) -> Optional[pd.DataFrame]:
        """Attempt to fetch live data from TwelveData; fallback handled by caller."""
        if not self.api_key or not self._requests_available:
            return None

        try:
            import requests

            url = "https://api.twelvedata.com/time_series"
            params = {
                "symbol": symbol,
                "interval": interval,
                "apikey": self.api_key,
                "outputsize": int(outputsize),
                "format": "JSON",
            }
            resp = requests.get(url, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()

            values = data.get("values")
            if not values:
                return None

            df = pd.DataFrame(values)
            # Ensure required columns exist and proper types
            required_cols = {"open", "high", "low", "close"}
            if not required_cols.issubset(df.columns):
                return None

            # Normalize types
            for col in ["open", "high", "low", "close", "volume"]:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors="coerce")
            
            # ✅ Data validation: remove invalid candles
            df = df.dropna(subset=["open", "high", "low", "close"])
            
            # ✅ Validate OHLC relationships (High >= Low, etc.)
            invalid_mask = (df["high"] < df["low"]) | (df["high"] < df["open"]) | (df["high"] < df["close"]) | (df["low"] > df["open"]) | (df["low"] > df["close"])
            if invalid_mask.any():
                logger.warning(f"Found {invalid_mask.sum()} invalid candles for {symbol}, removing them")
                df = df[~invalid_mask]

            # Ensure volume column exists (add dummy volume if missing)
            if "volume" not in df.columns:
                df["volume"] = 1000000  # Default volume
                logger.info(f"Added dummy volume for {symbol}")

            # Parse datetime and sort ascending
            ts_col = "datetime" if "datetime" in df.columns else "time"
            df[ts_col] = pd.to_datetime(df[ts_col], errors="coerce", utc=True)
            df = df.dropna(subset=[ts_col])
            df = df.sort_values(ts_col).set_index(ts_col)

            return df
        except Exception as exc:
            logger.warning("Live fetch failed for %s (%s): %s", symbol, interval, exc)
            return None
