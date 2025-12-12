"""
Strategy Worker CLI - Command Line Interface

Usage:
    # Live mode (continuous)
    python -m novax.workers.strategy_worker --symbol "XAU/USD" --live
    
    # Backtest mode (date range)
    python -m novax.workers.strategy_worker --symbol "XAU/USD" --backtest --from 2025-12-05 --to 2025-12-12
    
    # With custom config
    python -m novax.workers.strategy_worker --symbol "XAU/USD" --live --min-confluence 70
"""

import argparse
import logging
import sys
import time
from datetime import datetime

from novax.config.settings import DatabaseConfig
from novax.config.strategy_config import StrategyWorkerConfig
from novax.workers.strategy_worker import StrategyWorker

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(name)-30s | %(levelname)-8s | %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)


def main():
    """Main CLI entrypoint"""
    parser = argparse.ArgumentParser(
        description="NOVAX Strategy Worker - Generate trading signals from market data"
    )
    
    # Required arguments
    parser.add_argument(
        "--symbol",
        type=str,
        required=True,
        help="Symbol to analyze (e.g., 'XAU/USD')"
    )
    
    # Mode selection
    mode_group = parser.add_mutually_exclusive_group(required=True)
    mode_group.add_argument(
        "--live",
        action="store_true",
        help="Run in live mode (continuous cycles)"
    )
    mode_group.add_argument(
        "--backtest",
        action="store_true",
        help="Run in backtest mode (date range)"
    )
    
    # Backtest arguments
    parser.add_argument(
        "--from",
        dest="start_date",
        type=str,
        help="Backtest start date (YYYY-MM-DD)"
    )
    parser.add_argument(
        "--to",
        dest="end_date",
        type=str,
        help="Backtest end date (YYYY-MM-DD)"
    )
    
    # Configuration overrides
    parser.add_argument(
        "--min-ob-score",
        type=float,
        help="Minimum OB score (default: 60.0)"
    )
    parser.add_argument(
        "--min-confluence",
        type=float,
        help="Minimum confluence score (default: 65.0)"
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=300,
        help="Interval between cycles in seconds (live mode, default: 300)"
    )
    
    args = parser.parse_args()
    
    # Validate backtest args
    if args.backtest and (not args.start_date or not args.end_date):
        logger.error("❌ --from and --to dates required for backtest mode")
        sys.exit(1)
    
    # Initialize configurations
    try:
        db_config = DatabaseConfig.from_env()
        strategy_config = StrategyWorkerConfig.from_env()
        
        # Apply CLI overrides
        if args.min_ob_score:
            strategy_config.min_ob_score = args.min_ob_score
        if args.min_confluence:
            strategy_config.min_confluence_score = args.min_confluence
        
        # Validate config
        strategy_config.validate()
        
        logger.info("="*80)
        logger.info("🚀 NOVAX STRATEGY WORKER")
        logger.info("="*80)
        logger.info(f"Symbol: {args.symbol}")
        logger.info(f"Mode: {'LIVE' if args.live else 'BACKTEST'}")
        logger.info(f"Database: {db_config.host}:{db_config.port}/{db_config.database}")
        logger.info(f"Min OB Score: {strategy_config.min_ob_score}")
        logger.info(f"Min Confluence: {strategy_config.min_confluence_score}")
        logger.info(f"HTF: {strategy_config.htf_timeframe} | MTF: {strategy_config.mtf_timeframe} | LTF: {strategy_config.ltf_timeframe}")
        logger.info("="*80 + "\n")
        
        # Initialize worker
        worker = StrategyWorker(db_config, strategy_config)
        
        # Run based on mode
        if args.backtest:
            # Backtest mode
            logger.info(f"📅 Running backtest: {args.start_date} to {args.end_date}\n")
            results = worker.run_backtest(
                symbol=args.symbol,
                start_date=args.start_date,
                end_date=args.end_date
            )
            logger.info("\n" + "="*80)
            logger.info("📊 BACKTEST RESULTS")
            logger.info("="*80)
            logger.info(f"Cycles: {results['cycles']}")
            logger.info(f"Total OBs: {results['total_obs']}")
            logger.info(f"Total Signals: {results['total_signals']}")
            logger.info("="*80)
            
        else:
            # Live mode
            logger.info(f"🔄 Running live mode (interval: {args.interval}s)\n")
            logger.info("Press Ctrl+C to stop\n")
            
            cycle_count = 0
            try:
                while True:
                    cycle_count += 1
                    logger.info(f"\n{'#'*80}")
                    logger.info(f"CYCLE #{cycle_count} - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                    logger.info(f"{'#'*80}")
                    
                    results = worker.run_cycle(args.symbol, mode="live")
                    
                    logger.info(f"\n⏳ Waiting {args.interval}s until next cycle...\n")
                    time.sleep(args.interval)
                    
            except KeyboardInterrupt:
                logger.info("\n\n👋 Shutting down gracefully...")
                logger.info(f"Total cycles completed: {cycle_count}")
        
        logger.info("\n✅ Strategy Worker exited successfully\n")
        
    except Exception as e:
        logger.error(f"\n❌ Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
