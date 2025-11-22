"""
Test Script - Verify bot configuration and connections
Run this before starting the main bot
"""

import asyncio
import sys
import logging
from datetime import datetime

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def test_configuration():
    """Test environment configuration"""
    print("\n" + "="*60)
    print("🧪 TESTING CONFIGURATION")
    print("="*60 + "\n")
    
    try:
        from app.config import TelegramConfig, APIConfig
        
        # Test Telegram config
        print("📱 Testing Telegram Configuration...")
        try:
            telegram_config = TelegramConfig.from_env()
            print(f"   ✅ Bot Token: {telegram_config.bot_token[:10]}...")
            print(f"   ✅ Chat ID: {telegram_config.chat_id}")
            print(f"   ✅ Channel: {telegram_config.channel}")
        except ValueError as e:
            print(f"   ❌ Telegram config error: {e}")
            return False
        
        # Test API config
        print("\n🔑 Testing API Configuration...")
        try:
            api_config = APIConfig.from_env()
            print(f"   ✅ TwelveData API Key: {api_config.twelve_data_api_key[:10]}...")
        except Exception as e:
            print(f"   ❌ API config error: {e}")
            return False
        
        print("\n✅ Configuration loaded successfully!")
        return True
        
    except Exception as e:
        print(f"\n❌ Configuration error: {e}")
        return False


async def test_twelvedata():
    """Test TwelveData API connection"""
    print("\n" + "="*60)
    print("📊 TESTING TWELVEDATA API")
    print("="*60 + "\n")
    
    try:
        from app.config import APIConfig
        from app.market_data import MarketDataFetcher
        
        api_config = APIConfig.from_env()
        fetcher = MarketDataFetcher(api_config.twelve_data_api_key)
        
        # Test getting price
        print("📈 Fetching AAPL price...")
        price = fetcher.get_latest_price("AAPL")
        
        if price:
            print(f"   ✅ Price received: ${price.get('price', 'N/A')}")
            print(f"   ✅ API is working!")
            return True
        else:
            print("   ❌ Failed to fetch price")
            return False
            
    except Exception as e:
        print(f"   ❌ TwelveData error: {e}")
        return False


def test_redis_cache() -> bool:
    """Test Redis cache connectivity"""
    print("\n" + "="*60)
    print("🧠 TESTING REDIS CACHE")
    print("="*60 + "\n")

    try:
        from app.config import RedisConfig
        from app.cache import MarketDataCache

        redis_config = RedisConfig.from_env()

        if not redis_config.enabled:
            print("⚠️  Redis caching disabled in configuration. Skipping test.")
            return True

        cache = MarketDataCache(
            host=redis_config.host,
            port=redis_config.port,
            db=redis_config.db,
            password=redis_config.password,
            enabled=redis_config.enabled,
        )

        if cache.ping():
            print("✅ Redis connection successful!")
            return True

        print("❌ Failed to connect to Redis cache")
        return False

    except Exception as e:  # pragma: no cover - troubleshooting helper
        print(f"❌ Redis cache error: {e}")
        return False


async def test_telegram():
    """Test Telegram bot connection"""
    print("\n" + "="*60)
    print("💬 TESTING TELEGRAM BOT")
    print("="*60 + "\n")
    
    try:
        from app.config import TelegramConfig
        from app.telegram_notifier import TelegramNotifier
        
        telegram_config = TelegramConfig.from_env()
        notifier = TelegramNotifier(
            telegram_config.bot_token,
            telegram_config.chat_id
        )
        
        # Test connection
        print("🤖 Testing bot connection...")
        if await notifier.test_connection():
            print("   ✅ Bot connected successfully!")
            
            # Send test message
            print("\n📤 Sending test message...")
            test_msg = (
                "🧪 **Test Message**\n\n"
                f"Bot is configured correctly!\n"
                f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
                "Ready to send trading signals! 🚀"
            )
            
            if await notifier.send_message(test_msg):
                print("   ✅ Test message sent successfully!")
                print("   📱 Check your Telegram to confirm")
                return True
            else:
                print("   ❌ Failed to send test message")
                return False
        else:
            print("   ❌ Failed to connect to bot")
            return False
            
    except Exception as e:
        print(f"   ❌ Telegram error: {e}")
        return False


