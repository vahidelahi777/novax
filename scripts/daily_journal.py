import asyncio
from app.signal_logger import SignalLogger
from app.outcome_monitor import OutcomeMonitor
from app.journal_reporter import JournalReporter
from app.config import APIConfig, TelegramConfig, RedisConfig
from app.telegram_notifier import TelegramNotifier

def main():
    # Load configs
    api_config = APIConfig.from_env()
    telegram_config = TelegramConfig.from_env()
    redis_config = RedisConfig.from_env()
    # Init services
    logger = SignalLogger(redis_host=redis_config.host, redis_port=redis_config.port, redis_db=redis_config.db)
    outcome_monitor = OutcomeMonitor(logger, api_config.twelve_data_api_key)
    telegram = TelegramNotifier(telegram_config.bot_token, telegram_config.chat_id)
    journal = JournalReporter(logger, telegram)
    # 1. Check outcomes for all signals
    outcome_monitor.check_outcomes()
    # 2. Archive signals to SQLite
    logger.archive_to_sqlite()
    # 3. Send daily journal
    asyncio.run(journal.send_daily_journal())

if __name__ == "__main__":
    main()