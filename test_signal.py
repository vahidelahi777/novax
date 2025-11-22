"""
Test Signal - Send one signal for testing purposes
"""

import asyncio
import sys
import logging
from datetime import datetime
from app.config import TelegramConfig, APIConfig
from app.market_data import MarketDataFetcher
from app.signal_generator import SignalGenerator
from app.telegram_notifier import TelegramNotifier

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def send_test_signal():
    """Send one test signal for verification"""
    
    try:
        # Initialize components
        telegram_config = TelegramConfig.from_env()
        api_config = APIConfig.from_env()
        
        market_data = MarketDataFetcher(api_config.twelve_data_api_key)
        signal_generator = SignalGenerator()
        telegram = TelegramNotifier(
            telegram_config.bot_token,
            telegram_config.chat_id
        )
        
        print("📊 Fetching market data for test signal...")
        
        # Use Gold for testing
        df = market_data.get_time_series("XAU/USD", interval="15min", outputsize=100)
        
        if df is None or len(df) < 50:
            print("❌ Failed to fetch data")
            return False
        
        current_price = df['close'].iloc[-1]
        print(f"✅ Current Gold Price: ${current_price:.2f}")
        
        # Generate analysis and force signal for testing
        analysis = signal_generator.analyze_symbol(df, "XAU/USD")
        
        if analysis:
            analysis['signal']['type'] = 'LONG'
            analysis['signal']['entry'] = current_price
            analysis['signal']['stop_loss'] = current_price * 0.985
            analysis['sentiment']['confidence'] = 'HIGH'
            analysis['sentiment']['overall'] = 'BULLISH'
            
            message = signal_generator.generate_signal_message(analysis)
            success = await telegram.send_message(message)
            
            if success:
                print("✅ Test signal sent successfully!")
                return True
            else:
                print("❌ Failed to send test signal")
                return False
        else:
            print("❌ Analysis failed")
            return False
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


if __name__ == "__main__":
    result = asyncio.run(send_test_signal())
    sys.exit(0 if result else 1)