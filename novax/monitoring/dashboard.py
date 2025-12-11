"""
Production Monitoring Dashboard
Real-time system health and performance monitoring
"""

import asyncio
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass
import logging

from novax.config.settings import SystemConfig
from novax.storage.database import DatabaseManager
from novax.data.cache import CacheManager
from novax.data.feed import TwelveDataFeed

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class SystemHealth:
    """System health status"""
    timestamp: datetime
    database_ok: bool
    cache_ok: bool
    datafeed_ok: bool
    active_trades: int
    signals_today: int
    error_count: int
    uptime_seconds: int


@dataclass
class PerformanceMetrics:
    """Trading performance metrics"""
    period: str  # 'daily', 'weekly', 'monthly'
    total_trades: int
    winning_trades: int
    losing_trades: int
    total_pnl: float
    win_rate: float
    profit_factor: float
    avg_win: float
    avg_loss: float
    max_drawdown: float
    sharpe_ratio: float


@dataclass
class SignalAnalytics:
    """Signal generation analytics"""
    total_signals: int
    by_symbol: Dict[str, int]
    by_side: Dict[str, int]
    avg_confidence: float
    avg_risk_reward: float
    signals_taken: int
    signals_rejected: int


class MonitoringDashboard:
    """
    Real-time monitoring dashboard
    
    Features:
    - System health monitoring
    - Performance metrics
    - Signal analytics
    - Trade tracking
    - Error tracking
    """
    
    def __init__(
        self,
        database: DatabaseManager,
        cache: CacheManager,
        data_feed: Optional[TwelveDataFeed] = None
    ):
        """
        Args:
            database: Database manager
            cache: Cache manager
            data_feed: Optional data feed
        """
        self.database = database
        self.cache = cache
        self.data_feed = data_feed
        
        self.start_time = datetime.utcnow()
        
    # ===== SYSTEM HEALTH =====
    
    def get_system_health(self) -> SystemHealth:
        """
        Get current system health status
        
        Returns:
            SystemHealth object
        """
        # Check database
        db_ok = self._check_database()
        
        # Check cache
        cache_ok = self._check_cache()
        
        # Check data feed
        datafeed_ok = self._check_datafeed()
        
        # Get counts
        active_trades = self._count_active_trades()
        signals_today = self._count_signals_today()
        error_count = self._count_errors_today()
        
        # Calculate uptime
        uptime = (datetime.utcnow() - self.start_time).total_seconds()
        
        return SystemHealth(
            timestamp=datetime.utcnow(),
            database_ok=db_ok,
            cache_ok=cache_ok,
            datafeed_ok=datafeed_ok,
            active_trades=active_trades,
            signals_today=signals_today,
            error_count=error_count,
            uptime_seconds=int(uptime)
        )
    
    def _check_database(self) -> bool:
        """Check database connection"""
        try:
            # Try a simple query
            result = self.database.conn.execute("SELECT 1").fetchone()
            return result is not None
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return False
    
    def _check_cache(self) -> bool:
        """Check cache connection"""
        try:
            # Try a ping
            return self.cache.redis.ping()
        except Exception as e:
            logger.error(f"Cache health check failed: {e}")
            return False
    
    def _check_datafeed(self) -> bool:
        """Check data feed connection"""
        if not self.data_feed:
            return True  # Not configured
        
        if self.data_feed.use_websocket:
            return self.data_feed.is_connected
        else:
            # REST API always "connected"
            return True
    
    def _count_active_trades(self) -> int:
        """Count active trades"""
        try:
            trades = self.database.get_active_trades()
            return len(trades)
        except Exception as e:
            logger.error(f"Error counting active trades: {e}")
            return 0
    
    def _count_signals_today(self) -> int:
        """Count signals generated today"""
        try:
            query = """
                SELECT COUNT(*) as count
                FROM signals
                WHERE DATE(timestamp) = DATE('now')
            """
            result = self.database.conn.execute(query).fetchone()
            return result['count'] if result else 0
        except Exception as e:
            logger.error(f"Error counting signals: {e}")
            return 0
    
    def _count_errors_today(self) -> int:
        """Count errors today"""
        try:
            query = """
                SELECT COUNT(*) as count
                FROM system_logs
                WHERE level = 'ERROR'
                AND DATE(timestamp) = DATE('now')
            """
            result = self.database.conn.execute(query).fetchone()
            return result['count'] if result else 0
        except Exception as e:
            logger.error(f"Error counting errors: {e}")
            return 0
    
    # ===== PERFORMANCE METRICS =====
    
    def get_performance_metrics(self, period: str = 'daily') -> PerformanceMetrics:
        """
        Calculate performance metrics for a period
        
        Args:
            period: 'daily', 'weekly', 'monthly'
            
        Returns:
            PerformanceMetrics object
        """
        # Determine date range
        if period == 'daily':
            start_date = datetime.utcnow().date()
        elif period == 'weekly':
            start_date = datetime.utcnow().date() - timedelta(days=7)
        elif period == 'monthly':
            start_date = datetime.utcnow().date() - timedelta(days=30)
        else:
            raise ValueError(f"Invalid period: {period}")
        
        # Get trades from database
        trades = self._get_trades_since(start_date)
        
        if not trades:
            return PerformanceMetrics(
                period=period,
                total_trades=0,
                winning_trades=0,
                losing_trades=0,
                total_pnl=0.0,
                win_rate=0.0,
                profit_factor=0.0,
                avg_win=0.0,
                avg_loss=0.0,
                max_drawdown=0.0,
                sharpe_ratio=0.0
            )
        
        # Calculate metrics
        total_trades = len(trades)
        winning_trades = sum(1 for t in trades if t['pnl'] > 0)
        losing_trades = sum(1 for t in trades if t['pnl'] < 0)
        
        total_pnl = sum(t['pnl'] for t in trades)
        
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0.0
        
        # Profit factor
        gross_profit = sum(t['pnl'] for t in trades if t['pnl'] > 0)
        gross_loss = abs(sum(t['pnl'] for t in trades if t['pnl'] < 0))
        profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else 0.0
        
        # Average win/loss
        avg_win = (gross_profit / winning_trades) if winning_trades > 0 else 0.0
        avg_loss = (gross_loss / losing_trades) if losing_trades > 0 else 0.0
        
        # Max drawdown
        max_dd = self._calculate_max_drawdown(trades)
        
        # Sharpe ratio (simplified)
        sharpe = self._calculate_sharpe_ratio(trades)
        
        return PerformanceMetrics(
            period=period,
            total_trades=total_trades,
            winning_trades=winning_trades,
            losing_trades=losing_trades,
            total_pnl=total_pnl,
            win_rate=win_rate,
            profit_factor=profit_factor,
            avg_win=avg_win,
            avg_loss=avg_loss,
            max_drawdown=max_dd,
            sharpe_ratio=sharpe
        )
    
    def _get_trades_since(self, start_date) -> List[Dict]:
        """Get all trades since a date"""
        try:
            query = """
                SELECT *
                FROM trades
                WHERE DATE(exit_time) >= ?
                AND status = 'CLOSED'
                ORDER BY exit_time
            """
            result = self.database.conn.execute(query, (start_date,)).fetchall()
            return [dict(row) for row in result]
        except Exception as e:
            logger.error(f"Error fetching trades: {e}")
            return []
    
    def _calculate_max_drawdown(self, trades: List[Dict]) -> float:
        """Calculate maximum drawdown"""
        if not trades:
            return 0.0
        
        # Build equity curve
        equity = 0.0
        peak = 0.0
        max_dd = 0.0
        
        for trade in trades:
            equity += trade['pnl']
            peak = max(peak, equity)
            drawdown = peak - equity
            max_dd = max(max_dd, drawdown)
        
        return max_dd
    
    def _calculate_sharpe_ratio(self, trades: List[Dict]) -> float:
        """Calculate Sharpe ratio (simplified)"""
        if not trades or len(trades) < 2:
            return 0.0
        
        # Calculate returns
        returns = [t['pnl'] for t in trades]
        
        # Mean and std
        mean_return = sum(returns) / len(returns)
        variance = sum((r - mean_return) ** 2 for r in returns) / len(returns)
        std_return = variance ** 0.5
        
        # Sharpe (assuming risk-free rate = 0)
        if std_return == 0:
            return 0.0
        
        return mean_return / std_return
    
    # ===== SIGNAL ANALYTICS =====
    
    def get_signal_analytics(self, period: str = 'daily') -> SignalAnalytics:
        """
        Get signal generation analytics
        
        Args:
            period: 'daily', 'weekly', 'monthly'
            
        Returns:
            SignalAnalytics object
        """
        # Determine date range
        if period == 'daily':
            start_date = datetime.utcnow().date()
        elif period == 'weekly':
            start_date = datetime.utcnow().date() - timedelta(days=7)
        elif period == 'monthly':
            start_date = datetime.utcnow().date() - timedelta(days=30)
        else:
            raise ValueError(f"Invalid period: {period}")
        
        # Get signals from database
        signals = self._get_signals_since(start_date)
        
        if not signals:
            return SignalAnalytics(
                total_signals=0,
                by_symbol={},
                by_side={},
                avg_confidence=0.0,
                avg_risk_reward=0.0,
                signals_taken=0,
                signals_rejected=0
            )
        
        total = len(signals)
        
        # Group by symbol
        by_symbol = {}
        for sig in signals:
            sym = sig['symbol']
            by_symbol[sym] = by_symbol.get(sym, 0) + 1
        
        # Group by side
        by_side = {}
        for sig in signals:
            side = sig['side']
            by_side[side] = by_side.get(side, 0) + 1
        
        # Average confidence
        avg_conf = sum(s['confidence_score'] for s in signals) / total
        
        # Average R:R
        avg_rr = sum(s['risk_reward_ratio'] for s in signals) / total
        
        # Taken vs rejected (need to check trades table)
        taken = self._count_signals_taken(signals)
        rejected = total - taken
        
        return SignalAnalytics(
            total_signals=total,
            by_symbol=by_symbol,
            by_side=by_side,
            avg_confidence=avg_conf,
            avg_risk_reward=avg_rr,
            signals_taken=taken,
            signals_rejected=rejected
        )
    
    def _get_signals_since(self, start_date) -> List[Dict]:
        """Get all signals since a date"""
        try:
            query = """
                SELECT *
                FROM signals
                WHERE DATE(timestamp) >= ?
                ORDER BY timestamp
            """
            result = self.database.conn.execute(query, (start_date,)).fetchall()
            return [dict(row) for row in result]
        except Exception as e:
            logger.error(f"Error fetching signals: {e}")
            return []
    
    def _count_signals_taken(self, signals: List[Dict]) -> int:
        """Count how many signals were executed as trades"""
        if not signals:
            return 0
        
        try:
            signal_ids = [s['signal_id'] for s in signals]
            placeholders = ','.join('?' * len(signal_ids))
            
            query = f"""
                SELECT COUNT(DISTINCT signal_id) as count
                FROM trades
                WHERE signal_id IN ({placeholders})
            """
            
            result = self.database.conn.execute(query, signal_ids).fetchone()
            return result['count'] if result else 0
            
        except Exception as e:
            logger.error(f"Error counting taken signals: {e}")
            return 0
    
    # ===== DISPLAY =====
    
    def print_dashboard(self):
        """Print dashboard to console"""
        print("\n" + "=" * 80)
        print("📊 NOVAX V2 MONITORING DASHBOARD")
        print("=" * 80)
        
        # System health
        health = self.get_system_health()
        print("\n🏥 SYSTEM HEALTH")
        print(f"  Database:     {'✅ OK' if health.database_ok else '❌ ERROR'}")
        print(f"  Cache:        {'✅ OK' if health.cache_ok else '❌ ERROR'}")
        print(f"  Data Feed:    {'✅ OK' if health.datafeed_ok else '❌ ERROR'}")
        print(f"  Active Trades: {health.active_trades}")
        print(f"  Signals Today: {health.signals_today}")
        print(f"  Errors Today:  {health.error_count}")
        print(f"  Uptime:        {health.uptime_seconds // 3600}h {(health.uptime_seconds % 3600) // 60}m")
        
        # Daily performance
        perf = self.get_performance_metrics('daily')
        print("\n📈 DAILY PERFORMANCE")
        print(f"  Total Trades:   {perf.total_trades}")
        print(f"  Win Rate:       {perf.win_rate:.1f}%")
        print(f"  Total P&L:      {perf.total_pnl:+.2f}")
        print(f"  Profit Factor:  {perf.profit_factor:.2f}")
        print(f"  Avg Win:        {perf.avg_win:.2f}")
        print(f"  Avg Loss:       {perf.avg_loss:.2f}")
        print(f"  Max Drawdown:   {perf.max_drawdown:.2f}")
        
        # Signal analytics
        analytics = self.get_signal_analytics('daily')
        print("\n🎯 SIGNAL ANALYTICS (Today)")
        print(f"  Total Signals:  {analytics.total_signals}")
        print(f"  Signals Taken:  {analytics.signals_taken}")
        print(f"  Avg Confidence: {analytics.avg_confidence:.1f}%")
        print(f"  Avg R:R:        {analytics.avg_risk_reward:.2f}")
        
        if analytics.by_symbol:
            print(f"  By Symbol:")
            for sym, count in analytics.by_symbol.items():
                print(f"    {sym}: {count}")
        
        if analytics.by_side:
            print(f"  By Side:")
            for side, count in analytics.by_side.items():
                print(f"    {side}: {count}")
        
        print("\n" + "=" * 80 + "\n")
    
    async def watch(self, interval: int = 60):
        """
        Continuous monitoring
        
        Args:
            interval: Update interval in seconds
        """
        logger.info(f"👀 Starting dashboard watch (update every {interval}s)")
        
        while True:
            try:
                self.print_dashboard()
                await asyncio.sleep(interval)
            except KeyboardInterrupt:
                logger.info("Dashboard watch stopped")
                break
            except Exception as e:
                logger.error(f"Dashboard error: {e}")
                await asyncio.sleep(interval)


async def main():
    """Standalone dashboard"""
    from novax.config.settings import get_config
    
    config = get_config()
    
    # Initialize components
    database = DatabaseManager(config.database)
    cache = CacheManager(config.redis)
    
    # Create dashboard
    dashboard = MonitoringDashboard(database, cache)
    
    # Watch mode
    await dashboard.watch(interval=30)


if __name__ == "__main__":
    asyncio.run(main())
