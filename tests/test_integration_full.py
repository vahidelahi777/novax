import pytest
import asyncio
import pandas as pd
from unittest.mock import MagicMock, AsyncMock, patch
from app.main import TradingBot
from app.hybrid_market_data import HybridMarketDataManager

@pytest.mark.asyncio
async def test_full_integration_flow():
    """
    Test the full flow from Market Data -> Analysis -> Signal -> Notification
    """
    # 1. Mock Dependencies
    mock_telegram = AsyncMock()
    mock_db = MagicMock()
    mock_cache = MagicMock()
    mock_signal_logger = MagicMock()
    
    # Mock Market Data Manager
    mock_market_data = AsyncMock(spec=HybridMarketDataManager)
    mock_market_data.cache = mock_cache
    mock_market_data.rest_fetcher = MagicMock() # Mock rest_fetcher
    
    # Mock Signal Generator
    mock_signal_generator = MagicMock()
    
    # 2. Initialize Bot with Mocks
    with patch('app.main.TelegramNotifier', return_value=mock_telegram), \
         patch('app.main.DatabaseManager', return_value=mock_db), \
         patch('app.main.HybridMarketDataManager', return_value=mock_market_data), \
         patch('app.main.SignalGenerator', return_value=mock_signal_generator), \
         patch('app.main.SignalLogger', return_value=mock_signal_logger):
        
        bot = TradingBot(symbols=["XAU/USD"], interval="5min")
        
        # Inject our mocks (since constructor creates new instances)
        bot.telegram = mock_telegram
        bot.database = mock_db
        bot.market_data = mock_market_data
        bot.signal_generator = mock_signal_generator
        bot.signal_logger = mock_signal_logger
        
        # 3. Setup Data
        # Create a dummy DataFrame for analysis
        dates = pd.date_range(start='2023-01-01', periods=300, freq='5min')
        df = pd.DataFrame({
            'open': [1800.0] * 300,
            'high': [1805.0] * 300,
            'low': [1795.0] * 300,
            'close': [1802.0] * 300,
            'volume': [1000] * 300
        }, index=dates)
        
        # Mock cache to return this DF
        mock_market_data.cache.get_candles = AsyncMock(return_value=df)
        
        # Mock Signal Generator to return a signal
        mock_signal = {
            "signal_id": "test_signal_123",
            "symbol": "XAU/USD",
            "type": "BUY",
            "strategy": "EMA_Trend",
            "price": 1802.0,
            "stop_loss": 1795.0,
            "take_profit": [1810.0, 1820.0],
            "timestamp": dates[-1].isoformat()
        }
        mock_signal_generator.analyze_symbol.return_value = [mock_signal]
        
        # 4. Trigger Event (Simulate on_new_candle)
        candle_data = {
            "timestamp": dates[-1],
            "open": 1800.0,
            "high": 1805.0,
            "low": 1795.0,
            "close": 1802.0,
            "volume": 1000
        }
        
        # Call the callback directly
        await bot.on_new_candle("XAU/USD", candle_data)
        
        # 5. Verify Interactions
        
        # Verify Market Data was fetched
        mock_market_data.cache.get_candles.assert_called_once()
        
        # Verify Analysis was run
        mock_signal_generator.analyze_symbol.assert_called_once()
        
        # Verify Signal was logged
        mock_signal_logger.log_signal.assert_called_once_with(mock_signal)
        
        # Verify Telegram Notification was sent
        mock_telegram.send_signal.assert_called_once_with(mock_signal)
        
        print("\n✅ Integration Test Passed: Full flow executed successfully.")

if __name__ == "__main__":
    asyncio.run(test_full_integration_flow())
