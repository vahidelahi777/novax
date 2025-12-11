"""
Trading Session Manager
Handles Asia, London, and New York session notifications
"""

from datetime import datetime, time, timedelta
from typing import Dict, Optional
import logging
import asyncio

logger = logging.getLogger(__name__)


class TradingSessionManager:
    """
    Manages trading session notifications
    
    Sessions (UTC):
    - Asia: 00:00 - 09:00
    - London: 08:00 - 17:00
    - New York: 13:00 - 22:00
    """
    
    # Session start times (UTC)
    SESSIONS = {
        "Asia": time(0, 0),      # 00:00 UTC
        "London": time(8, 0),    # 08:00 UTC
        "New York": time(13, 0)  # 13:00 UTC
    }
    
    def __init__(self, notifier, data_feed):
        """
        Args:
            notifier: TelegramNotifier instance
            data_feed: TwelveDataFeed instance
        """
        self.notifier = notifier
        self.data_feed = data_feed
        self.last_session_sent = {}
    
    def get_current_session(self) -> Optional[str]:
        """Get current trading session"""
        now = datetime.utcnow().time()
        
        # Check each session
        if time(0, 0) <= now < time(9, 0):
            return "Asia"
        elif time(8, 0) <= now < time(17, 0):
            return "London"
        elif time(13, 0) <= now < time(22, 0):
            return "New York"
        
        return None
    
    def should_send_session_alert(self, session: str) -> bool:
        """Check if session alert should be sent"""
        today = datetime.utcnow().date()
        last_sent = self.last_session_sent.get(session)
        
        # Don't send if already sent today
        if last_sent and last_sent == today:
            return False
        
        now = datetime.utcnow().time()
        session_time = self.SESSIONS[session]
        
        # Send within 5 minutes of session start
        time_diff = (
            datetime.combine(today, now) - 
            datetime.combine(today, session_time)
        )
        
        return timedelta(0) <= time_diff <= timedelta(minutes=5)
    
    async def check_and_send_session_alerts(self, symbols: list):
        """Check and send session start alerts"""
        
        for session_name, session_time in self.SESSIONS.items():
            if self.should_send_session_alert(session_name):
                logger.info(f"🌍 {session_name} session starting - sending alert...")
                
                # Get current prices
                prices = {}
                for symbol in symbols:
                    price = self.data_feed.get_current_price(symbol)
                    if price:
                        prices[symbol] = price
                
                # Determine market bias (simple)
                # TODO: Implement proper bias detection
                bias = "NEUTRAL"
                
                # Send notification
                success = self.notifier.send_trading_session_start(
                    session_name=session_name,
                    symbols=symbols,
                    current_prices=prices,
                    market_bias=bias
                )
                
                if success:
                    self.last_session_sent[session_name] = datetime.utcnow().date()
                    logger.info(f"✅ {session_name} session alert sent")
                else:
                    logger.error(f"❌ Failed to send {session_name} session alert")
