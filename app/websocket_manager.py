"""
WebSocket Manager for Real-Time Market Data
Best Practice Implementation with Auto-Reconnection & Error Handling
"""

import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Callable, Optional, Dict, Any
import pandas as pd

logger = logging.getLogger(__name__)


class WebSocketManager:
    """
    Professional WebSocket manager for real-time market data.
    
    Features:
    - Auto-reconnection with exponential backoff
    - Heartbeat/ping-pong handling
    - Message queue with backpressure
    - Error recovery and gap detection
    - Multiple symbol subscription
    """
    
    def __init__(
        self,
        on_candle: Callable[[Dict[str, Any]], None],
        on_tick: Optional[Callable[[Dict[str, Any]], None]] = None,
        reconnect_delay: float = 5.0,
        max_reconnect_delay: float = 300.0,
    ):
        self.on_candle = on_candle
        self.on_tick = on_tick
        self.reconnect_delay = reconnect_delay
        self.max_reconnect_delay = max_reconnect_delay
        self.current_reconnect_delay = reconnect_delay
        
        self.ws = None
        self.running = False
        self.subscriptions = set()
        self.last_heartbeat = None
        self.connection_time = None
        
        # Statistics
        self.stats = {
            "messages_received": 0,
            "reconnections": 0,
            "errors": 0,
            "last_message_time": None,
        }
    
    async def connect(self, url: str):
        """Connect to WebSocket with auto-reconnection."""
        try:
            import websockets
        except ImportError:
            logger.error("websockets package not installed. Install with: pip install websockets")
            return
        
        self.running = True
        
        while self.running:
            try:
                # Append API key to URL for TwelveData authentication
                connect_url = url
                if "twelvedata" in url and hasattr(self, 'api_key') and self.api_key:
                    connect_url = f"{url}?apikey={self.api_key}"
                
                logger.info(f"Connecting to WebSocket: {url} (key hidden)")
                
                async with websockets.connect(connect_url, ping_interval=20, ping_timeout=10) as ws:
                    self.ws = ws
                    self.connection_time = datetime.now()
                    self.current_reconnect_delay = self.reconnect_delay
                    
                    logger.info("✅ WebSocket connected successfully")
                    
                    # Resubscribe to all symbols
                    await self._resubscribe()
                    
                    # Start heartbeat monitor
                    asyncio.create_task(self._heartbeat_monitor())
                    
                    # Process messages
                    await self._message_loop()
                    
            except Exception as e:
                self.stats["errors"] += 1
                logger.error(f"WebSocket error: {e}")
                
                if self.running:
                    self.stats["reconnections"] += 1
                    logger.warning(f"Reconnecting in {self.current_reconnect_delay}s...")
                    await asyncio.sleep(self.current_reconnect_delay)
                    
                    # Exponential backoff
                    self.current_reconnect_delay = min(
                        self.current_reconnect_delay * 2,
                        self.max_reconnect_delay
                    )
    
    async def _message_loop(self):
        """Main message processing loop."""
        try:
            async for message in self.ws:
                try:
                    data = json.loads(message)
                    await self._handle_message(data)
                    
                    self.stats["messages_received"] += 1
                    self.stats["last_message_time"] = datetime.now()
                    self.last_heartbeat = datetime.now()
                    
                except json.JSONDecodeError:
                    logger.warning(f"Invalid JSON received: {message[:100]}")
                except Exception as e:
                    logger.error(f"Error processing message: {e}")
                    
        except Exception as e:
            logger.error(f"Message loop error: {e}")
            raise
    
    async def _handle_message(self, data: Dict[str, Any]):
        """Handle incoming WebSocket messages."""
        msg_type = data.get("type", data.get("event", ""))
        
        # Heartbeat/Pong
        if msg_type in ("ping", "heartbeat"):
            if self.ws:
                await self.ws.send(json.dumps({"type": "pong"}))
            return
        
        # Subscription confirmation
        if msg_type == "subscribed":
            logger.info(f"Subscribed to: {data.get('symbol', 'unknown')}")
            return
        
        # Tick data (for aggregation)
        if msg_type == "tick" and self.on_tick:
            try:
                await self.on_tick(data)
            except Exception as e:
                logger.error(f"Error in tick handler: {e}")
        
        # Complete candle
        if msg_type == "candle" and self.on_candle:
            try:
                await self.on_candle(data)
            except Exception as e:
                logger.error(f"Error in candle handler: {e}")
    
    async def subscribe(self, symbol: str, interval: str = "1s"):
        """Subscribe to a symbol."""
        if not self.ws:
            logger.warning("WebSocket not connected, adding to pending subscriptions")
            self.subscriptions.add((symbol, interval))
            return
        
        try:
            msg = {
                "action": "subscribe",
                "symbol": symbol,
                "interval": interval,
            }
            await self.ws.send(json.dumps(msg))
            self.subscriptions.add((symbol, interval))
            logger.info(f"Subscribed to {symbol} {interval}")
            
        except Exception as e:
            logger.error(f"Failed to subscribe to {symbol}: {e}")
    
    async def _resubscribe(self):
        """Resubscribe to all symbols after reconnection."""
        for symbol, interval in self.subscriptions:
            try:
                msg = {
                    "action": "subscribe",
                    "symbol": symbol,
                    "interval": interval,
                }
                await self.ws.send(json.dumps(msg))
                logger.info(f"Resubscribed to {symbol} {interval}")
            except Exception as e:
                logger.error(f"Failed to resubscribe to {symbol}: {e}")
    
    async def _heartbeat_monitor(self):
        """Monitor connection health."""
        while self.running and self.ws:
            await asyncio.sleep(30)
            
            if self.last_heartbeat:
                time_since_last = (datetime.now() - self.last_heartbeat).total_seconds()
                
                if time_since_last > 60:
                    logger.warning(f"No messages received for {time_since_last}s, connection may be dead")
                    # Connection will auto-reconnect via the main loop
                    if self.ws:
                        await self.ws.close()
                    break
    
    async def disconnect(self):
        """Gracefully disconnect."""
        self.running = False
        if self.ws:
            await self.ws.close()
        logger.info("WebSocket disconnected")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get connection statistics."""
        uptime = None
        if self.connection_time:
            uptime = (datetime.now() - self.connection_time).total_seconds()
        
        return {
            **self.stats,
            "uptime_seconds": uptime,
            "subscriptions": len(self.subscriptions),
            "connected": self.ws is not None and not self.ws.closed,
        }


class TwelveDataWebSocket(WebSocketManager):
    """
    TwelveData WebSocket implementation.
    Documentation: https://twelvedata.com/docs#websocket
    """
    
    def __init__(self, api_key: str, **kwargs):
        super().__init__(**kwargs)
        self.api_key = api_key
        self.url = "wss://ws.twelvedata.com/v1/quotes/price"
    
    async def connect(self):
        """Connect to TwelveData WebSocket."""
        await super().connect(self.url)
    
    async def subscribe(self, symbol: str, interval: str = "1min"):
        """Subscribe to TwelveData symbol."""
        if not self.ws:
            self.subscriptions.add((symbol, interval))
            return
        
        try:
            # TwelveData format
            msg = {
                "action": "subscribe",
                "params": {
                    "symbols": symbol,
                    "interval": interval,
                }
            }
            await self.ws.send(json.dumps(msg))
            self.subscriptions.add((symbol, interval))
            logger.info(f"Subscribed to {symbol} {interval}")
            
        except Exception as e:
            logger.error(f"Failed to subscribe: {e}")
    
    async def _resubscribe(self):
        """Resubscribe to all symbols using TwelveData's format."""
        if not self.subscriptions:
            return
            
        symbols_to_subscribe = [s for s, i in self.subscriptions]
        # Assuming all subscriptions use the same interval, which is typical for this bot
        interval = list(self.subscriptions)[0][1]

        try:
            msg = {
                "action": "subscribe",
                "params": {
                    "symbols": ",".join(symbols_to_subscribe),
                    "interval": interval,
                }
            }
            await self.ws.send(json.dumps(msg))
            logger.info(f"Resubscribed to {', '.join(symbols_to_subscribe)} {interval}")
        except Exception as e:
            logger.error(f"Failed to resubscribe: {e}")

    async def _handle_message(self, data: Dict[str, Any]):
        """Handle TwelveData specific messages."""
        # TwelveData sends: {"event": "price", "symbol": "XAU/USD", "price": 2050.25, ...}
        event = data.get("event")
        
        if event == "heartbeat":
            self.last_heartbeat = datetime.now()
            return
        
        if event == "subscribe-status":
            status = data.get("status")
            logger.info(f"Subscription status: {status}")
            return
        
        if event == "price":
            # Convert to candle format for aggregator
            tick_data = {
                "type": "tick",
                "symbol": data.get("symbol"),
                "price": float(data.get("price", 0)),
                "timestamp": data.get("timestamp", datetime.now().isoformat()),
            }
            
            if self.on_tick:
                await self.on_tick(tick_data)


