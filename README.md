# Novax Trading Bot 🤖

A sophisticated algorithmic trading bot built with Python, featuring advanced technical analysis, real-time signal generation, and automated Telegram notifications. Designed for forex and cryptocurrency markets with Pine Script-inspired indicators.

## 🌟 Features

### Core Trading Capabilities
- **Advanced Signal Generation**: PRO strategy combining EMA50 trends, liquidity sweeps, pullbacks, BOS (Break of Structure), and SSL flips
- **Real-time Market Analysis**: Continuous monitoring with configurable timeframes (1m, 5m, 15m, 1h, etc.)
- **Risk Management**: ATR-based stop losses and take profits with customizable risk-reward ratios
- **Multi-asset Support**: Forex pairs (XAU/USD, EUR/USD, etc.) and cryptocurrencies

### Technical Indicators
- **EMA (Exponential Moving Average)**: Trend identification with configurable periods
- **ATR (Average True Range)**: Volatility measurement for dynamic risk management
- **Support & Resistance**: Automated detection with volume confirmation and time decay
- **Volume Profile**: Point of Control (POC) analysis with volume distribution
- **Sentiment Analysis**: Adaptive scoring based on multiple technical factors

### Infrastructure & Reliability
- **Docker Containerization**: Isolated, reproducible deployments
- **Redis Caching**: High-performance data caching and signal persistence
- **SQLite Archiving**: Long-term signal and event storage
- **Async Processing**: Non-blocking I/O operations for real-time performance
- **Outcome Monitoring**: Automated profit/loss tracking with configurable policies

### Communication & Monitoring
- **Telegram Integration**: Real-time signal notifications with separate channels for signals and startup alerts
- **Comprehensive Logging**: Structured logging with configurable levels
- **Health Monitoring**: Connection testing and automatic error reporting
- **Daily Reporting**: Automated journal generation with performance metrics

## 🚀 Quick Start

