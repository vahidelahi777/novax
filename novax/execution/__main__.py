"""
Paper Trader CLI - Command Line Interface

Usage:
    # Start paper trader (monitors signals and executes paper trades)
    python -m novax.execution.paper_trader --interval 60
    
    # With custom balance
    python -m novax.execution.paper_trader --balance 50000 --risk 2.0
"""

import argparse
import logging
import sys
import time
from datetime import datetime

from novax.config.settings import DatabaseConfig
from novax.config.strategy_config import StrategyWorkerConfig
from novax.execution.paper_trader import PaperTrader

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(name)-30s | %(levelname)-8s | %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)


def main():
    """Main CLI entrypoint for Paper Trader"""
    parser = argparse.ArgumentParser(
        description="NOVAX Paper Trader - Simulate trade execution from signals"
    )
    
    parser.add_argument(
        "--interval",
        type=int,
        default=60,
        help="Interval between cycles in seconds (default: 60)"
    )
    parser.add_argument(
        "--balance",
        type=float,
        help="Starting balance (default: from config)"
    )
    parser.add_argument(
        "--risk",
        type=float,
        help="Risk per trade percent (default: from config)"
    )
    
    args = parser.parse_args()
    
    # Initialize configurations
    try:
        db_config = DatabaseConfig.from_env()
        strategy_config = StrategyWorkerConfig.from_env()
        
        # Apply CLI overrides
        if args.balance:
            strategy_config.paper_initial_balance = args.balance
        if args.risk:
            strategy_config.paper_risk_per_trade_percent = args.risk
        
        logger.info("="*80)
        logger.info("📈 NOVAX PAPER TRADER")
        logger.info("="*80)
        logger.info(f"Database: {db_config.host}:{db_config.port}/{db_config.database}")
        logger.info(f"Starting Balance: ${strategy_config.paper_initial_balance:.2f}")
        logger.info(f"Risk Per Trade: {strategy_config.paper_risk_per_trade_percent}%")
        logger.info(f"Max Concurrent Trades: {strategy_config.paper_max_concurrent_trades}")
        logger.info(f"Cycle Interval: {args.interval}s")
        logger.info("="*80 + "\n")
        
        # Initialize paper trader
        trader = PaperTrader(db_config, strategy_config)
        
        logger.info("🔄 Starting paper trader...\n")
        logger.info("Press Ctrl+C to stop\n")
        
        cycle_count = 0
        try:
            while True:
                cycle_count += 1
                logger.info(f"\n{'#'*80}")
                logger.info(f"CYCLE #{cycle_count} - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                logger.info(f"{'#'*80}")
                
                results = trader.run_cycle()
                
                logger.info(f"\n⏳ Waiting {args.interval}s until next cycle...\n")
                time.sleep(args.interval)
                
        except KeyboardInterrupt:
            logger.info("\n\n👋 Shutting down gracefully...")
            logger.info(f"Total cycles completed: {cycle_count}")
            logger.info(f"Final Balance: ${trader.balance:.2f}")
            logger.info(f"Final Equity: ${trader.equity:.2f}")
        
        logger.info("\n✅ Paper Trader exited successfully\n")
        
    except Exception as e:
        logger.error(f"\n❌ Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
