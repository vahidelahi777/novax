"""
Market Data Module
Fetches real-time and historical data from TwelveData API
"""

from twelvedata import TDClient
import pandas as pd
from typing import Dict, Optional, List
import logging

from app.cache import MarketDataCache

logger = logging.getLogger(__name__)


class MarketDataFetcher:
    """Fetches market data from TwelveData API"""
    
    def __init__(self, api_key: str, cache: Optional[MarketDataCache] = None):
        """
        Initialize TwelveData client
        
        Args:
            api_key: TwelveData API key
        """
        self.client = TDClient(apikey=api_key)
        self.cache = cache
        logger.info("TwelveData client initialized")
    
    def get_latest_price(self, symbol: str) -> Optional[Dict]:
        """
        Get latest price for a symbol
        
        Args:
            symbol: Trading symbol (e.g., 'AAPL', 'BTC/USD')
            
        Returns:
            Dictionary with price data or None if failed
        """
        try:
            price_data = self.client.price(symbol=symbol).as_json()
            logger.info(f"Fetched price for {symbol}: {price_data}")
            return price_data
        except Exception as e:
            logger.error(f"Error fetching price for {symbol}: {e}")
            return None
    
    def get_time_series(self, symbol: str, interval: str = "1day", 
                       outputsize: int = 100) -> Optional[pd.DataFrame]:
        """
        Get historical time series data
        
        Args:
            symbol: Trading symbol
            interval: Time interval (1min, 5min, 15min, 30min, 1h, 1day, etc.)
            outputsize: Number of data points to retrieve
            
        Returns:
            DataFrame with OHLCV data or None if failed
        """
        try:
            if self.cache:
                cached_df = self.cache.get_time_series(symbol, interval)
                if cached_df is not None and len(cached_df) >= outputsize:
                    logger.info("Returning cached time series for %s (%s)", symbol, interval)
                    return cached_df.tail(outputsize)

            ts = self.client.time_series(
                symbol=symbol,
                interval=interval,
                outputsize=outputsize
            )
            df = ts.as_pandas()
            
            # Ensure datetime index
            if not isinstance(df.index, pd.DatetimeIndex):
                df.index = pd.to_datetime(df.index)
            
            # Sort by date ascending
            df = df.sort_index()
            if self.cache:
                self.cache.set_time_series(symbol, interval, df)
            
            logger.info(f"Fetched {len(df)} bars for {symbol} ({interval})")
            return df
            
        except Exception as e:
            logger.error(f"Error fetching time series for {symbol}: {e}")
            return None
    
    def get_quote(self, symbol: str) -> Optional[Dict]:
        """
        Get detailed quote including bid/ask, volume, etc.
        
        Args:
            symbol: Trading symbol
            
        Returns:
            Dictionary with quote data or None if failed
        """
        try:
            quote = self.client.quote(symbol=symbol).as_json()
            logger.info(f"Fetched quote for {symbol}")
            return quote
        except Exception as e:
            logger.error(f"Error fetching quote for {symbol}: {e}")
            return None
    
    def get_multiple_prices(self, symbols: List[str]) -> Dict[str, Optional[Dict]]:
        """
        Get prices for multiple symbols
        
        Args:
            symbols: List of trading symbols
            
        Returns:
            Dictionary mapping symbols to their price data
        """
        prices = {}
        for symbol in symbols:
            prices[symbol] = self.get_latest_price(symbol)
        return prices
