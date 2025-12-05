import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from app.websocket_manager import TwelveDataWebSocket

@pytest.mark.asyncio
async def test_twelvedata_websocket_url_construction():
    """Test that the API key is passed via headers."""
    api_key = "test_api_key"
    mock_on_candle = MagicMock()
    ws_manager = TwelveDataWebSocket(api_key=api_key, on_candle=mock_on_candle)
    
    # Mock websockets.connect
    with patch("websockets.connect", new_callable=AsyncMock) as mock_connect:
        # We want to break the loop immediately
        # We can do this by having connect raise an exception AND set running=False
        
        def side_effect(*args, **kwargs):
            ws_manager.running = False
            raise Exception("Stop loop")
            
        mock_connect.side_effect = side_effect
        
        try:
            await ws_manager.connect()
        except Exception:
            pass
        
        # Check the arguments passed to websockets.connect
        assert mock_connect.call_count >= 1
        call_args = mock_connect.call_args
        
        # Check URL (should NOT have apikey query param)
        url_arg = call_args[0][0]
        assert "wss://ws.twelvedata.com/v1/quotes/price" in url_arg
        assert "apikey=" not in url_arg
        
        # Check Headers
        kwargs = call_args[1]
        assert "extra_headers" in kwargs
        assert kwargs["extra_headers"]["X-TD-APIKEY"] == api_key
