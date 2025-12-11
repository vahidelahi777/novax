"""
Main entry point for Novax trading system

Usage:
    python -m novax [command] [options]

Commands:
    run         Run production trading system (default)
    monitor     Run monitoring dashboard
    backtest    Run backtesting engine
    optimize    Run parameter optimization
    
Examples:
    python -m novax                    # Run production
    python -m novax monitor            # Show dashboard
    python -m novax backtest --days 30 # Backtest 30 days
"""

import sys
import argparse
import asyncio
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def run_production():
    """Run production trading system"""
    from novax.monitoring.runner import ProductionRunner
    from novax.config.settings import get_config
    
    config = get_config()
    runner = ProductionRunner(config)
    
    try:
        asyncio.run(runner.start())
    except KeyboardInterrupt:
        print("\n🛑 Shutdown requested")
        asyncio.run(runner.stop())


def run_monitor():
    """Run monitoring dashboard"""
    from novax.monitoring.dashboard import MonitoringDashboard, main
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Monitor stopped")


def run_backtest(args):
    """Run backtesting engine"""
    from novax.backtest.engine import Backtester
    from novax.config.settings import get_config
    
    config = get_config()
    
    print(f"🔬 Running backtest...")
    print(f"   Start: {args.start_date}")
    print(f"   End: {args.end_date}")
    print(f"   Symbols: {args.symbols or 'All configured'}")
    
    # TODO: Implement backtest runner
    print("⚠️  Backtest implementation pending")


def run_optimize(args):
    """Run parameter optimization"""
    print("🔧 Running parameter optimization...")
    
    # TODO: Implement optimizer
    print("⚠️  Optimizer implementation pending")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Novax - Smart Money Concepts Trading System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m novax                      # Run production
  python -m novax monitor              # Show dashboard
  python -m novax backtest --days 30   # Backtest 30 days
  python -m novax optimize             # Optimize parameters
        """
    )
    
    parser.add_argument(
        'command',
        nargs='?',
        default='run',
        choices=['run', 'monitor', 'backtest', 'optimize'],
        help='Command to execute'
    )
    
    # Backtest options
    parser.add_argument('--start-date', help='Backtest start date (YYYY-MM-DD)')
    parser.add_argument('--end-date', help='Backtest end date (YYYY-MM-DD)')
    parser.add_argument('--days', type=int, help='Number of days to backtest')
    parser.add_argument('--symbols', help='Symbols to backtest (comma-separated)')
    
    # Optimize options
    parser.add_argument('--strategy', help='Strategy to optimize')
    parser.add_argument('--param', action='append', help='Parameter to optimize')
    
    args = parser.parse_args()
    
    # Route to appropriate command
    if args.command == 'run':
        run_production()
    elif args.command == 'monitor':
        run_monitor()
    elif args.command == 'backtest':
        run_backtest(args)
    elif args.command == 'optimize':
        run_optimize(args)
    else:
        parser.print_help()


if __name__ == '__main__':
    main()
