from datetime import datetime, timedelta
from typing import Dict, Any, Optional
import asyncio
import pandas as pd
import json

from app.signal_logger import SignalLogger
from app.market_data import MarketDataFetcher
from app.database import DatabaseManager


class OutcomeMonitor:
    """
    Monitor signal outcomes. Uses stable signal ids (UUID) stored by SignalLogger.
    """

    def __init__(
        self, 
        signal_logger: SignalLogger, 
        api_key: str, 
        database: DatabaseManager = None, 
        lookahead_minutes: int = 60,
        market_data_provider = None
    ):
        self.signal_logger = signal_logger
        self.database = database
        self.lookahead_minutes = lookahead_minutes
        
        if market_data_provider:
            self.market_data = market_data_provider
        else:
            self.market_data = MarketDataFetcher(api_key)

    def check_outcomes(self):
        """Legacy synchronous checker used by daily jobs."""
        signals = self.signal_logger.get_all_signals_redis()
        now = datetime.utcnow()

        for s in signals:
            if s.get("outcome") is not None:
                continue
            entry_time = datetime.fromisoformat(s["entry_time"])
            if (now - entry_time) < timedelta(minutes=1):
                continue
            sid = s.get("signal_id")
            if sid:
                self._evaluate_signal(sid, s)

    def _evaluate_signal(self, signal_id: str, s: Dict[str, Any]):
        symbol: str = s["symbol"]
        entry_price: float = s["entry_price"]
        stop_loss: Optional[float] = s.get("stop_loss")
        target1: Optional[float] = s.get("target1")
        target2: Optional[float] = s.get("target2")
        side: Optional[str] = s.get("signal_type")

        df = self.market_data.get_time_series(symbol, interval="1min", outputsize=self.lookahead_minutes)
        if df is None or len(df) == 0:
            return

        outcome = None
        close_time = None
        close_price = None
        reason = None

        targets = [t for t in (target1, target2) if t is not None]

        # Only process rows newer than the last recorded event (to avoid duplicates)
        last_event_time = None
        events = s.get("events") or []
        if events:
            try:
                last_event_time = events[-1].get("close_time")
            except Exception:
                last_event_time = None

        # Helper to parse a row time into datetime for comparison
        def _row_time_to_dt(row):
            if "datetime" in row and row["datetime"] is not None:
                return pd.to_datetime(row["datetime"])
            try:
                return pd.to_datetime(row.name)
            except Exception:
                return None

        # If we have a last_event_time, only consider rows after that
        start_idx = 0
        if last_event_time:
            try:
                last_dt = pd.to_datetime(last_event_time)
            except Exception:
                last_dt = None
        else:
            last_dt = pd.to_datetime(s.get("entry_time")) if s.get("entry_time") else None

        for i, row in df.iterrows():
            row_dt = _row_time_to_dt(row)
            if last_dt is not None and row_dt is not None and row_dt <= last_dt:
                continue

            price = row["close"]
            t = str(row["datetime"] if "datetime" in row else row.name)

            hit = None
            if side == "LONG":
                if stop_loss is not None and price <= stop_loss:
                    hit = "SL"
                elif target2 is not None and price >= target2:
                    hit = "TP2"
                elif target1 is not None and price >= target1:
                    hit = "TP1"
            elif side == "SHORT":
                if stop_loss is not None and price >= stop_loss:
                    hit = "SL"
                elif target2 is not None and price <= target2:
                    hit = "TP2"
                elif target1 is not None and price <= target1:
                    hit = "TP1"

            if hit is not None:
                outcome = "win" if hit.startswith("TP") else "loss"
                close_time = t
                close_price = price
                reason = "target hit" if hit.startswith("TP") else "stop loss hit"

                # compute max/min price reached in this new window (for journaling)
                try:
                    # sub_df: rows from last_dt (exclusive) up to current row
                    if last_dt is not None:
                        mask = []
                        for idx2, r2 in df.iterrows():
                            rd = _row_time_to_dt(r2)
                            if rd is None:
                                mask.append(False)
                            else:
                                mask.append(rd > last_dt and rd <= row_dt)
                        sub = df[pd.Series(mask, index=df.index)]
                    else:
                        sub = df.loc[: row.name]

                    if side == "LONG":
                        max_price = float(sub["close"].max()) if not sub.empty else float(price)
                        max_reached_pct = round(((max_price - entry_price) / entry_price) * 100, 2) if entry_price else None
                    else:
                        min_price = float(sub["close"].min()) if not sub.empty else float(price)
                        max_reached_pct = round(((entry_price - min_price) / entry_price) * 100, 2) if entry_price else None
                except Exception:
                    max_reached_pct = None

                # include which target was hit
                hit_target = hit

                # Append event via SignalLogger (will respect outcome policy but always record event)
                self.signal_logger.update_outcome(
                    signal_id,
                    outcome,
                    close_time,
                    close_price,
                    (
                        int((pd.to_datetime(close_time) - pd.to_datetime(s.get("entry_time"))).total_seconds() // 60)
                        if s.get("entry_time")
                        else None
                    ),
                    reason,
                    hit_target=hit_target,
                    max_reached_pct=max_reached_pct,
                )

                # Save outcome to PostgreSQL database
                if self.database:
                    self.database.update_signal_outcome(
                        signal_id,
                        outcome,
                        close_time,
                        close_price,
                        (
                            int((pd.to_datetime(close_time) - pd.to_datetime(s.get("entry_time"))).total_seconds() // 60)
                            if s.get("entry_time")
                            else None
                        ),
                        reason,
                        hit_target,
                        max_reached_pct,
                    )

                # do not break — continue monitoring to capture subsequent events

        # events already appended during iteration; top-level outcome handled in update_outcome
        return

    async def monitor_signal_by_id(
        self, signal_id: str, telegram_notifier=None, max_wait_minutes: int = 240, poll_interval: int = 60
    ):
        """
        Asynchronously monitor a single signal stored in Redis by its stable id.
        """
        start = datetime.utcnow()
        timeout = timedelta(minutes=max_wait_minutes)

        lock_key = f"monitor:signal:{signal_id}"
        lock_acquired = False
        try:
            try:
                r = getattr(self.signal_logger, "redis", None)
                if r is not None:
                    lock_acquired = bool(r.set(lock_key, "1", nx=True, ex=60 * 60 * 6))
                else:
                    lock_acquired = True
            except Exception:
                lock_acquired = True

            if not lock_acquired:
                return

            while True:
                s = self.signal_logger.get_signal(signal_id)
                if s is None:
                    return
                if s.get("outcome") is not None:
                    return

                self._evaluate_signal(signal_id, s)

                s2 = self.signal_logger.get_signal(signal_id)
                if s2 is None:
                    return

                # If outcome has been set and we haven't notified yet, send a one-time notification
                notified = False
                try:
                    if s2.get("outcome") is not None and telegram_notifier is not None and not s2.get("notified"):
                        last_event = (s2.get("events") or [])[-1] if s2.get("events") else None
                        reason = last_event.get("reason") if last_event else None
                        msg = f"Signal outcome for {s2['symbol']}: {s2.get('outcome').upper()} — {reason}"
                        try:
                            await telegram_notifier.send_message(msg)
                            # mark as notified to avoid duplicate notifications
                            try:
                                sigtmp = self.signal_logger.get_signal(signal_id)
                                if sigtmp is not None:
                                    sigtmp["notified"] = True
                                    self.signal_logger.redis.set(f"signal:{signal_id}", json.dumps(sigtmp))
                            except Exception:
                                pass
                            notified = True
                        except Exception:
                            notified = False
                except Exception:
                    notified = False

                # Continue monitoring even after an outcome is recorded so we capture subsequent events (e.g., TP1 then TP2)

                if datetime.utcnow() - start > timeout:
                    return

                await asyncio.sleep(poll_interval)

        finally:
            try:
                if lock_acquired:
                    r = getattr(self.signal_logger, "redis", None)
                    if r is not None:
                        try:
                            r.delete(lock_key)
                        except Exception:
                            pass
            except Exception:
                pass
