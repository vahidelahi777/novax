"""
Market hours helper

Provides MarketHours with a simple is_market_open check used by the bot.
This is intentionally lightweight for portability in tests and containers.
"""

from datetime import datetime, time, timezone


class MarketHours:
    """Simple market hours helper.

    For the purposes of the bot and tests we assume the market is open Monday-Friday
    and closed on weekends. This keeps behavior deterministic without external
    API calls. If you need exchange-specific hours, replace this implementation.
    """

    @staticmethod
    def is_market_open(symbol: str) -> dict:
        """Return a small status dict with `is_open` boolean.

        Args:
            symbol: symbol string (unused in simple implementation)

        Returns:
            dict: {"is_open": bool, "utc_now": ISO string}
        """
        now = datetime.now(timezone.utc)
        # Weekday: Monday=0 .. Sunday=6
        weekday = now.weekday()
        is_weekday = 0 <= weekday <= 4
        return {"is_open": is_weekday, "utc_now": now.isoformat()}
