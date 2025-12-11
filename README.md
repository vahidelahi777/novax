# 🚀 Novax V2 - Smart Money Concepts Trading System# Novax Trading Bot 🤖



Advanced algorithmic trading system based on **Smart Money Concepts (SMC)** with real-time market analysis, automated signal generation, and production-ready infrastructure.A sophisticated algorithmic trading bot built with Python, featuring advanced technical analysis, real-time signal generation, and automated Telegram notifications. Designed for forex and cryptocurrency markets with Pine Script-inspired indicators.



---## 🌟 Features



## 📊 Overview### Core Trading Capabilities

- **Advanced Signal Generation**: PRO strategy combining EMA50 trends, liquidity sweeps, pullbacks, BOS (Break of Structure), and SSL flips

Novax V2 is a complete rewrite of the trading system, built from the ground up with:- **Real-time Market Analysis**: Continuous monitoring with configurable timeframes (1m, 5m, 15m, 1h, etc.)

- **Smart Money Concepts**: Market structure, order blocks, fair value gaps, liquidity sweeps- **Risk Management**: ATR-based stop losses and take profits with customizable risk-reward ratios

- **Multi-timeframe Analysis**: HTF (H1) for trend, LTF (M5) for precision entries- **Multi-asset Support**: Forex pairs (XAU/USD, EUR/USD, etc.) and cryptocurrencies

- **Production Infrastructure**: Real-time data, PostgreSQL, Redis, Telegram, Docker

- **Comprehensive Testing**: Unit tests, integration tests, backtesting framework### Technical Indicators

- **Professional Documentation**: 10,000+ lines of guides and reviews- **EMA (Exponential Moving Average)**: Trend identification with configurable periods

- **ATR (Average True Range)**: Volatility measurement for dynamic risk management

---- **Support & Resistance**: Automated detection with volume confirmation and time decay

- **Volume Profile**: Point of Control (POC) analysis with volume distribution

## 🎯 Key Features- **Sentiment Analysis**: Adaptive scoring based on multiple technical factors



### Trading Strategy (SMC)### Infrastructure & Reliability

- ✅ **Market Structure**: Swing detection, BOS (Break of Structure), CHoCH (Change of Character)- **Docker Containerization**: Isolated, reproducible deployments

- ✅ **Order Blocks**: Bullish/bearish OB detection with mitigation tracking- **Redis Caching**: High-performance data caching and signal persistence

- ✅ **Fair Value Gaps (FVG)**: Imbalance detection and validation- **SQLite Archiving**: Long-term signal and event storage

- ✅ **Liquidity Sweeps**: Equal highs/lows sweep detection- **Async Processing**: Non-blocking I/O operations for real-time performance

- ✅ **Multi-timeframe Confluence**: HTF trend + LTF entry precision- **Outcome Monitoring**: Automated profit/loss tracking with configurable policies

- ✅ **Risk Management**: Fixed 1:2 R:R, position sizing, daily risk limits

- ✅ **Signal Confidence Scoring**: 6 factors weighted scoring system### Communication & Monitoring

- **Telegram Integration**: Real-time signal notifications with separate channels for signals and startup alerts

### Production Infrastructure- **Comprehensive Logging**: Structured logging with configurable levels

- ✅ **Real-time Data**: Twelve Data API (WebSocket + REST)- **Health Monitoring**: Connection testing and automatic error reporting

- ✅ **Database**: PostgreSQL for signals, trades, performance- **Daily Reporting**: Automated journal generation with performance metrics

- ✅ **Cache**: Redis for market structure and order blocks

- ✅ **Notifications**: Telegram bot with HTML-formatted alerts## 🚀 Quick Start

- ✅ **Monitoring**: Real-time dashboard with health checks

- ✅ **Docker**: Complete containerization with docker-compose### Prerequisites

- ✅ **Management**: Production script with 14 commands- Docker and Docker Compose

