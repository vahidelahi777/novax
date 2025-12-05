import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from app.websocket_manager import TwelveDataWebSocket

@pytest.mark.asyncio
async def test_twelvedata_websocket_url_construction():
    """Test that the API key is appended to the URL."""
    api_key = "test_api_key"
    mock_on_candle = MagicMock()
    ws_manager = TwelveDataWebSocket(api_key=api_key, on_candle=mock_on_candle)
    
    # Mock websockets.connect
    with patch("websockets.connect", new_callable=AsyncMock) as mock_connect:
        # We want to break the loop immediately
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
        
        # Check URL (should have apikey query param)
        url_arg = call_args[0][0]
        assert "wss://ws.twelvedata.com/v1/quotes/price" in url_arg
        assert "apikey=test_api_key" in url_arg
        
        # Check Headers (should not be used for auth)
        kwargs = call_args[1]
        assert "extra_headers" not in kwargs or "X-TD-APIKEY" not in kwargs["extra_headers"]
