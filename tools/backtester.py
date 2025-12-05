"""
Vectorized Backtesting Engine for Novax Trading Bot
"""
import asyncio
import logging
import pandas as pd
from datetime import datetime, timedelta
import os
import sys
from typing import Optional

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.market_data import MarketDataFetcher
from app.signal_generator import SignalGenerator
from app.config import APIConfig
from app.utils import calculate_pips

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class Backtester:
    """
    A vectorized backtester to evaluate trading strategies.
    """

    def __init__(self, strategy_manager, api_key: str, symbol: str, interval: str, start_date: str, end_date: str):
        self.signal_generator = SignalGenerator(strategy_manager)
        self.market_fetcher = MarketDataFetcher(api_key=api_key)
        self.symbol = symbol
        self.interval = interval
        self.start_date = start_date
        self.end_date = end_date
        self.historical_data = None

    async def prepare_data(self):
        """Fetch historical data for the backtest period."""
        logger.info(f"Fetching historical data for {self.symbol} from {self.start_date} to {self.end_date}...")
        # Note: TwelveData's free plan has limitations on historical data depth.
        # For a full year, a paid plan might be necessary. We'll fetch as much as possible.
        # A common outputsize limit is 5000, so we may need to make multiple calls if the API supports date ranges.
        # For simplicity here, we assume one large fetch is sufficient if the API allows it.
        self.historical_data = self.market_fetcher.get_time_series(
            symbol=self.symbol,
            interval=self.interval,
            outputsize=5000 # Maximize data points
        )

        if self.historical_data is None or self.historical_data.empty:
            logger.error("Failed to fetch historical data. Backtest cannot proceed.")
            return False
        
        # Ensure data is sorted by time
        self.historical_data.sort_values('timestamp', inplace=True)
        self.historical_data.reset_index(drop=True, inplace=True)
        logger.info(f"Successfully fetched {len(self.historical_data)} data points.")
        return True

    def run(self, tp_pips: float, sl_pips: float, predefined_signals: Optional[list] = None):
        """
        Run the backtest simulation using a more realistic, stateful approach.
        
        :param tp_pips: Take profit in pips.
        :param sl_pips: Stop loss in pips.
        :param predefined_signals: Optional list of signals to use instead of generating them.
        """
        if self.historical_data is None or self.historical_data.empty:
            logger.error("No historical data available. Run prepare_data() first.")
            return None

        logger.info(f"Running backtest with TP={tp_pips} pips, SL={sl_pips} pips...")

        # 1. Generate signals or use predefined ones
        if predefined_signals:
            all_signals = predefined_signals
            logger.info(f"Using {len(all_signals)} predefined signals for the test.")
        else:
            logger.info("Generating signals for the entire dataset...")
            all_signals = self.signal_generator.analyze_symbol(self.historical_data, self.symbol)
        
        if not all_signals:
            logger.warning("No signals were generated or provided for the backtest period.")
            return pd.DataFrame()

        signals_df = pd.DataFrame(all_signals)
        signals_df['timestamp'] = pd.to_datetime(signals_df['timestamp'])
        self.historical_data['timestamp'] = pd.to_datetime(self.historical_data['timestamp'])
        
        logger.info(f"Generated {len(signals_df)} signals. Simulating trades...")

        # 2. Simulate trades chronologically
        trades = []
        active_trade = None

        for i in range(len(self.historical_data)):
            current_candle = self.historical_data.iloc[i]
            current_time = current_candle['timestamp']
            
            # First, check if an active trade should be closed
            if active_trade:
                exit_condition_met = False
                pnl_pips = 0
                
                if active_trade['signal_type'] == 'BUY':
                    # Check for TP
                    if calculate_pips(active_trade['entry_price'], current_candle['high'], self.symbol) >= tp_pips:
                        active_trade['outcome'] = "TP"
                        active_trade['exit_price'] = active_trade['entry_price'] + (tp_pips / (10000 if 'JPY' not in self.symbol else 100))
                        exit_condition_met = True
                    # Check for SL
                    elif calculate_pips(active_trade['entry_price'], current_candle['low'], self.symbol) <= -sl_pips:
                        active_trade['outcome'] = "SL"
                        active_trade['exit_price'] = active_trade['entry_price'] - (sl_pips / (10000 if 'JPY' not in self.symbol else 100))
                        exit_condition_met = True

                elif active_trade['signal_type'] == 'SELL':
                    # Check for TP (pips are negative for profit in a sell)
                    if calculate_pips(active_trade['entry_price'], current_candle['low'], self.symbol) <= -tp_pips:
                        active_trade['outcome'] = "TP"
                        active_trade['exit_price'] = active_trade['entry_price'] - (tp_pips / (10000 if 'JPY' not in self.symbol else 100))
                        exit_condition_met = True
                    # Check for SL
                    elif calculate_pips(active_trade['entry_price'], current_candle['high'], self.symbol) >= sl_pips:
                        active_trade['outcome'] = "SL"
                        active_trade['exit_price'] = active_trade['entry_price'] + (sl_pips / (10000 if 'JPY' not in self.symbol else 100))
                        exit_condition_met = True
                
                if exit_condition_met:
                    active_trade['exit_time'] = current_time
                    active_trade['pnl_pips'] = calculate_pips(active_trade['entry_price'], active_trade['exit_price'], self.symbol)
                    trades.append(active_trade)
                    active_trade = None

            # If no trade is active, check if we can open a new one
            if not active_trade:
                # Is there a signal for the current candle's timestamp?
                todays_signals = signals_df[signals_df['timestamp'] == current_time]
                if not todays_signals.empty:
                    signal = todays_signals.iloc[0] # Take the first signal for this timestamp
                    active_trade = {
                        "entry_time": current_time,
                        "symbol": self.symbol,
                        "signal_type": signal['type'],
                        "entry_price": signal['price'],
                        "strategy": signal['strategy'],
                        "outcome": "N/A",
                        "exit_price": None,
                        "exit_time": None,
                        "pnl_pips": 0
                    }

        # If a trade is still active at the end of the data, close it at the last candle's close price
        if active_trade:
            last_candle = self.historical_data.iloc[-1]
            active_trade['exit_time'] = last_candle['timestamp']
            active_trade['exit_price'] = last_candle['close']
            active_trade['outcome'] = 'End of Data'
            active_trade['pnl_pips'] = calculate_pips(active_trade['entry_price'], active_trade['exit_price'], self.symbol)
            trades.append(active_trade)

        return pd.DataFrame(trades)

    @staticmethod
    def analyze_results(trades_df: pd.DataFrame, print_results=True):
        """
        Analyze the performance of the backtest and return a dictionary of results.
        Optionally prints a formatted report.
        """
        if trades_df is None or trades_df.empty:
            if print_results:
                logger.info("No trades to analyze.")
            return {
                "total_trades": 0,
                "win_rate": 0,
                "total_pnl_pips": 0,
                "average_win_pips": 0,
                "average_loss_pips": 0,
                "risk_reward_ratio": 0,
                "strategy_performance": {}
            }

        total_trades = len(trades_df)
        wins = trades_df[trades_df['outcome'] == 'TP']
        losses = trades_df[trades_df['outcome'] == 'SL']
        
        win_rate = (len(wins) / total_trades) * 100 if total_trades > 0 else 0
        total_pnl_pips = trades_df['pnl_pips'].sum()
        
        average_win_pips = wins['pnl_pips'].mean() if not wins.empty else 0
        average_loss_pips = losses['pnl_pips'].mean() if not losses.empty else 0
        
        risk_reward_ratio = abs(average_win_pips / average_loss_pips) if average_loss_pips != 0 else float('inf')

        # Strategy-specific breakdown
        strategy_performance = {}
        strategy_group = trades_df.groupby('strategy')
        for name, group in strategy_group:
            s_total = len(group)
            s_wins = len(group[group['outcome'] == 'TP'])
            s_win_rate = (s_wins / s_total) * 100 if s_total > 0 else 0
            s_pnl = group['pnl_pips'].sum()
            strategy_performance[name] = {
                "trades": s_total,
                "win_rate": f"{s_win_rate:.2f}%",
                "pnl_pips": f"{s_pnl:.2f}"
            }

        if print_results:
            print("\n--- Backtest Results ---")
            print(f"Period: {trades_df['entry_time'].min()} to {trades_df['exit_time'].max()}")
            print(f"Total Trades: {total_trades}")
            print(f"Win Rate: {win_rate:.2f}%")
            print(f"Total PnL (pips): {total_pnl_pips:.2f}")
            print(f"Average Win (pips): {average_win_pips:.2f}")
            print(f"Average Loss (pips): {average_loss_pips:.2f}")
            print(f"Risk/Reward Ratio: {risk_reward_ratio:.2f}:1")
            print("--- End of Results ---\n")

            print("--- Performance by Strategy ---")
            for name, perf in strategy_performance.items():
                print(f"- Strategy: {name}")
                print(f"  - Trades: {perf['trades']}")
                print(f"  - Win Rate: {perf['win_rate']}")
                print(f"  - PnL (pips): {perf['pnl_pips']}")
            print("--- End of Strategy Performance ---")

        return {
            "total_trades": total_trades,
            "win_rate": win_rate,
            "total_pnl_pips": total_pnl_pips,
            "average_win_pips": average_win_pips,
            "average_loss_pips": average_loss_pips,
            "risk_reward_ratio": risk_reward_ratio,
            "strategy_performance": strategy_performance
        }


