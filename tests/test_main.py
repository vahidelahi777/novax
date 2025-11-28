import pytest
from unittest.mock import Mock, patch, AsyncMock
import asyncio

from app.main import TradingBot


class TestTradingBot:
    """Test cases for TradingBot class"""

    @pytest.fixture
    def trading_bot(self):
        """Create TradingBot instance for testing"""
        return TradingBot(symbols=["XAU/USD"], timeframe="5min", telegram_chat_id="-1003303161760")

    @pytest.mark.asyncio
    async def test_initialization(self, trading_bot):
        """Test TradingBot initialization"""
        assert trading_bot.symbols == ["XAU/USD"]
        assert trading_bot.timeframe == "5min"
        assert trading_bot.telegram_chat_id == "-1003303161760"

    @pytest.mark.asyncio
    async def test_connection_testing(self, trading_bot):
        """Test connection testing"""
        with (
            patch.object(trading_bot.database, "test_connection", return_value=True),
            patch.object(trading_bot.cache, "test_connection", return_value=True),
            patch.object(trading_bot.telegram_notifier, "test_connection", return_value=True),
        ):

            result = await trading_bot._test_connections()
            assert result is True

    @pytest.mark.asyncio
    async def test_analysis_cycle(self, trading_bot):
        """Test analysis cycle execution"""
        with (
            patch.object(trading_bot.market_data, "fetch_live_data", return_value=Mock()),
            patch.object(trading_bot.database, "save_market_data", return_value=True),
            patch.object(
                trading_bot.signal_generator,
                "analyze",
                return_value={"signal": "LONG", "confidence": "HIGH", "symbol": "XAU/USD"},
            ),
            patch.object(trading_bot.telegram_notifier, "send_signal", return_value=True),
            patch("asyncio.sleep", return_value=None),
        ):

            # Mock the dataframe
            mock_df = Mock()
            mock_df.shape = (500, 5)

            with patch.object(trading_bot.market_data, "get_dataframe", return_value=mock_df):
                await trading_bot.analyze_and_notify()

                # Verify methods were called
                trading_bot.market_data.fetch_live_data.assert_called_once()
                trading_bot.signal_generator.analyze.assert_called_once()


if __name__ == "__main__":
    pytest.main([__file__])
