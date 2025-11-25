from typing import List, Dict, Any
from app.signal_logger import SignalLogger

class WinRateCalculator:
    def __init__(self, signal_logger: SignalLogger):
        self.signal_logger = signal_logger

    def calculate(self) -> Dict[str, Any]:
        signals = self.signal_logger.get_all_signals_redis()
        total = 0
        wins = 0
        losses = 0
        for s in signals:
            if s.get('outcome') == 'win':
                wins += 1
                total += 1
            elif s.get('outcome') == 'loss':
                losses += 1
                total += 1
        winrate = (wins / total) * 100 if total > 0 else 0
        return {
            'total': total,
            'wins': wins,
            'losses': losses,
            'winrate': winrate
        }
