from datetime import datetime, timedelta
from typing import Dict, Any
from app.signal_logger import SignalLogger
from app.market_data import MarketDataFetcher

class OutcomeMonitor:
    def __init__(self, signal_logger: SignalLogger, api_key: str, lookahead_minutes: int = 60):
        self.signal_logger = signal_logger
        self.market_data = MarketDataFetcher(api_key)
        self.lookahead_minutes = lookahead_minutes

    def check_outcomes(self):
        signals = self.signal_logger.get_all_signals_redis()
        now = datetime.utcnow()

        for idx, s in enumerate(signals):
            # 이미 outcome ثبت شده
            if s.get('outcome') is not None:
                continue

            entry_time = datetime.fromisoformat(s['entry_time'])
            if (now - entry_time) < timedelta(minutes=1):
                # سیگنال خیلی جدیده، فعلاً چک نکنیم
                continue

            symbol: str = s['symbol']
            entry_price: float = s['entry_price']
            stop_loss: float | None = s.get('stop_loss')
            target1: float | None = s.get('target1')
            target2: float | None = s.get('target2')
            side: str | None = s.get('signal_type')  # "LONG" یا "SHORT"

            df = self.market_data.get_time_series(
                symbol,
                interval="1min",
                outputsize=self.lookahead_minutes
            )
            if df is None or len(df) == 0:
                continue

            outcome: str | None = None
            close_time: str | None = None
            close_price: float | None = None
            reason: str | None = None

            # لیست تارگت‌ها (اگر TP2 هم باشه)
            targets = [t for t in (target1, target2) if t is not None]

            for i, row in df.iterrows():
                price = row["close"]
                t = str(row["datetime"] if "datetime" in row else row.name)

                if side == "LONG":
                    # اول چک SL
                    if stop_loss is not None and price <= stop_loss:
                        outcome = "loss"
                        close_time = t
                        close_price = price
                        reason = "stop loss hit"
                        break
                    # بعد چک هر کدوم از تارگت‌ها
                    if targets and any(price >= tgt for tgt in targets):
                        outcome = "win"
                        close_time = t
                        close_price = price
                        reason = "target hit"
                        break

                elif side == "SHORT":
                    # SHORT → برعکس لانگ
                    if stop_loss is not None and price >= stop_loss:
                        outcome = "loss"
                        close_time = t
                        close_price = price
                        reason = "stop loss hit"
                        break
                    if targets and any(price <= tgt for tgt in targets):
                        outcome = "win"
                        close_time = t
                        close_price = price
                        reason = "target hit"
                        break

            if outcome:
                duration = None
                if close_time:
                    duration = int(
                        (datetime.fromisoformat(close_time) - entry_time).total_seconds() // 60
                    )

                self.signal_logger.update_outcome(
                    idx,
                    outcome,
                    close_time,
                    close_price,
                    duration,
                    reason,
                )