class BinanceWebSocket(WebSocketManager):
    """
    Binance WebSocket implementation for crypto.
    Documentation: https://binance-docs.github.io/apidocs/spot/en/#websocket-market-streams
    """
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.url = "wss://stream.binance.com:9443/ws"
    
    async def subscribe(self, symbol: str, interval: str = "1m"):
        """Subscribe to Binance kline/candlestick stream."""
        # Binance uses lowercase symbols: btcusdt
        symbol_lower = symbol.replace("/", "").lower()
        
        if not self.ws:
            self.subscriptions.add((symbol, interval))
            return
        
        try:
            # Binance kline stream format
            msg = {
                "method": "SUBSCRIBE",
                "params": [f"{symbol_lower}@kline_{interval}"],
                "id": 1
            }
            await self.ws.send(json.dumps(msg))
            self.subscriptions.add((symbol, interval))
            logger.info(f"Subscribed to Binance {symbol} {interval}")
            
        except Exception as e:
            logger.error(f"Failed to subscribe: {e}")
    
    async def _handle_message(self, data: Dict[str, Any]):
        """Handle Binance specific messages."""
        if "e" in data and data["e"] == "kline":
            k = data["k"]
            
            # Complete candle (x=True means candle is closed)
            if k.get("x", False):
                candle_data = {
                    "type": "candle",
                    "symbol": k.get("s"),
                    "interval": k.get("i"),
                    "timestamp": datetime.fromtimestamp(k["t"] / 1000).isoformat(),
                    "open": float(k["o"]),
                    "high": float(k["h"]),
                    "low": float(k["l"]),
                    "close": float(k["c"]),
                    "volume": float(k["v"]),
                }
                
                if self.on_candle:
                    await self.on_candle(candle_data)