async def main():
    """Main function to run the backtester."""
    # --- Configuration ---
    API_KEY = APIConfig.from_env().twelve_data_api_key
    SYMBOL = "XAU/USD"
    INTERVAL = "5min"
    # Use a smaller, more recent date range for faster testing and to respect API limits
    END_DATE = datetime.now().strftime("%Y-%m-%d")
    START_DATE = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d") # Last 30 days
    
    TAKE_PROFIT_PIPS = 50.0  # e.g., 50 pips for Gold
    STOP_LOSS_PIPS = 25.0   # e.g., 25 pips for Gold
    # --- End Configuration ---

    # Initialize StrategyManager and load strategies
    from app.strategies.strategy_manager import StrategyManager
    # Pass an empty dict to use default strategy configurations
    strategy_manager = StrategyManager({})

    backtester = Backtester(
        strategy_manager=strategy_manager,
        api_key=API_KEY,
        symbol=SYMBOL,
        interval=INTERVAL,
        start_date=START_DATE,
        end_date=END_DATE
    )
    
    if await backtester.prepare_data():
        # Run the simulation with specific TP/SL values
        trades_df = backtester.run(tp_pips=70, sl_pips=35)
        if trades_df is not None:
            Backtester.analyze_results(trades_df)

if __name__ == "__main__":
    # This allows running the backtester as a standalone script
    asyncio.run(main())
