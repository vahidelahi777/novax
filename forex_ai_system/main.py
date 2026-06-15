"""
Main Orchestrator
──────────────────
Starts all scheduled jobs using APScheduler:

  Job 1 — fetch_latest()           every FETCH_INTERVAL_SECONDS (60s)
  Job 2 — run_analysis()            every ANALYSE_INTERVAL_SECONDS (300s)
  Job 3 — score_open_predictions()  every SCORE_INTERVAL_SECONDS (120s)
  Job 4 — daily_summary()           every day at 23:55 UTC

Run: python main.py
"""
import logging
import signal
import sys
import time

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from config.settings import (
    FETCH_INTERVAL_SECONDS, ANALYSE_INTERVAL_SECONDS, SCORE_INTERVAL_SECONDS,
)
from data.database import init_db
from data.fetcher import backfill_all, fetch_latest, disconnect_mt5
from analysis.signal_generator import run_analysis
from notifications.telegram_bot import send_signal, send_system_alert
from tracker.prediction_scorer import score_open_predictions, daily_summary
from executor.mt5_executor import execute_signal

# ── Logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("logs/forex_ai.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger("main")


# ── Job wrappers ───────────────────────────────────────────────────────────────

def job_fetch():
    try:
        fetch_latest()
    except Exception as e:
        logger.error("Fetch job error: %s", e, exc_info=True)


def job_analyse():
    """
    Run analysis → for each new signal:
      1. Send Telegram notification
      2. If score ≥ AUTO_TRADE_SCORE → execute on MT5
    """
    try:
        signals = run_analysis()
        for sig in signals:
            send_signal(sig)
            execute_signal(sig)    # skips if score < threshold
    except Exception as e:
        logger.error("Analysis job error: %s", e, exc_info=True)


def job_score():
    try:
        score_open_predictions()
    except Exception as e:
        logger.error("Scoring job error: %s", e, exc_info=True)


def job_daily_summary():
    try:
        daily_summary()
    except Exception as e:
        logger.error("Daily summary error: %s", e, exc_info=True)


# ── Graceful shutdown ──────────────────────────────────────────────────────────

scheduler: BackgroundScheduler = None

def _shutdown(signum, frame):
    logger.info("Shutdown signal received")
    if scheduler:
        scheduler.shutdown(wait=False)
    disconnect_mt5()
    send_system_alert("🔴 Forex AI System stopped.")
    sys.exit(0)

signal.signal(signal.SIGINT,  _shutdown)
signal.signal(signal.SIGTERM, _shutdown)


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    global scheduler

    logger.info("=== Forex AI System starting ===")

    # 1. Init DB
    init_db()

    # 2. Backfill historical data
    logger.info("Starting MT5 backfill (first run may take a few minutes)...")
    try:
        backfill_all()
    except Exception as e:
        logger.error("Backfill error: %s", e)
        send_system_alert(f"⚠️ Backfill failed: {e}\nSystem continuing with existing data.")

    send_system_alert("🟢 Forex AI System started.\nMonitoring: EURUSD GBPUSD USDJPY XAUUSD + more")

    # 3. Scheduler
    scheduler = BackgroundScheduler(timezone="UTC")

    scheduler.add_job(
        job_fetch, IntervalTrigger(seconds=FETCH_INTERVAL_SECONDS),
        id="fetch", name="MT5 Data Fetch", replace_existing=True,
    )
    scheduler.add_job(
        job_analyse, IntervalTrigger(seconds=ANALYSE_INTERVAL_SECONDS),
        id="analyse", name="Signal Analysis", replace_existing=True,
    )
    scheduler.add_job(
        job_score, IntervalTrigger(seconds=SCORE_INTERVAL_SECONDS),
        id="score", name="Prediction Scorer", replace_existing=True,
    )
    scheduler.add_job(
        job_daily_summary, CronTrigger(hour=23, minute=55),
        id="daily_summary", name="Daily Summary", replace_existing=True,
    )

    scheduler.start()
    logger.info("Scheduler started. Running forever. Ctrl+C to stop.")

    # 4. Keep alive
    while True:
        time.sleep(60)


if __name__ == "__main__":
    main()
