import time
from datetime import datetime, timedelta
from typing import List, Dict, Any
from app.signal_logger import SignalLogger
from app.market_data import MarketDataFetcher
from app.config import APIConfig

class OutcomeMonitor:
    def __init__(self, signal_logger: SignalLogger, api_key: str, lookahead_minutes: int = 60):
        self.signal_logger = signal_logger
        self.market_data = MarketDataFetcher(api_key)
        self.lookahead_minutes = lookahead_minutes

    def check_outcomes(self):
        signals = self.signal_logger.get_all_signals_redis()
        now = datetime.utcnow()
        for idx, s in enumerate(signals):
            if s.get('outcome') is not None:
                continue  # Already checked
            entry_time = datetime.fromisoformat(s['entry_time'])
            symbol = s['symbol']
            entry_price = s['entry_price']
            stop_loss = s.get('stop_loss')
            target1 = s.get('target1')
            target2 = s.get('target2')
            # Only check signals older than 1m
            if (now - entry_time) < timedelta(minutes=1):
                continue
            # Fetch 1m data since entry
            df = self.market_data.get_time_series(symbol, interval="1min", outputsize=self.lookahead_minutes)
            if df is None or len(df) == 0:
                continue
            # Find outcome
            outcome = None
            close_time = None
            close_price = None
            reason = None
            for i, row in df.iterrows():
                price = row['close']
                t = row['datetime'] if 'datetime' in row else row.name
                if target1 and price >= target1:
                    outcome = 'win'
                    close_time = str(t)
                    close_price = price
                    reason = 'target1 hit'
                    break
                if stop_loss and price <= stop_loss:
                    outcome = 'loss'
                    close_time = str(t)
                    close_price = price
                    reason = 'stop loss hit'
                    break
            if outcome:
                duration = int((datetime.fromisoformat(close_time) - entry_time).total_seconds() // 60) if close_time else None
                self.signal_logger.update_outcome(idx, outcome, close_time, close_price, duration, reason)
