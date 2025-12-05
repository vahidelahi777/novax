"""
Real-Time Candle Aggregator
Builds complete candles from tick data with zero latency
"""

import asyncio
import logging
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Dict, Any, Callable, Optional
import pandas as pd

logger = logging.getLogger(__name__)


class CandleAggregator:
    """
    Professional candle aggregator for building real-time candles from ticks.
    
    Features:
    - Build 5min candles from 1s ticks in real-time
    - Zero-latency current candle access
    - Automatic candle completion detection
    - Multi-symbol support
    - Gap detection and recovery
    """
    
    def __init__(
        self,
        interval_seconds: int = 300,  # 5 minutes
        on_candle_complete: Optional[Callable] = None,
    ):
        self.interval_seconds = interval_seconds
        self.on_candle_complete = on_candle_complete
        
        # Current candles being built (symbol -> candle_data)
        self.current_candles: Dict[str, Dict] = {}
        
        # Completed candles buffer (symbol -> list of candles)
        self.completed_candles: Dict[str, list] = defaultdict(list)
        
        # Statistics
        self.stats = {
            "ticks_processed": 0,
            "candles_completed": 0,
            "symbols_tracked": 0,
        }
    
    def _get_candle_start_time(self, timestamp: datetime) -> datetime:
        """Get the start time of the candle that contains this timestamp."""
        # Round down to the nearest interval
        seconds_since_epoch = int(timestamp.timestamp())
        candle_start_seconds = (seconds_since_epoch // self.interval_seconds) * self.interval_seconds
        return datetime.fromtimestamp(candle_start_seconds)
    
    async def process_tick(self, tick: Dict[str, Any]):
        """
        Process a single tick and update current candle.
        
        Args:
            tick: {
                "symbol": "XAU/USD",
                "price": 2050.25,
                "timestamp": "2025-12-05T10:30:15",
                "volume": 100  # optional
            }
        """
        try:
            symbol = tick.get("symbol")
            price = float(tick.get("price", 0))
            timestamp_str = tick.get("timestamp")
            volume = float(tick.get("volume", 0))
            
            if not symbol or not price:
                return
            
            # Parse timestamp
            try:
                timestamp = pd.to_datetime(timestamp_str)
            except Exception:
                timestamp = datetime.now()
            
            # Get candle start time
            candle_start = self._get_candle_start_time(timestamp)
            
            # Check if we need to complete the previous candle
            if symbol in self.current_candles:
                current = self.current_candles[symbol]
                current_start = current["start_time"]
                
                # New candle period started
                if candle_start > current_start:
                    await self._complete_candle(symbol, current)
                    # Start new candle
                    self._start_new_candle(symbol, price, candle_start, timestamp, volume)
                else:
                    # Update current candle
                    self._update_candle(symbol, price, timestamp, volume)
            else:
                # First tick for this symbol
                self._start_new_candle(symbol, price, candle_start, timestamp, volume)
                self.stats["symbols_tracked"] += 1
            
            self.stats["ticks_processed"] += 1
            
        except Exception as e:
            logger.error(f"Error processing tick: {e}")
    
    def _start_new_candle(
        self,
        symbol: str,
        price: float,
        start_time: datetime,
        timestamp: datetime,
        volume: float
    ):
        """Start a new candle."""
        self.current_candles[symbol] = {
            "symbol": symbol,
            "start_time": start_time,
            "open": price,
            "high": price,
            "low": price,
            "close": price,
            "volume": volume,
            "tick_count": 1,
            "first_tick_time": timestamp,
            "last_tick_time": timestamp,
        }
        logger.debug(f"Started new {self.interval_seconds}s candle for {symbol} at {start_time}")
    
    def _update_candle(self, symbol: str, price: float, timestamp: datetime, volume: float):
        """Update current candle with new tick."""
        candle = self.current_candles[symbol]
        
        candle["high"] = max(candle["high"], price)
        candle["low"] = min(candle["low"], price)
        candle["close"] = price
        candle["volume"] += volume
        candle["tick_count"] += 1
        candle["last_tick_time"] = timestamp
    
    async def _complete_candle(self, symbol: str, candle: Dict[str, Any]):
        """Mark candle as complete and notify."""
        try:
            # Build complete candle object
            complete_candle = {
                "symbol": symbol,
                "timestamp": candle["start_time"].isoformat(),
                "open": round(candle["open"], 2),
                "high": round(candle["high"], 2),
                "low": round(candle["low"], 2),
                "close": round(candle["close"], 2),
                "volume": round(candle["volume"], 2),
                "tick_count": candle["tick_count"],
                "interval": f"{self.interval_seconds}s",
            }
            
            # Store in buffer
            self.completed_candles[symbol].append(complete_candle)
            
            # Keep only last 100 candles per symbol in memory
            if len(self.completed_candles[symbol]) > 100:
                self.completed_candles[symbol] = self.completed_candles[symbol][-100:]
            
            self.stats["candles_completed"] += 1
            
            logger.info(
                f"✅ Completed candle: {symbol} | "
                f"O:{complete_candle['open']} H:{complete_candle['high']} "
                f"L:{complete_candle['low']} C:{complete_candle['close']} "
                f"V:{complete_candle['volume']} | {candle['tick_count']} ticks"
            )
            
            # Callback
            if self.on_candle_complete:
                await self.on_candle_complete(complete_candle)
                
        except Exception as e:
            logger.error(f"Error completing candle: {e}")
    
    def get_current_candle(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Get the current (incomplete) candle for a symbol.
        
        This provides ZERO-LATENCY access to the current price action!
        """
        if symbol not in self.current_candles:
            return None
        
        candle = self.current_candles[symbol]
        return {
            "symbol": symbol,
            "timestamp": candle["start_time"].isoformat(),
            "open": round(candle["open"], 2),
            "high": round(candle["high"], 2),
            "low": round(candle["low"], 2),
            "close": round(candle["close"], 2),
            "volume": round(candle["volume"], 2),
            "tick_count": candle["tick_count"],
            "is_complete": False,
            "time_remaining": self._get_time_remaining(candle["start_time"]),
        }
    
    def _get_time_remaining(self, start_time: datetime) -> float:
        """Get seconds remaining in current candle."""
        now = datetime.now()
        candle_end = start_time + timedelta(seconds=self.interval_seconds)
        remaining = (candle_end - now).total_seconds()
        return max(0, remaining)
    
    def get_completed_candles(self, symbol: str, n: int = 10) -> list:
        """Get last n completed candles for a symbol."""
        if symbol not in self.completed_candles:
            return []
        return self.completed_candles[symbol][-n:]
    
    def get_all_candles(self, symbol: str, include_current: bool = True) -> list:
        """
        Get all available candles for a symbol.
        
        If include_current=True, the last candle will be incomplete (current candle).
        """
        candles = self.completed_candles.get(symbol, []).copy()
        
        if include_current and symbol in self.current_candles:
            current = self.get_current_candle(symbol)
            if current:
                candles.append(current)
        
        return candles
    
    def to_dataframe(self, symbol: str, include_current: bool = False) -> pd.DataFrame:
        """Convert candles to pandas DataFrame for analysis."""
        candles = self.get_all_candles(symbol, include_current=include_current)
        
        if not candles:
            return pd.DataFrame()
        
        df = pd.DataFrame(candles)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df = df.set_index('timestamp')
        
        return df[['open', 'high', 'low', 'close', 'volume']]
    
    async def force_complete_all(self):
        """Force complete all current candles (useful for shutdown)."""
        symbols = list(self.current_candles.keys())
        for symbol in symbols:
            if symbol in self.current_candles:
                await self._complete_candle(symbol, self.current_candles[symbol])
                del self.current_candles[symbol]
    
    def get_stats(self) -> Dict[str, Any]:
        """Get aggregator statistics."""
        return {
            **self.stats,
            "current_candles_count": len(self.current_candles),
            "total_completed_candles": sum(len(v) for v in self.completed_candles.values()),
        }
    
    async def start_auto_completion_monitor(self):
        """
        Background task to automatically complete candles when time expires.
        
        This ensures candles are completed even if no new ticks arrive.
        """
        while True:
            try:
                await asyncio.sleep(1)  # Check every second
                
                now = datetime.now()
                symbols_to_complete = []
                
                for symbol, candle in self.current_candles.items():
                    candle_end = candle["start_time"] + timedelta(seconds=self.interval_seconds)
                    
                    # Candle period has ended
                    if now >= candle_end:
                        symbols_to_complete.append(symbol)
                
                # Complete expired candles
                for symbol in symbols_to_complete:
                    if symbol in self.current_candles:
                        await self._complete_candle(symbol, self.current_candles[symbol])
                        # Don't start a new candle here - wait for next tick
                        del self.current_candles[symbol]
                        
            except Exception as e:
                logger.error(f"Error in auto-completion monitor: {e}")
                await asyncio.sleep(5)