async def test_indicators():
    """Test indicator calculations"""
    print("\n" + "="*60)
    print("📊 TESTING TECHNICAL INDICATORS")
    print("="*60 + "\n")
    
    try:
        from app.config import APIConfig
        from app.market_data import MarketDataFetcher
        from app.indicators import TechnicalIndicators
        import pandas as pd
        
        api_config = APIConfig.from_env()
        fetcher = MarketDataFetcher(api_config.twelve_data_api_key)
        indicators = TechnicalIndicators()
        
        # Fetch sample data
        print("📈 Fetching sample data for AAPL...")
        df = fetcher.get_time_series("AAPL", interval="1day", outputsize=100)
        
        if df is None or len(df) < 50:
            print("   ❌ Insufficient data for testing")
            return False
        
        print(f"   ✅ Fetched {len(df)} data points")
        
        # Test EMA
        print("\n📊 Testing EMA calculation...")
        ema = indicators.calculate_ema(df['close'], period=50)
        print(f"   ✅ EMA50: ${ema.iloc[-1]:.2f}")
        
        # Test ATR
        print("\n📏 Testing ATR calculation...")
        atr = indicators.calculate_atr(df['high'], df['low'], df['close'])
        print(f"   ✅ ATR: ${atr.iloc[-1]:.2f}")
        
        # Test S/R
        print("\n🎯 Testing Support/Resistance...")
        support, resistance = indicators.find_support_resistance(
            df['high'], df['low'], df['close']
        )
        print(f"   ✅ Found {len(support)} support levels")
        print(f"   ✅ Found {len(resistance)} resistance levels")
        
        print("\n✅ All indicators working correctly!")
        return True
        
    except Exception as e:
        print(f"   ❌ Indicator error: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_signal_generation():
    """Test signal generation"""
    print("\n" + "="*60)
    print("🎯 TESTING SIGNAL GENERATION")
    print("="*60 + "\n")
    
    try:
        from app.config import APIConfig
        from app.market_data import MarketDataFetcher
        from app.signal_generator import SignalGenerator
        
        api_config = APIConfig.from_env()
        fetcher = MarketDataFetcher(api_config.twelve_data_api_key)
        generator = SignalGenerator()
        
        # Fetch data
        print("📈 Analyzing AAPL...")
        df = fetcher.get_time_series("AAPL", interval="1day", outputsize=100)
        
        if df is None:
            print("   ❌ Failed to fetch data")
            return False
        
        # Generate analysis
        analysis = generator.analyze_symbol(df, "AAPL")
        
        if analysis:
            print(f"   ✅ Analysis generated successfully!")
            print(f"\n   📊 Results:")
            print(f"      • Price: ${analysis['price']['current']}")
            print(f"      • Signal: {analysis['signal']['type'] or 'WAIT'}")
            print(f"      • Sentiment: {analysis['sentiment']['overall']}")
            print(f"      • Confidence: {analysis['sentiment']['confidence']}")
            
            # Test message generation
            print("\n📝 Generating signal message...")
            message = generator.generate_signal_message(analysis)
            print("   ✅ Message generated successfully!")
            print(f"   📏 Message length: {len(message)} characters")
            
            return True
        else:
            print("   ❌ Failed to generate analysis")
            return False
            
    except Exception as e:
        print(f"   ❌ Signal generation error: {e}")
        import traceback
        traceback.print_exc()
        return False


async def run_all_tests():
    """Run all tests"""
    print("\n" + "="*60)
    print("🚀 NOVAX TRADING BOT - SYSTEM TEST")
    print("="*60)
    
    results = {}
    
    # Run tests
    results['config'] = await test_configuration()
    
    if results['config']:
        results['redis'] = test_redis_cache()
        results['twelvedata'] = await test_twelvedata()
        results['telegram'] = await test_telegram()
        results['indicators'] = await test_indicators()
        results['signals'] = await test_signal_generation()
    else:
        print("\n❌ Configuration test failed. Skipping other tests.")
        return False
    
    # Summary
    print("\n" + "="*60)
    print("📊 TEST SUMMARY")
    print("="*60 + "\n")
    
    for test_name, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"   {status} - {test_name.upper()}")
    
    all_passed = all(results.values())
    
    print("\n" + "="*60)
    if all_passed:
        print("🎉 ALL TESTS PASSED!")
        print("="*60)
        print("\n✅ Your bot is ready to run!")
        print("\nStart the bot with:")
        print("   • Docker: docker-compose up -d")
        print("   • Local: python -m app.main")
    else:
        print("❌ SOME TESTS FAILED")
        print("="*60)
        print("\nPlease fix the errors before running the bot.")
    print()
    
    return all_passed


if __name__ == "__main__":
    try:
        result = asyncio.run(run_all_tests())
        sys.exit(0 if result else 1)
    except KeyboardInterrupt:
        print("\n\n⚠️  Test interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
