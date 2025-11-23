"""
Market Hours Module
Checks if markets are open based on symbol and timezone
"""

from datetime import datetime
import pytz
from typing import Dict, Optional
import logging

logger = logging.getLogger(__name__)


class MarketHours:
    """Check market hours for different assets"""
    
    # Market timezones
    TIMEZONES = {
        'US': pytz.timezone('America/New_York'),
        'UK': pytz.timezone('Europe/London'),
        'UTC': pytz.UTC
    }
    
    @staticmethod
    def is_stock_market_open() -> bool:
        """
        Check if US stock market is open
        NYSE/NASDAQ: Mon-Fri, 9:30 AM - 4:00 PM ET
        """
        now_et = datetime.now(MarketHours.TIMEZONES['US'])
        
        # Check if weekend
        if now_et.weekday() >= 5:  # Saturday = 5, Sunday = 6
            logger.info("Stock market closed: Weekend")
            return False
        
        # Check if within trading hours (9:30 AM - 4:00 PM ET)
        market_open = now_et.replace(hour=9, minute=30, second=0, microsecond=0)
        market_close = now_et.replace(hour=16, minute=0, second=0, microsecond=0)
        
        if market_open <= now_et <= market_close:
            return True
        else:
            logger.info(f"Stock market closed: Outside trading hours ({now_et.strftime('%H:%M')} ET)")
            return False
    
    @staticmethod
    def is_gold_market_open() -> bool:
        """
        Check if Gold (XAU/USD) market is open
        
        Gold trading hours (24/5):
        - Opens: Sunday 5:00 PM ET (Monday 00:00 London)
        - Closes: Friday 5:00 PM ET
        
        Main sessions:
        - London: 3:00 AM - 12:00 PM ET (8:00 AM - 5:00 PM London)
        - New York: 8:00 AM - 5:00 PM ET
        
        We'll focus on London + New York overlap: 8:00 AM - 12:00 PM ET
        """
        now_et = datetime.now(MarketHours.TIMEZONES['US'])
        weekday = now_et.weekday()  # Monday = 0, Sunday = 6
        
        # Check if weekend (Saturday or Sunday before 5 PM)
        if weekday == 5:  # Saturday
            logger.info("Gold market closed: Saturday")
            return False
        
        if weekday == 6:  # Sunday - opens at 5 PM ET
            if now_et.hour < 17:
                logger.info("Gold market closed: Sunday before 5 PM ET")
                return False
        
        # Check if Friday after 5 PM
        if weekday == 4 and now_et.hour >= 17:  # Friday
            logger.info("Gold market closed: Friday after 5 PM ET")
            return False
        
        # Now check if within main trading sessions
        # London session: 3:00 AM - 12:00 PM ET
        # New York session: 8:00 AM - 5:00 PM ET
        # We focus on overlap: 8:00 AM - 12:00 PM ET (most liquid)
        
        london_open = 3  # 3 AM ET
        ny_open = 8      # 8 AM ET
        overlap_close = 12  # 12 PM ET
        ny_close = 17    # 5 PM ET
        
        current_hour = now_et.hour
        
        # Primary window: London-NY overlap (8 AM - 12 PM ET)
        if ny_open <= current_hour < overlap_close:
            logger.info(f"Gold market open: London-NY overlap session ({now_et.strftime('%H:%M')} ET)")
            return True
        
        # Extended window: Full London session (3 AM - 12 PM ET)
        if london_open <= current_hour < overlap_close:
            logger.info(f"Gold market open: London session ({now_et.strftime('%H:%M')} ET)")
            return True
        
        # Extended window: Full NY session (8 AM - 5 PM ET)
        if ny_open <= current_hour < ny_close:
            logger.info(f"Gold market open: New York session ({now_et.strftime('%H:%M')} ET)")
            return True
        
        logger.info(f"Gold market closed: Outside main trading sessions ({now_et.strftime('%H:%M')} ET)")
        return False
    
    @staticmethod
    def is_crypto_market_open() -> bool:
        """
        Check if crypto market is active
        Crypto trades 24/7, but we focus on high-volume hours
        
        Best hours for Bitcoin:
        - 8:00 AM - 5:00 PM ET (US trading hours)
        - Generally Monday-Friday for institutional activity
        """
        now_et = datetime.now(MarketHours.TIMEZONES['US'])
        
        # Crypto is 24/7, but we filter for better liquidity
        # Skip weekends for lower volatility
        if now_et.weekday() >= 5:
            logger.info("Crypto analysis paused: Weekend (lower liquidity)")
            return False
        
        # Focus on US trading hours (8 AM - 8 PM ET) for institutional activity
        if 8 <= now_et.hour < 20:
            logger.info(f"Crypto market active: High-volume hours ({now_et.strftime('%H:%M')} ET)")
            return True
        
        logger.info(f"Crypto market quiet: Outside peak hours ({now_et.strftime('%H:%M')} ET)")
        return False
    
    @staticmethod
    def is_market_open(symbol: str) -> Dict[str, any]:
        """
        Check if market is open for a specific symbol
        
        Args:
            symbol: Trading symbol (e.g., 'AAPL', 'XAU/USD', 'BTC/USD')
            
        Returns:
            Dictionary with open status and reason
        """
        symbol_upper = symbol.upper()
        now_et = datetime.now(MarketHours.TIMEZONES['US'])
        
        result = {
            'symbol': symbol,
            'is_open': False,
            'reason': '',
            'current_time_et': now_et.strftime('%Y-%m-%d %H:%M:%S %Z'),
            'weekday': now_et.strftime('%A'),
            'session': None
        }
        
        # Gold / Precious metals
        if 'XAU' in symbol_upper or 'GOLD' in symbol_upper or 'XAG' in symbol_upper:
            result['market_type'] = 'Gold/Forex'
            result['is_open'] = MarketHours.is_gold_market_open()
            if result['is_open']:
                # Determine session label
                hour = now_et.hour
                if 8 <= hour < 12:
                    session = 'Overlap (London + New York)'
                elif 3 <= hour < 12:
                    session = 'London'
                elif 8 <= hour < 17:
                    session = 'New York'
                else:
                    session = 'Extended (24/5)'
                result['session'] = session
                result['reason'] = f'Gold market open ({session} session)'
            else:
                result['reason'] = 'Gold market closed (outside trading sessions or weekend)'
        
        # Crypto
        elif 'BTC' in symbol_upper or 'ETH' in symbol_upper or 'CRYPTO' in symbol_upper:
            result['market_type'] = 'Cryptocurrency'
            result['is_open'] = MarketHours.is_crypto_market_open()
            if result['is_open']:
                result['session'] = 'US Peak Hours'
                result['reason'] = 'Crypto market active (US peak hours)'
            else:
                result['reason'] = 'Crypto market quiet (weekend or off-hours)'
        
        # Stocks
        else:
            result['market_type'] = 'Stock'
            result['is_open'] = MarketHours.is_stock_market_open()
            if result['is_open']:
                result['session'] = 'New York (Regular Hours)'
                result['reason'] = 'Stock market open (NYSE/NASDAQ regular hours)'
            else:
                result['reason'] = 'Stock market closed (outside trading hours or weekend)'
        
        logger.info(f"{symbol}: {result['reason']}")
        return result
    
    @staticmethod
    def get_next_open_time(symbol: str) -> Optional[str]:
        """
        Get the next market open time for a symbol
        
        Args:
            symbol: Trading symbol
            
        Returns:
            String describing when market opens next
        """
        now_et = datetime.now(MarketHours.TIMEZONES['US'])
        weekday = now_et.weekday()
        
        symbol_upper = symbol.upper()
        
        # Gold
        if 'XAU' in symbol_upper or 'GOLD' in symbol_upper:
            if weekday == 5:  # Saturday
                return "Sunday 5:00 PM ET"
            elif weekday == 6 and now_et.hour < 17:  # Sunday before 5 PM
                return f"Today at 5:00 PM ET"
            elif weekday == 4 and now_et.hour >= 17:  # Friday after 5 PM
                return "Sunday 5:00 PM ET"
            else:
                return "Monday 3:00 AM ET (London session)"
        
        # Crypto
        elif 'BTC' in symbol_upper or 'ETH' in symbol_upper:
            if weekday >= 5:  # Weekend
                return "Monday 8:00 AM ET"
            elif now_et.hour >= 20 or now_et.hour < 8:
                return "Today at 8:00 AM ET" if now_et.hour < 8 else "Tomorrow at 8:00 AM ET"
        
        # Stocks
        else:
            if weekday >= 5:  # Weekend
                return "Monday 9:30 AM ET"
            elif now_et.hour < 9 or (now_et.hour == 9 and now_et.minute < 30):
                return "Today at 9:30 AM ET"
            elif now_et.hour >= 16:
                return "Tomorrow at 9:30 AM ET"
        
        return None
