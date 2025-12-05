import sqlite3
import redis
import json
import uuid
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List

from app.utils import json_safe

logger = logging.getLogger(__name__)

DB_PATH = "signals.db"
REDIS_LIST = "signals:list"


class SignalLogger:
    """
    SignalLogger stores each signal as a JSON value under a stable UUID key in Redis
    and maintains an ordered list of signal ids at `signals:list` for ordering.

    This approach is robust to list reordering and supports per-signal monitoring by id.

    Outcome policy (default 'first'):
      - 'first': first terminal event (SL/TP) sets outcome and is final
      - 'last': newer events may override previous outcome
      - 'record': always record events but don't override outcome automatically
    """

    def __init__(
        self,
        db_path: str = DB_PATH,
        redis_host: str = "localhost",
        redis_port: int = 6379,
        redis_db: int = 0,
        outcome_policy: str = "first",
    ):
        self.db_path = db_path
        self.redis = redis.Redis(host=redis_host, port=redis_port, db=redis_db, decode_responses=True)
        self.outcome_policy = outcome_policy
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            c = conn.cursor()
            # Check if strategy column exists, if not add it (migration)
            try:
                c.execute("SELECT strategy FROM signals LIMIT 1")
            except sqlite3.OperationalError:
                try:
                    c.execute("ALTER TABLE signals ADD COLUMN strategy TEXT")
                except sqlite3.OperationalError:
                    pass # Table might not exist yet

            c.execute(
                """
                CREATE TABLE IF NOT EXISTS signals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    entry_time TEXT NOT NULL,
                    entry_price REAL NOT NULL,
                    stop_loss REAL,
                    target1 REAL,
                    target2 REAL,
                    signal_type TEXT,
                    confidence TEXT,
                    message_id TEXT,
                    outcome TEXT,
                    close_time TEXT,
                    close_price REAL,
                    duration INTEGER,
                    reason TEXT,
                    signal_id TEXT,
                    strategy TEXT
                )
            """
            )
            # Events table to keep full event history per signal
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS signal_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    signal_id TEXT NOT NULL,
                    event_ts TEXT,
                    outcome TEXT,
                    close_time TEXT,
                    close_price REAL,
                    duration INTEGER,
                    reason TEXT,
                    hit_target TEXT,
                    max_reached_pct REAL
                )
            """
            )
            conn.commit()

    def log_signal(self, signal: Dict[str, Any], message_id: Optional[str] = None) -> Optional[str]:
        """
        Store a signal in Redis and return a stable signal_id (UUID hex string).
        """
        signal_id = str(uuid.uuid4().hex)
        signal["signal_id"] = signal_id
        
        # Handle timestamp correctly for both live signals and backtested signals
        entry_time = signal.get("timestamp", datetime.now())
        if not isinstance(entry_time, str):
            entry_time = entry_time.isoformat()

        try:
            # Add the final entry_time to the signal object for Redis
            signal_to_log = signal.copy()
            signal_to_log['entry_time'] = entry_time
            
            self.redis.set(f"signal:{signal_id}", json.dumps(json_safe(signal_to_log)))
            self.redis.rpush(REDIS_LIST, signal_id)
            logger.info(f"Logged signal {signal_id} to Redis.")
        except Exception as e:
            logger.error(f"Failed to log signal to Redis: {e}")
            return None

        with sqlite3.connect(self.db_path) as conn:
            c = conn.cursor()
            try:
                c.execute(
                    """
                    INSERT INTO signals (
                        symbol, entry_time, entry_price, stop_loss, target1, target2,
                        signal_type, confidence, message_id, reason, signal_id, strategy
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        signal.get("symbol"),
                        entry_time,  # Use the processed entry_time
                        signal.get("price"),
                        signal.get("stop_loss"),
                        signal.get("take_profit"),
                        signal.get("target2"),
                        signal.get("type"),
                        signal.get("confidence"),
                        message_id,
                        signal.get("reason"),
                        signal_id,
                        signal.get("strategy"),
                    ),
                )
                conn.commit()
                logger.info(f"Logged signal {signal_id} to SQLite.")
            except Exception as e:
                logger.error(f"Failed to log signal to SQLite: {e}")
                # Still return signal_id as it's in Redis
        return signal_id

    def get_signal(self, signal_id: str) -> Optional[Dict[str, Any]]:
        try:
            key = f"signal:{signal_id}"
            raw = self.redis.get(key)
            if not raw:
                return None
            try:
                return json.loads(raw)
            except Exception:
                # If the payload isn't pure JSON for some reason, return None and log
                logger.exception("Failed to parse JSON for signal %s", signal_id)
                return None
        except Exception:
            logger.exception("Error fetching signal %s from Redis", signal_id)
            return None

    def _get_events_list(self, signal_id: str) -> List[Dict[str, Any]]:
        """Fetch events from Redis list `signal:events:<id>` and return as list of dicts."""
        try:
            events_key = f"signal:events:{signal_id}"
            raw_events = self.redis.lrange(events_key, 0, -1)
            events = []
            for r in raw_events:
                try:
                    events.append(json.loads(r))
                except Exception:
                    # If parsing fails, skip but log
                    logger.exception("Failed to parse event for signal %s", signal_id)
            return events
        except Exception:
            logger.exception("Error fetching events list for %s", signal_id)
            return []

    def update_outcome(
        self,
        signal_id: str,
        outcome: str,
        close_time: str,
        close_price: float,
        duration: int,
        reason: str,
        force: bool = False,
        hit_target: Optional[str] = None,
        max_reached_pct: Optional[float] = None,
    ):
        """
        Append an event to the signal's event history and set/override the outcome based on policy.

        If `force` is True, outcome will be overridden regardless of policy.
        """
        try:
            sig = self.get_signal(signal_id)
            if sig is None:
                logger.warning("update_outcome: signal %s not found", signal_id)
                return False

            event = {
                "ts": datetime.utcnow().isoformat(),
                "outcome": outcome,
                "close_time": close_time,
                "close_price": close_price,
                "duration": duration,
                "reason": reason,
                "hit_target": hit_target,
                "max_reached_pct": max_reached_pct,
            }

            events_key = f"signal:events:{signal_id}"

            # Push event JSON to events list first, then update summary atomically using pipeline
            try:
                event_payload = json.dumps(event, default=json_safe)
            except Exception:
                event_payload = json.dumps(event, default=json_safe)

            pipe = self.redis.pipeline()
            pipe.rpush(events_key, event_payload)

            # Update in-memory summary object for compatibility (keep small duplication)
            # Determine whether to set/override the top-level outcome
            current_outcome = sig.get("outcome")
            if force:
                sig["outcome"] = outcome
            else:
                if self.outcome_policy == "first":
                    if current_outcome is None:
                        sig["outcome"] = outcome
                elif self.outcome_policy == "last":
                    sig["outcome"] = outcome
                elif self.outcome_policy == "record":
                    pass

            # For backward compatibility keep latest events snapshot on the summary
            try:
                # fetch current events list tail to attach as last_event snapshot
                # but avoid fetching entire list; we'll append the new event to summary
                prev_events = sig.get("events", [])
                prev_events.append(event)
                sig["events"] = prev_events
            except Exception:
                sig["events"] = [event]

            try:
                summary_payload = json.dumps(sig, default=json_safe)
            except Exception:
                summary_payload = json.dumps(sig, default=json_safe)

            key = f"signal:{signal_id}"
            pipe.set(key, summary_payload)
            # Also update the last event in the Redis events list with enriched fields
            try:
                events_key = f"signal:events:{signal_id}"
                # Get the length of the events list
                events_len = self.redis.llen(events_key)
                if events_len > 0:
                    # Update the last event (index -1) with the enriched event
                    enriched_event_payload = json.dumps(event, default=json_safe)
                    pipe.lset(events_key, -1, enriched_event_payload)
            except Exception:
                logger.exception("Failed to update enriched event in Redis list")
            pipe.execute()
            return True
        except Exception as e:
            logger.exception("Failed to update outcome for %s: %s", signal_id, e)
            return False

    def get_all_signals_redis(self) -> List[Dict[str, Any]]:
        try:
            ids = self.redis.lrange(REDIS_LIST, 0, -1)
            results = []
            for sid in ids:
                s = self.get_signal(sid)
                if s is not None:
                    # Attach events from the dedicated events list for compatibility
                    try:
                        evs = self._get_events_list(sid)
                        if evs:
                            s["events"] = evs
                    except Exception:
                        logger.exception("Failed to attach events for signal %s", sid)
                    results.append(s)
            return results
        except Exception:
            logger.exception("Failed to fetch all signals from Redis")
            return []

    def archive_to_sqlite(self):
        # Move all signals from Redis to SQLite and clear the list
        signals = self.get_all_signals_redis()
        with sqlite3.connect(self.db_path) as conn:
            c = conn.cursor()
            for s in signals:
                # choose last event to populate summary fields
                # If events are stored as Redis list, prefer them; otherwise use embedded events
                events = []
                try:
                    events = self._get_events_list(s.get("signal_id"))
                except Exception:
                    events = s.get("events") or []
                last_event = events[-1] if events else (s.get("events") or [])[-1] if s.get("events") else None
                
                # Map new keys to old schema
                entry_time = s.get("timestamp") or s.get("entry_time")
                entry_price = s.get("price") or s.get("entry_price")
                signal_type = s.get("type") or s.get("signal_type")
                target1 = s.get("take_profit") or s.get("target1")
                
                c.execute(
                    """
                    INSERT INTO signals (
                        symbol, entry_time, entry_price, stop_loss, target1, target2, signal_type, confidence, message_id, outcome, close_time, close_price, duration, reason, signal_id, strategy
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                    (
                        s.get("symbol"),
                        entry_time,
                        entry_price,
                        s.get("stop_loss"),
                        target1,
                        s.get("target2"),
                        signal_type,
                        s.get("confidence"),
                        s.get("message_id"),
                        s.get("outcome"),
                        last_event.get("close_time") if last_event else None,
                        last_event.get("close_price") if last_event else None,
                        last_event.get("duration") if last_event else None,
                        last_event.get("reason") if last_event else None,
                        s.get("signal_id"),
                        s.get("strategy"),
                    ),
                )
                # insert events history
                events = events or s.get("events") or []
                for ev in events:
                    try:
                        c.execute(
                            """
                            INSERT INTO signal_events (
                                signal_id, event_ts, outcome, close_time, close_price, duration, reason, hit_target, max_reached_pct
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                            (
                                s.get("signal_id"),
                                ev.get("ts"),
                                ev.get("outcome"),
                                ev.get("close_time"),
                                ev.get("close_price"),
                                ev.get("duration"),
                                ev.get("reason"),
                                ev.get("hit_target"),
                                ev.get("max_reached_pct"),
                            ),
                        )
                    except Exception:
                        logger.exception("Failed to insert event for signal %s into SQLite", s.get("signal_id"))
            conn.commit()
        # remove keys
        try:
            ids = self.redis.lrange(REDIS_LIST, 0, -1)
            for sid in ids:
                self.redis.delete(f"signal:{sid}")
                self.redis.delete(f"signal:events:{sid}")
            self.redis.delete(REDIS_LIST)
        except Exception:
            pass

    def get_signals_sqlite(self, where: str = "", params: tuple = ()):  # For reporting/ML
        with sqlite3.connect(self.db_path) as conn:
            c = conn.cursor()
            query = "SELECT * FROM signals " + where
            c.execute(query, params)
            return c.fetchall()
