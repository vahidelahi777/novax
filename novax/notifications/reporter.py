"""
Order Block Reporter
Generates and sends daily/weekly Order Block reports
"""

from datetime import datetime, time
from typing import List, Dict, Tuple
import logging

logger = logging.getLogger(__name__)


class OrderBlockReporter:
    """
    Generates Order Block zone reports
    """
    
    def __init__(self, notifier, data_feed):
        """
        Args:
            notifier: TelegramNotifier instance
            data_feed: TwelveDataFeed instance
        """
        self.notifier = notifier
        self.data_feed = data_feed
        self.last_daily_report = None
        self.last_weekly_report = None
    
    def detect_zones_simple(self, candles: list, lookback: int = 15) -> Tuple[List[Dict], List[Dict]]:
        """
        Simple swing-based zone detection
        
        Returns:
            (supply_zones, demand_zones)
        """
        
        supply_zones = []
        demand_zones = []
        
        if len(candles) < lookback * 2:
            return supply_zones, demand_zones
        
        # Find swing highs (supply)
        for i in range(lookback, len(candles) - lookback):
            high = candles[i]['high']
            
            is_swing = True
            for j in range(1, lookback + 1):
                if candles[i - j]['high'] >= high or candles[i + j]['high'] >= high:
                    is_swing = False
                    break
            
            if is_swing:
                zone_high = high
                zone_low = high * 0.999  # 0.1% buffer
                
                # Count touches
                touches = 0
                for k in range(i + 1, len(candles)):
                    if zone_low <= candles[k]['high'] <= zone_high:
                        touches += 1
                
                supply_zones.append({
                    'type': 'SUPPLY',
                    'high': zone_high,
                    'low': zone_low,
                    'mid': (zone_high + zone_low) / 2,
                    'touches': touches,
                    'timeframe': 'N/A'
                })
        
        # Find swing lows (demand)
        for i in range(lookback, len(candles) - lookback):
            low = candles[i]['low']
            
            is_swing = True
            for j in range(1, lookback + 1):
                if candles[i - j]['low'] <= low or candles[i + j]['low'] <= low:
                    is_swing = False
                    break
            
            if is_swing:
                zone_low = low
                zone_high = low * 1.001  # 0.1% buffer
                
                # Count touches
                touches = 0
                for k in range(i + 1, len(candles)):
                    if zone_low <= candles[k]['low'] <= zone_high:
                        touches += 1
                
                demand_zones.append({
                    'type': 'DEMAND',
                    'high': zone_high,
                    'low': zone_low,
                    'mid': (zone_high + zone_low) / 2,
                    'touches': touches,
                    'timeframe': 'N/A'
                })
        
        return supply_zones, demand_zones
    
    def filter_near_price(self, zones: List[Dict], current_price: float, max_distance_pct: float = 3.0) -> List[Dict]:
        """Filter zones near current price"""
        near_zones = []
        
        for zone in zones:
            distance_pct = abs((zone['mid'] - current_price) / current_price) * 100
            
            if distance_pct <= max_distance_pct:
                zone['distance_pct'] = distance_pct
                near_zones.append(zone)
        
        # Sort by distance
        near_zones.sort(key=lambda x: x['distance_pct'])
        
        return near_zones
    
    def should_send_daily_report(self) -> bool:
        """Check if daily report should be sent (every day at 00:30 UTC)"""
        now = datetime.utcnow()
        
        # Don't send if already sent today
        if self.last_daily_report and self.last_daily_report.date() == now.date():
            return False
        
        # Send at 00:30 UTC (start of day)
        target_time = time(0, 30)
        current_time = now.time()
        
        # Within 5 minutes of target time
        return (
            target_time <= current_time <= time(0, 35) and
            (self.last_daily_report is None or self.last_daily_report.date() != now.date())
        )
    
    def should_send_weekly_report(self) -> bool:
        """Check if weekly report should be sent (Monday at 01:00 UTC)"""
        now = datetime.utcnow()
        
        # Don't send if already sent this week
        if self.last_weekly_report:
            days_since = (now - self.last_weekly_report).days
            if days_since < 7:
                return False
        
        # Send on Monday at 01:00 UTC
        is_monday = now.weekday() == 0
        target_time = time(1, 0)
        current_time = now.time()
        
        return is_monday and target_time <= current_time <= time(1, 5)
    
    async def send_daily_report(self, symbol: str = "XAU/USD"):
        """Send daily Order Block report (15min timeframe)"""
        
        logger.info(f"📊 Generating daily Order Block report for {symbol} on 15min...")
        
        try:
            # Get 15min data (500 candles = ~5 days)
            candles_data = self.data_feed.get_historical_data(symbol, "15min", outputsize=500)
            
            if candles_data.empty:
                logger.error("No data for report")
                return
            
            # Convert to list of dicts
            candles = candles_data.to_dict('records')
            current_price = float(candles[-1]['close'])
            
            # Detect zones with 15min lookback (15 candles = 3.75 hours)
            supply, demand = self.detect_zones_simple(candles, lookback=15)
            
            # Tag with timeframe
            for zone in supply:
                zone['timeframe'] = '15min'
            for zone in demand:
                zone['timeframe'] = '15min'
            
            # Filter near price (within 3%)
            supply_near = self.filter_near_price(supply, current_price, max_distance_pct=3.0)
            demand_near = self.filter_near_price(demand, current_price, max_distance_pct=3.0)
            
            # Send report
            success = self.notifier.send_order_blocks_report(
                report_type="Daily",
                supply_zones=supply_near,
                demand_zones=demand_near,
                current_price=current_price,
                symbol=symbol
            )
            
            if success:
                self.last_daily_report = datetime.utcnow()
                logger.info(f"✅ Daily report sent (15min): {len(supply_near)} supply, {len(demand_near)} demand")
            else:
                logger.error("❌ Failed to send daily report")
                
        except Exception as e:
            logger.error(f"Error generating daily report: {e}")
    
    async def send_weekly_report(self, symbol: str = "XAU/USD"):
        """Send weekly Order Block report (15min timeframe with more data)"""
        
        logger.info(f"📊 Generating weekly Order Block report for {symbol} on 15min...")
        
        try:
            # Get 15min data (500 candles = ~5 days of history)
            candles_data = self.data_feed.get_historical_data(symbol, "15min", outputsize=500)
            
            if candles_data.empty:
                logger.error("No data for weekly report")
                return
            
            candles = candles_data.to_dict('records')
            current_price = float(candles[-1]['close'])
            
            # Detect zones with bigger lookback for weekly (20 candles = 5 hours)
            supply, demand = self.detect_zones_simple(candles, lookback=20)
            
            # Tag with timeframe
            for zone in supply:
                zone['timeframe'] = '15min'
            for zone in demand:
                zone['timeframe'] = '15min'
            
            # Filter near price (wider range for weekly: 5%)
            supply_near = self.filter_near_price(supply, current_price, max_distance_pct=5.0)
            demand_near = self.filter_near_price(demand, current_price, max_distance_pct=5.0)
            
            # Send report
            success = self.notifier.send_order_blocks_report(
                report_type="Weekly",
                supply_zones=supply_near,
                demand_zones=demand_near,
                current_price=current_price,
                symbol=symbol
            )
            
            if success:
                self.last_weekly_report = datetime.utcnow()
                logger.info(f"✅ Weekly report sent (15min): {len(supply_near)} supply, {len(demand_near)} demand")
            else:
                logger.error("❌ Failed to send weekly report")
                
        except Exception as e:
            logger.error(f"Error generating weekly report: {e}")
