"""Simulate price sequence and show SignalLogger / OutcomeMonitor behavior.

Creates a signal with entry=1000, stop_loss=750, target1=1050, target2=1100
Then feeds minute bars [1000, 800, 700, 1100] to OutcomeMonitor.
Prints Redis summary, events list, and SQLite rows after archiving.
"""
import json
from datetime import datetime, timedelta
import sqlite3
import pandas as pd

from app.signal_logger import SignalLogger
from app.outcome_monitor import OutcomeMonitor


def run_sim():
    # connect to Redis in container environment
    slog = SignalLogger(redis_host='redis', redis_port=6379, redis_db=0)

    # build a sample signal
    sig = {
        "symbol": "TEST/PAIR",
        "entry_time": datetime.utcnow().isoformat(),
        "entry_price": 1000.0,
        "stop_loss": 750.0,
        "target1": 1050.0,
        "target2": 1100.0,
        "signal_type": "LONG",
        "confidence": "HIGH",
    }

    sid = slog.log_signal(sig, message_id="sim-test")
    print("Logged signal id:", sid)

    # prepare synthetic minute bars
    base_time = datetime.utcnow()
    times = [base_time + timedelta(minutes=i) for i in range(4)]
    closes = [1000.0, 800.0, 700.0, 1100.0]

    df = pd.DataFrame({
        'datetime': [t.isoformat() for t in times],
        'open': closes,
        'high': closes,
        'low': closes,
        'close': closes,
    })
    df.set_index('datetime', inplace=False)

    # instantiate OutcomeMonitor and stub its market_data.get_time_series to return our df
    om = OutcomeMonitor(slog, api_key='')
    om.market_data.get_time_series = lambda symbol, interval, outputsize: df

    # fetch stored signal snapshot
    s_snap = slog.get_signal(sid)
    print('\nSignal snapshot BEFORE monitoring:')
    print(json.dumps(s_snap, indent=2, default=str))

    # run evaluation (this will append events to Redis list and update summary)
    om._evaluate_signal(sid, s_snap)

    # read back summary and events
    s_after = slog.get_signal(sid)
    events = slog._get_events_list(sid)

    print('\nSignal snapshot AFTER monitoring:')
    print(json.dumps(s_after, indent=2, default=str))

    print('\nEvents list:')
    for e in events:
        print(json.dumps(e, indent=2, default=str))

    # Now archive to sqlite
    slog.archive_to_sqlite()
    print('\nArchived to SQLite. Contents:')
    conn = sqlite3.connect(slog.db_path)
    c = conn.cursor()
    print('\nSignals table:')
    for row in c.execute('SELECT id, symbol, entry_time, entry_price, outcome, close_time, close_price, duration, reason, signal_id FROM signals'):
        print(row)
    print('\nSignal events table:')
    for row in c.execute('SELECT id, signal_id, event_ts, outcome, close_time, close_price, duration, reason, hit_target, max_reached_pct FROM signal_events'):
        print(row)
    conn.close()


if __name__ == '__main__':
    run_sim()
