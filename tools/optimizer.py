"""
TP/SL Optimizer for Novax Trading Bot
"""
import asyncio
import logging
import pandas as pd
from datetime import datetime, timedelta
import os
import sys
import itertools

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.backtester import Backtester
from app.strategies.strategy_manager import StrategyManager
from app.config import config

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

async def run_optimization():
    """
    Runs the backtester with different TP/SL combinations to find the optimal set.
    """
    strategy_manager = StrategyManager(config.strategies)

    # --- Optimization Parameters ---
    # Define the ranges for TP and SL to test (in pips)
    tp_range = range(20, 101, 10)  # From 20 to 100, in steps of 10
    sl_range = range(10, 51, 5)   # From 10 to 50, in steps of 5
    # -----------------------------

    # Define backtest period
    symbol = "XAU/USD"
    interval = "5min"
    end_date = datetime.now()
    start_date = end_date - timedelta(days=30)
    start_date_str = start_date.strftime('%Y-%m-%d')
    end_date_str = end_date.strftime('%Y-%m-%d')

    backtester = Backtester(
        strategy_manager=strategy_manager,
        api_key=config.apis.twelve_data_api_key,
        symbol=symbol,
        interval=interval,
        start_date=start_date_str,
        end_date=end_date_str
    )

    logger.info("Preparing data for optimization...")
    if not await backtester.prepare_data():
        logger.error("Could not prepare data. Aborting optimization.")
        return

    results = []
    param_combinations = list(itertools.product(tp_range, sl_range))
    total_runs = len(param_combinations)
    logger.info(f"Starting optimization for {total_runs} TP/SL combinations...")

    for i, (tp, sl) in enumerate(param_combinations):
        # We don't want SL to be greater than or equal to TP
        if sl >= tp:
            continue

        logger.info(f"Running backtest [{i+1}/{total_runs}]: TP={tp}, SL={sl}")
        
        # Run the backtest
        trades_df = backtester.run(tp_pips=tp, sl_pips=sl)
        
        # Analyze the results without printing them
        if trades_df is not None and not trades_df.empty:
            run_results = Backtester.analyze_results(trades_df, print_results=False)
            run_results['tp'] = tp
            run_results['sl'] = sl
            results.append(run_results)
        else:
            logger.warning(f"No trades generated for TP={tp}, SL={sl}. Skipping.")

    if not results:
        logger.error("Optimization finished, but no valid results were found.")
        return

    # Find the best result based on total PnL
    best_result = max(results, key=lambda x: x['total_pnl_pips'])

    print("\n--- Optimization Complete ---")
    print("\nBest Parameters Found:")
    print(f"  Take Profit: {best_result['tp']} pips")
    print(f"  Stop Loss: {best_result['sl']} pips")
    
    print("\nPerformance with Best Parameters:")
    print(f"  Total PnL: {best_result['total_pnl_pips']:.2f} pips")
    print(f"  Win Rate: {best_result['win_rate']:.2f}%")
    print(f"  Total Trades: {best_result['total_trades']}")
    print(f"  Risk/Reward Ratio: {best_result['risk_reward_ratio']:.2f}:1")
    print("---------------------------\n")

if __name__ == "__main__":
    asyncio.run(run_optimization())