### Prerequisites
- Docker and Docker Compose
- Telegram Bot Token (from [@BotFather](https://t.me/botfather))
- Twelve Data API Key (for market data)
- Git

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/vahidelahi777/novax.git
   cd novax
   ```

2. **Configure environment variables**
   ```bash
   cp .env.example .env
   # Edit .env with your API keys and settings
   ```

3. **Build and start the bot**
   ```bash
   docker-compose up --build -d
   ```

4. **Check logs**
   ```bash
   docker-compose logs -f novax-bot
   ```

## 🔄 CI/CD Pipeline

The project includes a comprehensive GitHub Actions CI/CD pipeline for automated testing, building, and deployment.

### Features
- **Automated Testing**: Linting, formatting, and unit tests on every push/PR
- **Docker Build**: Automated container image building and registry push
- **Production Deployment**: Automatic deployment to Hetzner server on main branch updates
- **Code Quality**: Black formatting, Flake8 linting, and test coverage reporting

### Setup
1. Configure GitHub Secrets (see `docs/CICD_SETUP.md`)
2. Push to main branch to trigger full pipeline
3. Monitor deployments through GitHub Actions and Telegram notifications

### Local Development Commands
```bash
make install    # Install dependencies
make lint       # Run linting
make format     # Format code
make test       # Run tests
make build      # Build Docker image
```

## ⚙️ Configuration

### Environment Variables

| Variable | Description | Required | Default |
|----------|-------------|----------|---------|
| `TELEGRAM_BOT_TOKEN` | Telegram bot token from BotFather | Yes | - |
| `TELEGRAM_CHAT_ID` | Main signals channel ID | Yes | - |
| `TELEGRAM_STARTUP_CHAT_ID` | Startup notifications channel | No | Same as main chat |
| `TWELVE_DATA_API_KEY` | Twelve Data API key for market data | Yes | - |
| `REDIS_HOST` | Redis server hostname | No | `redis` |
| `ANALYSIS_INTERVAL_MINUTES` | How often (in minutes) to run the analysis cycle | No | `1` |
| `TIMEFRAME` | The chart timeframe to analyze (e.g., `5min`, `1h`) | No | `5min` |
| `NOVAX_CHECK_REJECTION` | Enable/disable the candlestick rejection check (`1` or `0`) | No | `1` |
| `NOVAX_CHECK_BOS` | Enable/disable the Break of Structure check (`1` or `0`) | No | `1` |
| `NOVAX_CHECK_SSL` | Enable/disable the SSL Flip check (`1` or `0`) | No | `1` |
| `NOVAX_CHECK_VOLUME` | Enable/disable the Volume Confluence check (`1` or `0`) | No | `1` |
| `NOVAX_ALLOW_LOW_CONFIDENCE` | Allow signals with 'Low' confidence (`1` or `0`) | No | `0` |

## 📈 PRO Trading Strategy

The bot's core logic is the "PRO Strategy," a multi-layered approach to identify high-probability trade setups. It ensures that multiple market conditions align before generating a signal.

Here is the step-by-step process for a **SELL (SHORT)** signal (the logic is inverted for BUY signals):

1.  **Confirm Bearish Trend**: The trend is confirmed as bearish only if the current price is below the EMA50 and the faster EMA20 is also below the EMA50.
2.  **Detect Liquidity Sweep**: The strategy waits for the price to briefly spike *above* a recent swing high. This move is interpreted as a "liquidity grab," designed to take out stop-loss orders.
3.  **Wait for a Pullback to EMA50**: After the sweep, the price must return to the EMA50, which acts as a dynamic level of resistance.
4.  **Identify Bearish Rejection**: As the price tests the EMA50, the bot looks for a clear candlestick rejection pattern. This is a critical confirmation that sellers are stepping in. The bot can detect multiple patterns, including:
    *   Simple red (bearish) candles
    *   Shooting star patterns (long upper wicks)
    *   Bearish engulfing patterns
    *   Doji candles indicating indecision followed by a bearish move
5.  **Get Final Confirmations (Optional)**: For higher-quality signals, the strategy can wait for up to three additional confirmations. These can be toggled on or off using the environment variables listed above.
    *   **Break of Structure (BOS)**: The price must break *below* a recent swing low, confirming a shift in market structure.
    *   **SSL Flip**: The SSL (Semaphore Signal Level) indicator must flip to a bearish state.
    *   **Volume Confluence**: The bot analyzes trading volume to confirm that the rejection was backed by significant selling pressure.
6.  **Calculate Risk vs. Reward**: If all conditions are met, the bot calculates the Stop Loss and Take Profit levels. A signal is only generated if the potential profit is at least 1.2 times the potential loss.

This layered approach ensures the bot only trades when there is strong confluence across trend, structure, and momentum.
| `REDIS_PASSWORD` | Redis password | No | - |
| `SYMBOL` | Trading symbol | No | `XAU/USD` |
| `TIMEFRAME` | Analysis timeframe | No | `5min` |
| `SIGNAL_OUTCOME_POLICY` | Outcome policy (`first`, `last`, `record`) | No | `first` |

### Trading Parameters

Configure risk management and indicator settings in the code:

```python
@dataclass
class RiskConfig:
    atr_sl_multiplier: float = 1.5      # Stop loss ATR multiplier
    atr_tp1_multiplier: float = 2.0     # Take profit 1 ATR multiplier
    atr_tp2_multiplier: float = 3.0     # Take profit 2 ATR multiplier
    min_rr: float = 1.5                 # Minimum risk-reward ratio
    ema_pullback_atr_factor: float = 0.3 # Pullback sensitivity
```

## 📊 Architecture

```
novax/
├── app/                    # Core application modules
│   ├── main.py            # Main trading bot orchestrator
│   ├── signal_generator.py # PRO signal generation logic
│   ├── indicators.py      # Technical analysis indicators
│   ├── outcome_monitor.py # Signal outcome tracking
│   ├── signal_logger.py   # Redis/SQLite persistence
│   ├── telegram_notifier.py # Telegram communication
│   ├── market_data.py     # Data fetching and caching
│   ├── config.py          # Configuration management
│   └── utils.py           # Utility functions
├── tools/                 # Development and testing tools
├── scripts/               # Deployment and utility scripts
├── docs/                  # Documentation
├── Dockerfile             # Container definition
├── docker-compose.yml     # Multi-container setup
└── requirements.txt       # Python dependencies
```

### Data Flow

1. **Market Data Fetching**: Real-time price data from Twelve Data API
2. **Technical Analysis**: Multi-indicator analysis with volume confirmation
3. **Signal Generation**: PRO strategy evaluation with risk management
4. **Signal Persistence**: Redis caching with SQLite archiving
5. **Outcome Monitoring**: Real-time profit/loss tracking
6. **Notification**: Telegram alerts for signals and system events

## 🔧 API Reference

### SignalGenerator

```python
from app.signal_generator import SignalGenerator

generator = SignalGenerator()
analysis = generator.analyze_symbol(df, symbol)
signal = generator.generate_signal_message(analysis)
```

### SignalLogger

```python
from app.signal_logger import SignalLogger

logger = SignalLogger()
signal_id = logger.log_signal(signal_data, message_id)
logger.update_outcome(signal_id, outcome, close_time, close_price, duration, reason)
```

### TelegramNotifier

```python
from app.telegram_notifier import TelegramNotifier

notifier = TelegramNotifier(bot_token, chat_id)
await notifier.send_signal("🚀 LONG XAU/USD @ 1950.00")
```

## 📈 Trading Strategy

### PRO Strategy Overview

The bot implements a sophisticated PRO (Professional) trading strategy combining:

1. **Trend Identification**: EMA50 for primary trend direction
2. **Liquidity Analysis**: Support/resistance detection with volume confirmation
3. **Entry Timing**: EMA pullbacks with BOS (Break of Structure) confirmation
4. **Momentum Confirmation**: SSL (SSL Hybrid) channel for trend strength
5. **Risk Management**: ATR-based position sizing and stop loss placement

### Signal Types

- **LONG**: Bullish signals with stop loss below recent lows
- **SHORT**: Bearish signals with stop loss above recent highs
- **Confidence Levels**: LOW, MEDIUM, HIGH based on indicator alignment

### Outcome Policies

- **`first`**: First terminal event (SL/TP) determines final outcome
- **`last`**: Most recent event overrides previous outcomes
- **`record`**: Record all events without overriding outcomes

## 🧪 Testing

### Smoke Tests

Run basic functionality tests:

```bash
docker exec -i novax-bot env PYTHONPATH=/app python /app/tools/test_indicators_smoke.py
```

### Price Sequence Simulation

Test outcome monitoring with synthetic price data:

```bash
docker exec -i novax-bot env PYTHONPATH=/app python /app/tools/sim_price_sequence.py
```

## 📊 Monitoring & Logs

### Log Files
- Application logs: `logs/trading_bot.log`
- Docker logs: `docker-compose logs novax-bot`

### Health Checks
```bash
# Check container status
docker-compose ps

# View real-time logs
docker-compose logs -f novax-bot

# Test connections
docker exec -i novax-bot env PYTHONPATH=/app python -c "
import asyncio
from app.main import TradingBot
bot = TradingBot(symbols=['XAU/USD'], interval='5min')
asyncio.run(bot.test_connections())
"
```

## 🚀 Deployment

### Production Deployment

1. **Environment Setup**
   ```bash
   # Set production environment variables
   export ENVIRONMENT=production
   export LOG_LEVEL=INFO
   ```

2. **Docker Deployment**
   ```bash
   # Build for production
   docker-compose -f docker-compose.yml up --build -d

   # Scale if needed
   docker-compose up -d --scale novax-bot=2
   ```

3. **Health Monitoring**
   ```bash
   # Set up log rotation
   docker-compose exec novax-bot logrotate /etc/logrotate.d/trading-bot

   # Monitor resource usage
   docker stats novax-bot novax-redis
   ```

### Backup Strategy

```bash
# Backup SQLite database
docker exec novax-bot sqlite3 /app/signals.db .dump > backup_$(date +%Y%m%d).sql

# Backup Redis data
docker exec novax-redis redis-cli --rdb /backup/dump.rdb
```

## 🤝 Contributing

### Development Setup

1. **Fork and clone**
   ```bash
   git clone https://github.com/your-username/novax.git
   cd novax
   ```

2. **Create virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # Linux/Mac
   # or
   venv\Scripts\activate     # Windows
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Run tests**
   ```bash
   python -m pytest tests/  # When tests are added
   ```

### Code Style

- Follow PEP 8 style guidelines
- Use type hints for function parameters and return values
- Add docstrings to all public functions and classes
- Keep functions focused on single responsibilities

### Pull Request Process

1. Create a feature branch: `git checkout -b feature/amazing-feature`
2. Commit changes: `git commit -m 'Add amazing feature'`
3. Push to branch: `git push origin feature/amazing-feature`
4. Open a Pull Request

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## ⚠️ Disclaimer

This trading bot is for educational and research purposes only. Trading cryptocurrencies and forex involves substantial risk of loss and is not suitable for every investor. Past performance does not guarantee future results. Please ensure you understand the risks involved and consult with a financial advisor before using this software for live trading.

## 📞 Support

- **Issues**: [GitHub Issues](https://github.com/vahidelahi777/novax/issues)
- **Discussions**: [GitHub Discussions](https://github.com/vahidelahi777/novax/discussions)
- **Telegram**: For urgent issues or questions

## 🙏 Acknowledgments

- Inspired by Pine Script trading strategies
- Built with modern Python async programming
- Thanks to the open-source community for the amazing libraries

---

**Happy Trading! 🚀📈**