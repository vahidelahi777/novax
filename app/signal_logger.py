
import sqlite3
import redis
import json
from datetime import datetime
from typing import Optional, Dict, Any, List

DB_PATH = "signals.db"
REDIS_KEY = "signals:list"

class SignalLogger:
    def __init__(self, db_path: str = DB_PATH, redis_host: str = 'localhost', redis_port: int = 6379, redis_db: int = 0):
        self.db_path = db_path
        self.redis = redis.Redis(host=redis_host, port=redis_port, db=redis_db, decode_responses=True)
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            c = conn.cursor()
            c.execute('''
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
                    reason TEXT
                )
            ''')
            conn.commit()

    def log_signal(self, signal: Dict[str, Any], message_id: Optional[str] = None):
        # Store in Redis (fast, for real-time)
        signal_data = signal.copy()
        signal_data['message_id'] = message_id
        signal_data['outcome'] = None
        self.redis.rpush(REDIS_KEY, json.dumps(signal_data))

    def update_outcome(self, signal_index: int, outcome: str, close_time: str, close_price: float, duration: int, reason: str):
        # Update in Redis (by index)
        signals = self.get_all_signals_redis()
        if 0 <= signal_index < len(signals):
            signal = signals[signal_index]
            signal['outcome'] = outcome
            signal['close_time'] = close_time
            signal['close_price'] = close_price
            signal['duration'] = duration
            signal['reason'] = reason
            self.redis.lset(REDIS_KEY, signal_index, json.dumps(signal))

    def get_all_signals_redis(self) -> List[Dict[str, Any]]:
        # Get all signals from Redis
        signals = self.redis.lrange(REDIS_KEY, 0, -1)
        return [json.loads(s) for s in signals]

    def archive_to_sqlite(self):
        # Move all signals from Redis to SQLite and clear Redis
        signals = self.get_all_signals_redis()
        with sqlite3.connect(self.db_path) as conn:
            c = conn.cursor()
            for s in signals:
                c.execute('''
                    INSERT INTO signals (
                        symbol, entry_time, entry_price, stop_loss, target1, target2, signal_type, confidence, message_id, outcome, close_time, close_price, duration, reason
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    s['symbol'],
                    s['entry_time'],
                    s['entry_price'],
                    s.get('stop_loss'),
                    s.get('target1'),
                    s.get('target2'),
                    s.get('signal_type'),
                    s.get('confidence'),
                    s.get('message_id'),
                    s.get('outcome'),
                    s.get('close_time'),
                    s.get('close_price'),
                    s.get('duration'),
                    s.get('reason')
                ))
            conn.commit()
        self.redis.delete(REDIS_KEY)

    def get_signals_sqlite(self, where: str = "", params: tuple = ()):  # For reporting/ML
        with sqlite3.connect(self.db_path) as conn:
            c = conn.cursor()
            query = "SELECT * FROM signals " + where
            c.execute(query, params)
            return c.fetchall()