- Telegram Bot Token (from [@BotFather](https://t.me/botfather))

### Code Quality- Twelve Data API Key (for market data)

- ✅ **Code Review**: 9/10 rating (see CODE_REVIEW.md)- Git

- ✅ **Test Coverage**: 95%+ for core modules

- ✅ **Type Hints**: Full type annotations### Installation

- ✅ **Documentation**: Comprehensive docstrings

- ✅ **Clean Architecture**: Separation of concerns1. **Clone the repository**

- ✅ **Performance**: Optimized for production   ```bash

   git clone https://github.com/vahidelahi777/novax.git

---   cd novax

   ```

## 📁 Project Structure

2. **Configure environment variables**

```   ```bash

novax/   cp .env.example .env

├── v2/                          # Version 2 (Smart Money Concepts)   # Edit .env with your API keys and settings

│   ├── core/                    # Core trading logic (~4,500 lines)   ```

│   │   ├── signals.py          # Signal generator (880 lines)

│   │   ├── risk.py             # Risk management (420 lines)3. **Build and start the bot**

│   │   ├── market_structure.py # Market structure (380 lines)   ```bash

│   │   ├── order_blocks.py     # Order block detection (350 lines)   docker-compose up --build -d

│   │   ├── fvg.py              # Fair value gaps (280 lines)   ```

│   │   ├── liquidity.py        # Liquidity sweeps (240 lines)

│   │   ├── indicators.py       # Technical indicators (200 lines)4. **Check logs**

│   │   └── types.py            # Data models (150 lines)   ```bash

│   │   docker-compose logs -f novax-bot

│   ├── config/                  # Configuration   ```

│   │   └── settings.py         # System settings (320 lines)

│   │## 🔄 CI/CD Pipeline

│   ├── production/              # Production infrastructure (~2,400 lines)

│   │   ├── runner.py           # Main orchestrator (540 lines)The project includes a comprehensive GitHub Actions CI/CD pipeline for automated testing, building, and deployment.

│   │   ├── data_feed.py        # Twelve Data API (420 lines)

│   │   ├── database.py         # PostgreSQL (380 lines)### Features

│   │   ├── cache.py            # Redis cache (290 lines)- **Automated Testing**: Linting, formatting, and unit tests on every push/PR

│   │   ├── notifier.py         # Telegram bot (260 lines)- **Docker Build**: Automated container image building and registry push

│   │   └── monitor.py          # Monitoring (460 lines)- **Production Deployment**: Automatic deployment to Hetzner server on main branch updates

│   │- **Code Quality**: Black formatting, Flake8 linting, and test coverage reporting

│   ├── tests/                   # Unit & integration tests

│   │   ├── test_signals.py### Setup

│   │   ├── test_risk.py1. Configure GitHub Secrets (see `docs/CICD_SETUP.md`)

│   │   ├── test_market_structure.py2. Push to main branch to trigger full pipeline

│   │   └── test_integration.py3. Monitor deployments through GitHub Actions and Telegram notifications

│   │

│   ├── tools/                   # Utilities### Local Development Commands

│   │   ├── optimizer.py        # Parameter optimization```bash

│   │   └── backtest.py         # Backtesting enginemake install    # Install dependencies

│   │make lint       # Run linting

│   ├── Dockerfile              # Docker imagemake format     # Format code

│   ├── docker-compose.yml      # Service orchestrationmake test       # Run tests

│   ├── production.sh           # Management scriptmake build      # Build Docker image

│   ├── .env.example            # Configuration template```

│   │

│   └── docs/                    # Documentation (~15,000 lines)## ⚙️ Configuration

│       ├── DEPLOYMENT.md       # Deployment guide

│       ├── CODE_REVIEW.md      # Code quality review### Environment Variables

│       ├── PARAMETER_GUIDE.md  # Parameter tuning

│       └── PRODUCTION_COMPLETE.md  # Summary| Variable | Description | Required | Default |

│|----------|-------------|----------|---------|

├── scripts/                     # Database & deployment scripts| `TELEGRAM_BOT_TOKEN` | Telegram bot token from BotFather | Yes | - |

│   ├── init.sql                # PostgreSQL schema| `TELEGRAM_CHAT_ID` | Main signals channel ID | Yes | - |

│   └── deploy.sh               # Deployment automation| `TELEGRAM_STARTUP_CHAT_ID` | Startup notifications channel | No | Same as main chat |

│| `TWELVE_DATA_API_KEY` | Twelve Data API key for market data | Yes | - |

└── requirements.txt            # Python dependencies| `REDIS_HOST` | Redis server hostname | No | `redis` |

```| `ANALYSIS_INTERVAL_MINUTES` | How often (in minutes) to run the analysis cycle | No | `1` |

| `TIMEFRAME` | The chart timeframe to analyze (e.g., `5min`, `1h`) | No | `5min` |

**Total Code**: ~11,000 lines (core + production + tests)  | `NOVAX_CHECK_REJECTION` | Enable/disable the candlestick rejection check (`1` or `0`) | No | `1` |

**Documentation**: ~15,000 lines  | `NOVAX_CHECK_BOS` | Enable/disable the Break of Structure check (`1` or `0`) | No | `1` |

**Tests**: 95%+ coverage| `NOVAX_CHECK_SSL` | Enable/disable the SSL Flip check (`1` or `0`) | No | `1` |

| `NOVAX_CHECK_VOLUME` | Enable/disable the Volume Confluence check (`1` or `0`) | No | `1` |

---| `NOVAX_ALLOW_LOW_CONFIDENCE` | Allow signals with 'Low' confidence (`1` or `0`) | No | `0` |



## 🚀 Quick Start## 📈 PRO Trading Strategy



### PrerequisitesThe bot's core logic is the "PRO Strategy," a multi-layered approach to identify high-probability trade setups. It ensures that multiple market conditions align before generating a signal.



- **Python 3.11+**Here is the step-by-step process for a **SELL (SHORT)** signal (the logic is inverted for BUY signals):

- **Docker & Docker Compose** (recommended)

- **PostgreSQL 15+** (or use Docker)1.  **Confirm Bearish Trend**: The trend is confirmed as bearish only if the current price is below the EMA50 and the faster EMA20 is also below the EMA50.

- **Redis 7+** (or use Docker)2.  **Detect Liquidity Sweep**: The strategy waits for the price to briefly spike *above* a recent swing high. This move is interpreted as a "liquidity grab," designed to take out stop-loss orders.

- **Twelve Data API Key**: https://twelvedata.com/apikey3.  **Wait for a Pullback to EMA50**: After the sweep, the price must return to the EMA50, which acts as a dynamic level of resistance.

- **Telegram Bot Token**: https://t.me/BotFather4.  **Identify Bearish Rejection**: As the price tests the EMA50, the bot looks for a clear candlestick rejection pattern. This is a critical confirmation that sellers are stepping in. The bot can detect multiple patterns, including:

    *   Simple red (bearish) candles

### Installation    *   Shooting star patterns (long upper wicks)

    *   Bearish engulfing patterns

#### Option 1: Docker (Recommended)    *   Doji candles indicating indecision followed by a bearish move

5.  **Get Final Confirmations (Optional)**: For higher-quality signals, the strategy can wait for up to three additional confirmations. These can be toggled on or off using the environment variables listed above.

```bash    *   **Break of Structure (BOS)**: The price must break *below* a recent swing low, confirming a shift in market structure.

# 1. Clone repository    *   **SSL Flip**: The SSL (Semaphore Signal Level) indicator must flip to a bearish state.

git clone https://github.com/vahidelahi777/novax.git    *   **Volume Confluence**: The bot analyzes trading volume to confirm that the rejection was backed by significant selling pressure.

cd novax/v26.  **Calculate Risk vs. Reward**: If all conditions are met, the bot calculates the Stop Loss and Take Profit levels. A signal is only generated if the potential profit is at least 1.2 times the potential loss.



# 2. Configure environmentThis layered approach ensures the bot only trades when there is strong confluence across trend, structure, and momentum.

cp .env.example .env| `REDIS_PASSWORD` | Redis password | No | - |

nano .env  # Add your API keys and credentials| `SYMBOL` | Trading symbol | No | `XAU/USD` |

| `TIMEFRAME` | Analysis timeframe | No | `5min` |

# 3. Start all services| `SIGNAL_OUTCOME_POLICY` | Outcome policy (`first`, `last`, `record`) | No | `first` |

./production.sh setup

./production.sh start### Trading Parameters



# 4. View logsConfigure risk management and indicator settings in the code:

./production.sh logs

```python

# 5. Monitor system@dataclass

./production.sh monitorclass RiskConfig:

```    atr_sl_multiplier: float = 1.5      # Stop loss ATR multiplier

    atr_tp1_multiplier: float = 2.0     # Take profit 1 ATR multiplier

#### Option 2: Manual Installation    atr_tp2_multiplier: float = 3.0     # Take profit 2 ATR multiplier

    min_rr: float = 1.5                 # Minimum risk-reward ratio

```bash    ema_pullback_atr_factor: float = 0.3 # Pullback sensitivity

# 1. Clone repository```

git clone https://github.com/vahidelahi777/novax.git

cd novax/v2## 📊 Architecture



# 2. Create virtual environment```

python3.11 -m venv venvnovax/

source venv/bin/activate  # On Windows: venv\Scripts\activate├── app/                    # Core application modules

│   ├── main.py            # Main trading bot orchestrator

# 3. Install dependencies│   ├── signal_generator.py # PRO signal generation logic

pip install -r requirements.txt│   ├── indicators.py      # Technical analysis indicators

│   ├── outcome_monitor.py # Signal outcome tracking

# 4. Configure environment│   ├── signal_logger.py   # Redis/SQLite persistence

cp .env.example .env│   ├── telegram_notifier.py # Telegram communication

nano .env│   ├── market_data.py     # Data fetching and caching

│   ├── config.py          # Configuration management

# 5. Start services│   └── utils.py           # Utility functions

sudo systemctl start postgresql redis├── tools/                 # Development and testing tools

├── scripts/               # Deployment and utility scripts

# 6. Run system├── docs/                  # Documentation

export $(cat .env | xargs)├── Dockerfile             # Container definition

python -m v2.production.runner├── docker-compose.yml     # Multi-container setup

```└── requirements.txt       # Python dependencies

```

---

### Data Flow

## ⚙️ Configuration

1. **Market Data Fetching**: Real-time price data from Twelve Data API

### Required Environment Variables2. **Technical Analysis**: Multi-indicator analysis with volume confirmation

3. **Signal Generation**: PRO strategy evaluation with risk management

```bash4. **Signal Persistence**: Redis caching with SQLite archiving

# Market Data5. **Outcome Monitoring**: Real-time profit/loss tracking

TWELVE_DATA_API_KEY=your_api_key_here6. **Notification**: Telegram alerts for signals and system events

USE_WEBSOCKET=true

## 🔧 API Reference

# Telegram

TELEGRAM_BOT_TOKEN=your_bot_token### SignalGenerator

TELEGRAM_CHAT_ID=your_chat_id

TELEGRAM_ENABLED=true```python

from app.signal_generator import SignalGenerator

# Database

POSTGRES_DB=novaxgenerator = SignalGenerator()

POSTGRES_USER=novaxanalysis = generator.analyze_symbol(df, symbol)

POSTGRES_PASSWORD=your_secure_passwordsignal = generator.generate_signal_message(analysis)

DATABASE_HOST=localhost```

DATABASE_PORT=5432

### SignalLogger

# Redis

REDIS_HOST=localhost```python

REDIS_PORT=6379from app.signal_logger import SignalLogger

REDIS_PASSWORD=your_redis_password

logger = SignalLogger()

# Tradingsignal_id = logger.log_signal(signal_data, message_id)

SYMBOLS=EURUSD,GBPUSD,USDJPYlogger.update_outcome(signal_id, outcome, close_time, close_price, duration, reason)

MODE=paper  # or 'live'```

ACCOUNT_SIZE=10000

MAX_RISK_PER_TRADE=1.0### TelegramNotifier

MAX_DAILY_RISK=3.0

```python

# Strategy Parametersfrom app.telegram_notifier import TelegramNotifier

MIN_CONFIDENCE=60.0

MIN_RISK_REWARD=2.0notifier = TelegramNotifier(bot_token, chat_id)

MIN_SWING_SIZE=20await notifier.send_signal("🚀 LONG XAU/USD @ 1950.00")

OB_LOOKBACK=100```

MIN_FVG_SIZE=10

```## 📈 Trading Strategy



See `.env.example` for complete list of 70+ configuration options.### PRO Strategy Overview



---The bot implements a sophisticated PRO (Professional) trading strategy combining:



## 📊 Usage1. **Trend Identification**: EMA50 for primary trend direction

2. **Liquidity Analysis**: Support/resistance detection with volume confirmation

### Management Commands3. **Entry Timing**: EMA pullbacks with BOS (Break of Structure) confirmation

4. **Momentum Confirmation**: SSL (SSL Hybrid) channel for trend strength

```bash5. **Risk Management**: ATR-based position sizing and stop loss placement

# Start system

./production.sh start### Signal Types



# View logs- **LONG**: Bullish signals with stop loss below recent lows

./production.sh logs- **SHORT**: Bearish signals with stop loss above recent highs

- **Confidence Levels**: LOW, MEDIUM, HIGH based on indicator alignment

# Monitor dashboard

./production.sh monitor### Outcome Policies



# Check status- **`first`**: First terminal event (SL/TP) determines final outcome

./production.sh status- **`last`**: Most recent event overrides previous outcomes

- **`record`**: Record all events without overriding outcomes

# Health check

./production.sh health## 🧪 Testing



# Backup data### Smoke Tests

./production.sh backup

Run basic functionality tests:

# Stop system

./production.sh stop```bash

docker exec -i novax-bot env PYTHONPATH=/app python /app/tools/test_indicators_smoke.py

# View all commands```

./production.sh help

```### Price Sequence Simulation



### Monitoring DashboardTest outcome monitoring with synthetic price data:



```bash```bash

./production.sh monitordocker exec -i novax-bot env PYTHONPATH=/app python /app/tools/sim_price_sequence.py

``````



Output:## 📊 Monitoring & Logs

```

================================================================================### Log Files

📊 NOVAX V2 MONITORING DASHBOARD- Application logs: `logs/trading_bot.log`

================================================================================- Docker logs: `docker-compose logs novax-bot`



🏥 SYSTEM HEALTH### Health Checks

  Database:     ✅ OK```bash

  Cache:        ✅ OK# Check container status

  Data Feed:    ✅ OKdocker-compose ps

  Active Trades: 3

  Signals Today: 12# View real-time logs

  Errors Today:  0docker-compose logs -f novax-bot

  Uptime:        4h 23m

# Test connections

📈 DAILY PERFORMANCEdocker exec -i novax-bot env PYTHONPATH=/app python -c "

  Total Trades:   8import asyncio

  Win Rate:       62.5%from app.main import TradingBot

  Total P&L:      +245.30bot = TradingBot(symbols=['XAU/USD'], interval='5min')

  Profit Factor:  1.85asyncio.run(bot.test_connections())

  Avg Win:        52.40"

  Avg Loss:       -28.60```



🎯 SIGNAL ANALYTICS## 🚀 Deployment

  Total Signals:  12

  Signals Taken:  8### Production Deployment

  Avg Confidence: 67.3%

  Avg R:R:        2.81. **Environment Setup**

```   ```bash

   # Set production environment variables

### Telegram Alerts   export ENVIRONMENT=production

   export LOG_LEVEL=INFO

The system sends:   ```

- 🎯 **Signal Alerts**: Entry price, SL, TP, confidence score

- 📈 **Trade Entries**: Confirmation of executed trades2. **Docker Deployment**

- 📉 **Trade Exits**: Exit price and P&L   ```bash

- 📊 **Daily Summaries**: Performance metrics   # Build for production

- ❌ **Error Alerts**: System issues   docker-compose -f docker-compose.yml up --build -d



---   # Scale if needed

   docker-compose up -d --scale novax-bot=2

## 🧪 Testing   ```



### Run All Tests3. **Health Monitoring**

   ```bash

```bash   # Set up log rotation

cd v2   docker-compose exec novax-bot logrotate /etc/logrotate.d/trading-bot

pytest tests/ -v

```   # Monitor resource usage

   docker stats novax-bot novax-redis

### Run Specific Test Suite   ```



```bash### Backup Strategy

# Signal generation

pytest tests/test_signals.py -v```bash

# Backup SQLite database

# Risk managementdocker exec novax-bot sqlite3 /app/signals.db .dump > backup_$(date +%Y%m%d).sql

pytest tests/test_risk.py -v

# Backup Redis data

# Market structuredocker exec novax-redis redis-cli --rdb /backup/dump.rdb

pytest tests/test_market_structure.py -v```



# Integration tests## 🤝 Contributing

pytest tests/test_integration.py -v

```### Development Setup



### Run Backtests1. **Fork and clone**

   ```bash

```bash   git clone https://github.com/your-username/novax.git

python -m v2.tools.backtest --start-date 2023-01-01 --end-date 2024-01-01   cd novax

```   ```



### Parameter Optimization2. **Create virtual environment**

   ```bash

```bash   python -m venv venv

python tools/optimizer.py   source venv/bin/activate  # Linux/Mac

```   # or

   venv\Scripts\activate     # Windows

---   ```



## 📚 Documentation3. **Install dependencies**

   ```bash

### Core Documentation   pip install -r requirements.txt

- **[DEPLOYMENT.md](v2/DEPLOYMENT.md)**: Complete deployment guide (1,200 lines)   ```

- **[CODE_REVIEW.md](v2/CODE_REVIEW.md)**: Code quality analysis (2,500 lines)

- **[PARAMETER_GUIDE.md](v2/PARAMETER_GUIDE.md)**: Strategy parameter tuning (1,500 lines)4. **Run tests**

- **[PRODUCTION_COMPLETE.md](v2/PRODUCTION_COMPLETE.md)**: Production summary (1,000 lines)   ```bash

   python -m pytest tests/  # When tests are added

### Additional Resources   ```

- **[production/README.md](v2/production/README.md)**: Infrastructure documentation

- **[OPTIMIZATION_SUMMARY.md](v2/OPTIMIZATION_SUMMARY.md)**: Performance optimization### Code Style

- **[QUICK_REFERENCE.md](v2/QUICK_REFERENCE.md)**: Quick reference guide

- **[START_HERE.md](v2/START_HERE.md)**: Getting started- Follow PEP 8 style guidelines

- Use type hints for function parameters and return values

---- Add docstrings to all public functions and classes

- Keep functions focused on single responsibilities

## 🏗️ Architecture

### Pull Request Process

```

┌─────────────────────────────────────────────────────────────┐1. Create a feature branch: `git checkout -b feature/amazing-feature`

│                    Production Runner                        │2. Commit changes: `git commit -m 'Add amazing feature'`

│  ┌───────────────────────────────────────────────────────┐  │3. Push to branch: `git push origin feature/amazing-feature`

│  │  Signal Generation (5 min) | Trade Management (30s)   │  │4. Open a Pull Request

│  │  Performance Tracking (1h) | Health Checks (2 min)    │  │

│  └───────────────────────────────────────────────────────┘  │## 📝 License

│                           │                                 │

│        ┌──────────────────┼──────────────────┐             │This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

│        ▼                  ▼                  ▼             │

│  ┌──────────┐      ┌───────────┐      ┌──────────┐        │## ⚠️ Disclaimer

│  │Data Feed │      │ Database  │      │  Cache   │        │

│  │(Twelve   │      │(PostgreSQL│      │ (Redis)  │        │This trading bot is for educational and research purposes only. Trading cryptocurrencies and forex involves substantial risk of loss and is not suitable for every investor. Past performance does not guarantee future results. Please ensure you understand the risks involved and consult with a financial advisor before using this software for live trading.

│  │ Data)    │      │)          │      │          │        │

│  └──────────┘      └───────────┘      └──────────┘        │## 📞 Support

│        │                   │                               │

│        └───────────────────┼───────────────────┐           │- **Issues**: [GitHub Issues](https://github.com/vahidelahi777/novax/issues)

│                            ▼                   ▼           │- **Discussions**: [GitHub Discussions](https://github.com/vahidelahi777/novax/discussions)

│                    ┌─────────────┐      ┌──────────┐      │- **Telegram**: For urgent issues or questions

│                    │  Notifier   │      │ Monitor  │      │

│                    │ (Telegram)  │      │(Dashboard│      │## 🙏 Acknowledgments

│                    └─────────────┘      └──────────┘      │

└─────────────────────────────────────────────────────────────┘- Inspired by Pine Script trading strategies

```- Built with modern Python async programming

- Thanks to the open-source community for the amazing libraries

---

---

## 🎯 Performance

**Happy Trading! 🚀📈**
### Backtesting Results (Example)

Strategy: **Conservative** (confidence ≥65%, R:R ≥2.5)
- **Win Rate**: 58.3%
- **Profit Factor**: 1.92
- **Max Drawdown**: 12.4%
- **Sharpe Ratio**: 1.45
- **Total Trades**: 245 (6 months)

*Note: Past performance does not guarantee future results*

---

## ⚠️ Important Notes

### Before Going Live

1. ✅ **Test in Paper Mode** (minimum 1 week)
2. ✅ **Apply Critical Fixes** (see CODE_REVIEW.md)
3. ✅ **Configure All Settings**
4. ✅ **Test Notifications**
5. ✅ **Set Up Monitoring**
6. ✅ **Create Backup Strategy**
7. ✅ **Start with Small Position Sizes**

### Risk Warning

⚠️ **Trading involves significant risk of loss**
- Only trade with capital you can afford to lose
- Use proper risk management (1% per trade maximum)
- Monitor your system regularly
- Past performance does not guarantee future results
- Start with paper trading to test the system

---

## 🛠️ Troubleshooting

### Common Issues

**Database Connection Failed**
```bash
# Check if PostgreSQL is running
./production.sh status

# Check logs
./production.sh logs postgres
```

**No Signals Generated**
```bash
# Enable debug logging
export LOG_LEVEL=DEBUG

# Check market conditions
python -m v2.production.monitor
```

**API Rate Limit**
- Upgrade Twelve Data plan
- Reduce number of symbols
- Use WebSocket instead of REST

See [DEPLOYMENT.md](v2/DEPLOYMENT.md) for complete troubleshooting guide.

---

## 📈 Roadmap

### Completed ✅
- [x] Core SMC strategy implementation
- [x] Multi-timeframe analysis
- [x] Risk management system
- [x] Backtesting framework
- [x] Production infrastructure
- [x] Real-time data feeds
- [x] Database & caching
- [x] Telegram notifications
- [x] Monitoring dashboard
- [x] Docker deployment
- [x] Comprehensive documentation
- [x] Code review & optimization

### Future Enhancements 🔮
- [ ] Multiple strategy support
- [ ] Machine learning integration
- [ ] Advanced order types
- [ ] Multi-broker support
- [ ] Web dashboard UI
- [ ] Mobile app
- [ ] Portfolio optimization
- [ ] Sentiment analysis

---

## 🤝 Contributing

Contributions are welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Add tests for new features
4. Ensure all tests pass
5. Submit a pull request

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## 📞 Support

- **Documentation**: See `/v2/docs` folder
- **Issues**: [GitHub Issues](https://github.com/vahidelahi777/novax/issues)
- **Discussions**: [GitHub Discussions](https://github.com/vahidelahi777/novax/discussions)

---

## 🙏 Acknowledgments

- Smart Money Concepts methodology
- Twelve Data for market data API
- Open-source Python ecosystem
- Trading community feedback

---

## ⭐ Star History

If you find this project useful, please consider giving it a star! ⭐

---

**Version**: 2.0  
**Status**: ✅ Production Ready (after paper trading test)  
**Last Updated**: December 2024

---

**Happy Trading! 📈**

*Remember: Always test thoroughly and use proper risk management!*
