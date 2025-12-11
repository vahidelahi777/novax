"""
Price Change Monitor
Tracks significant price movements and sends alerts
"""

from datetime import datetime, timedelta
from typing import Dict, Optional
import logging

logger = logging.getLogger(__name__)


class PriceChangeMonitor:
    """
    Monitors price changes and sends alerts for significant moves
    """
    
    def __init__(self, notifier, min_change_pct: float = 0.5):
        """
        Args:
            notifier: TelegramNotifier instance
            min_change_pct: Minimum change % to trigger alert
        """
        self.notifier = notifier
        self.min_change_pct = min_change_pct
        
        # Track last prices and alert times
        self.last_prices: Dict[str, float] = {}
        self.last_alert_times: Dict[str, datetime] = {}
        self.min_alert_interval = timedelta(minutes=15)  # Don't spam
    
    def should_send_alert(self, symbol: str, current_price: float) -> bool:
        """
        Check if price change alert should be sent
        
        Args:
            symbol: Trading symbol
            current_price: Current price
            
        Returns:
            True if alert should be sent
        """
        
        # No previous price - store and skip
        if symbol not in self.last_prices:
            self.last_prices[symbol] = current_price
            return False
        
        # Check alert cooldown
        last_alert = self.last_alert_times.get(symbol)
        if last_alert:
            time_since_alert = datetime.utcnow() - last_alert
            if time_since_alert < self.min_alert_interval:
                return False  # Too soon
        
        # Calculate change
        old_price = self.last_prices[symbol]
        change_pct = ((current_price - old_price) / old_price) * 100
        
        # Check if significant
        return abs(change_pct) >= self.min_change_pct
    
    def send_change_alert(
        self,
        symbol: str,
        current_price: float,
        timeframe: str = "5min"
    ) -> bool:
        """
        Send price change alert
        
        Args:
            symbol: Trading symbol
            current_price: Current price
            timeframe: Timeframe
            
        Returns:
            True if sent successfully
        """
        
        if symbol not in self.last_prices:
            self.last_prices[symbol] = current_price
            return False
        
        old_price = self.last_prices[symbol]
        change_pct = ((current_price - old_price) / old_price) * 100
        
        # Send alert
        success = self.notifier.send_price_change_alert(
            symbol=symbol,
            old_price=old_price,
            new_price=current_price,
            change_pct=change_pct,
            timeframe=timeframe
        )
        
        if success:
            # Update tracking
            self.last_prices[symbol] = current_price
            self.last_alert_times[symbol] = datetime.utcnow()
            
            logger.info(
                f"📊 Price alert sent: {symbol} {change_pct:+.2f}% "
                f"({old_price:.2f} → {current_price:.2f})"
            )
        
        return success
    
    def update_price(self, symbol: str, price: float):
        """Update stored price without sending alert"""
        self.last_prices[symbol] = price
    
    async def check_and_alert(self, symbol: str, current_price: float, timeframe: str = "5min"):
        """Check price and send alert if needed"""
        
        if self.should_send_alert(symbol, current_price):
            self.send_change_alert(symbol, current_price, timeframe)
