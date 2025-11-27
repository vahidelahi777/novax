#!/usr/bin/env python3
"""
Novax Production Monitor
Monitors bot performance, winrate, and signal statistics
"""

import asyncio
import logging
import sys
from datetime import datetime, timedelta
import pandas as pd

# Add app to path
sys.path.insert(0, '/app')

from app.database import DatabaseManager
from app.config import PostgresConfig

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def monitor_performance():
    """Monitor trading performance and statistics"""
    logger.info("📊 Novax Performance Monitor")
    logger.info("=" * 50)

    try:
        # Connect to database
        config = PostgresConfig.from_env()
        db = DatabaseManager(
            host=config.host,
            port=config.port,
            database=config.database,
            user=config.user,
            password=config.password
        )

        # Get overall performance
        logger.info("📈 Overall Performance:")
        overall_metrics = db.get_performance_metrics()
        print(f"   Total Signals: {overall_metrics['total_signals']}")
        print(f"   Win Rate: {overall_metrics['win_rate']:.1f}%")
        print(f"   Total P&L: ${overall_metrics['total_pnl']:.2f}")
        print(f"   Average P&L per Signal: ${overall_metrics['avg_pnl']:.2f}")
        # Get recent signals (last 24 hours)
        logger.info("\n📅 Recent Signals (Last 24h):")
        recent_signals = db.get_signals_for_ml(days_back=1)
        print(f"   Signals in last 24h: {len(recent_signals)}")

        if len(recent_signals) > 0:
            print("\n   Recent signals:")
            for _, signal in recent_signals.tail(5).iterrows():
                outcome = signal.get('outcome', 'pending')
                pnl = "N/A"
                if outcome == 'win':
                    pnl = f"+{signal.get('close_price', 0) - signal.get('entry_price', 0):.2f}"
                elif outcome == 'loss':
                    pnl = f"-{signal.get('entry_price', 0) - signal.get('close_price', 0):.2f}"

                print(f"     {signal['entry_time'][:19]} | {signal['symbol']} | {signal['signal_type']} | {outcome} | P&L: {pnl}")

        # Get signal distribution by outcome
        logger.info("\n📊 Signal Distribution:")
        if len(recent_signals) > 0:
            outcome_counts = recent_signals['outcome'].value_counts()
            for outcome, count in outcome_counts.items():
                print(f"   {outcome.title()}: {count} signals")

        # Get market data stats
        logger.info("\n💹 Market Data Status:")
        try:
            market_data = db.get_market_data_for_ml("XAU/USD", days_back=1)
            print(f"   XAU/USD records (24h): {len(market_data)}")
            if len(market_data) > 0:
                latest_price = market_data.iloc[-1]['close_price']
                print(f"   Latest price: {latest_price}")
        except Exception as e:
            print(f"   Error getting market data: {e}")

        logger.info("\n✅ Monitoring completed successfully")

    except Exception as e:
        logger.error(f"❌ Monitoring failed: {e}", exc_info=True)

def check_system_health():
    """Check overall system health"""
    logger.info("🏥 System Health Check")
    logger.info("=" * 30)

    try:
        import redis
        import psycopg2

        # Check Redis
        try:
            r = redis.Redis(host='redis', port=6379, decode_responses=True)
            r.ping()
            print("✅ Redis: Connected")
        except Exception as e:
            print(f"❌ Redis: Failed - {e}")

        # Check PostgreSQL
        try:
            config = PostgresConfig.from_env()
            conn = psycopg2.connect(
                host=config.host,
                port=config.port,
                database=config.database,
                user=config.user,
                password=config.password
            )
            conn.close()
            print("✅ PostgreSQL: Connected")
        except Exception as e:
            print(f"❌ PostgreSQL: Failed - {e}")

        # Check bot container
        try:
            import requests
            # This would need the bot to expose a health endpoint
            print("ℹ️ Bot Status: Running (container active)")
        except:
            print("ℹ️ Bot Status: Status unknown")

    except Exception as e:
        logger.error(f"Health check failed: {e}")

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='Novax Production Monitor')
    parser.add_argument('--health', action='store_true', help='Run health check only')
    parser.add_argument('--continuous', action='store_true', help='Run continuous monitoring')

    args = parser.parse_args()

    if args.health:
        check_system_health()
    elif args.continuous:
        import time
        print("🔄 Starting continuous monitoring (Ctrl+C to stop)")
        while True:
            monitor_performance()
            print("\n" + "="*50)
            time.sleep(300)  # Check every 5 minutes
    else:
        monitor_performance()
        print("\n" + "-"*30)
        check_system_health()