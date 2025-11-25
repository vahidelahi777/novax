from datetime import datetime, date
from app.signal_logger import SignalLogger
from app.winrate_calculator import WinRateCalculator
from app.telegram_notifier import TelegramNotifier

class JournalReporter:
    def __init__(self, signal_logger: SignalLogger, telegram: TelegramNotifier):
        self.signal_logger = signal_logger
        self.telegram = telegram
        self.winrate_calculator = WinRateCalculator(signal_logger)

    async def send_daily_journal(self):
        today: date = datetime.utcnow().date()

        # Winrate فقط برای امروز
        stats = self.winrate_calculator.calculate(for_date=today)

        signals = self.signal_logger.get_all_signals_redis()
        today_signals = [
            s for s in signals
            if datetime.fromisoformat(s['entry_time']).date() == today
        ]
        win_signals = [s for s in today_signals if s.get('outcome') == 'win']
        loss_signals = [s for s in today_signals if s.get('outcome') == 'loss']

        msg = f"📊 *Novax Daily Journal*\n\n"
        msg += f"📅 Date: `{today}`\n"
        msg += f"📈 Total closed signals: *{stats['total']}*\n"
        msg += f"✅ Wins: *{stats['wins']}*\n"
        msg += f"❌ Losses: *{stats['losses']}*\n"
        msg += f"🏆 Win Rate: *{stats['winrate']:.2f}%*\n\n"
        msg += f"---\n"
        msg += f"Opened today: *{len(today_signals)}* signals\n"
        msg += f"Successful entries today: *{len(win_signals)}*\n"
        msg += f"Failed entries today: *{len(loss_signals)}*\n"

        await self.telegram.send_message(msg, parse_mode="Markdown")
