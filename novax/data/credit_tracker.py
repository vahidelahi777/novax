"""
API Credit Tracker for Twelve Data
Tracks daily API usage and implements intelligent throttling
"""

import json
from datetime import datetime, date
from pathlib import Path
from typing import Dict, Optional
import logging

logger = logging.getLogger(__name__)


class APICreditsTracker:
    """
    Track and manage API credits for Twelve Data
    
    Free Plan Limits:
    - 800 API credits per day
    - WebSocket: FREE (unlimited)
    - REST API calls count against daily limit
    
    Credit Costs:
    - get_current_price: ~1 credit per call
    - get_historical_data: ~1-8 credits depending on outputsize
      - outputsize <= 100: 1 credit
      - outputsize <= 500: 4 credits
      - outputsize > 500: 8 credits
    """
    
    def __init__(self, daily_limit: int = 800, cache_file: Optional[str] = None):
        """
        Args:
            daily_limit: Daily API credit limit
            cache_file: Path to cache file for persistent tracking
        """
        self.daily_limit = daily_limit
        self.cache_file = cache_file or str(Path.home() / ".novax" / "api_credits.json")
        
        # Create cache directory
        Path(self.cache_file).parent.mkdir(parents=True, exist_ok=True)
        
        # Load existing data
        self.data = self._load_cache()
        
        # Reset if new day
        self._check_reset_daily()
        
    def _load_cache(self) -> Dict:
        """Load cache from file"""
        try:
            if Path(self.cache_file).exists():
                with open(self.cache_file, 'r') as f:
                    return json.load(f)
        except Exception as e:
            logger.warning(f"Could not load credit cache: {e}")
        
        return {
            "date": str(date.today()),
            "credits_used": 0,
            "calls": {
                "price": 0,
                "historical": 0,
                "websocket": 0
            }
        }
    
    def _save_cache(self):
        """Save cache to file"""
        try:
            with open(self.cache_file, 'w') as f:
                json.dump(self.data, f, indent=2)
        except Exception as e:
            logger.error(f"Could not save credit cache: {e}")
    
    def _check_reset_daily(self):
        """Reset counters if new day"""
        today = str(date.today())
        
        if self.data.get("date") != today:
            logger.info(f"📅 New day - resetting API credit counter (previous: {self.data.get('credits_used', 0)} credits)")
            self.data = {
                "date": today,
                "credits_used": 0,
                "calls": {
                    "price": 0,
                    "historical": 0,
                    "websocket": 0
                }
            }
            self._save_cache()
    
    def track_price_call(self, count: int = 1) -> bool:
        """
        Track get_current_price API call
        
        Args:
            count: Number of calls
            
        Returns:
            True if under limit, False if over limit
        """
        self._check_reset_daily()
        
        credits = count * 1  # 1 credit per price call
        self.data["credits_used"] += credits
        self.data["calls"]["price"] += count
        
        self._save_cache()
        
        if self.data["credits_used"] > self.daily_limit:
            logger.warning(f"⚠️ API credit limit exceeded: {self.data['credits_used']}/{self.daily_limit}")
            return False
        
        return True
    
    def track_historical_call(self, outputsize: int = 500) -> bool:
        """
        Track get_historical_data API call
        
        Args:
            outputsize: Number of candles requested
            
        Returns:
            True if under limit, False if over limit
        """
        self._check_reset_daily()
        
        # Calculate credits based on outputsize
        if outputsize <= 100:
            credits = 1
        elif outputsize <= 500:
            credits = 4
        else:
            credits = 8
        
        self.data["credits_used"] += credits
        self.data["calls"]["historical"] += 1
        
        self._save_cache()
        
        if self.data["credits_used"] > self.daily_limit:
            logger.warning(f"⚠️ API credit limit exceeded: {self.data['credits_used']}/{self.daily_limit}")
            return False
        
        return True
    
    def track_websocket(self):
        """Track WebSocket usage (FREE - no credits)"""
        self.data["calls"]["websocket"] += 1
        self._save_cache()
    
    def can_make_call(self, credits_needed: int = 1) -> bool:
        """
        Check if we can make an API call
        
        Args:
            credits_needed: Number of credits needed
            
        Returns:
            True if under limit, False otherwise
        """
        self._check_reset_daily()
        
        remaining = self.daily_limit - self.data["credits_used"]
        
        if remaining < credits_needed:
            logger.warning(f"⚠️ Insufficient API credits: {remaining} remaining, {credits_needed} needed")
            return False
        
        return True
    
    def get_usage_stats(self) -> Dict:
        """
        Get current usage statistics
        
        Returns:
            Dict with usage stats
        """
        self._check_reset_daily()
        
        return {
            "date": self.data["date"],
            "credits_used": self.data["credits_used"],
            "credits_remaining": self.daily_limit - self.data["credits_used"],
            "daily_limit": self.daily_limit,
            "usage_percent": (self.data["credits_used"] / self.daily_limit) * 100,
            "calls": self.data["calls"]
        }
    
    def log_usage(self):
        """Log current usage to logger"""
        stats = self.get_usage_stats()
        
        logger.info(
            f"📊 API Credits: {stats['credits_used']}/{stats['daily_limit']} "
            f"({stats['usage_percent']:.1f}%) | "
            f"Calls - Price: {stats['calls']['price']}, "
            f"Historical: {stats['calls']['historical']}, "
            f"WebSocket: {stats['calls']['websocket']}"
        )
    
    def get_remaining_credits(self) -> int:
        """Get remaining credits for today"""
        self._check_reset_daily()
        return self.daily_limit - self.data["credits_used"]
    
    def estimate_calls_remaining(self, credit_per_call: int = 1) -> int:
        """
        Estimate how many calls can still be made
        
        Args:
            credit_per_call: Credits per call
            
        Returns:
            Estimated number of calls remaining
        """
        remaining = self.get_remaining_credits()
        return remaining // credit_per_call if credit_per_call > 0 else 0
