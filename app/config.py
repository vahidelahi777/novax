"""
Configuration Management Module
Loads and validates environment variables for the Novax trading bot
"""

import os
import yaml
from dotenv import load_dotenv
from dataclasses import dataclass
from typing import Optional

# Load environment variables from .env file
load_dotenv()

def load_config(file_path='config.yml'):
    """Loads the YAML configuration file."""
    try:
        with open(file_path, 'r') as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        # In a Docker environment, the path might be different.
        # Adjust the path as needed or handle the error appropriately.
        # For now, we'll return an empty dict if not found.
        print(f"Warning: {file_path} not found. Using default empty config.")
        return {}
    except Exception as e:
        print(f"Error loading {file_path}: {e}")
        return {}


@dataclass
class TelegramConfig:
    """Telegram bot configuration"""

    bot_token: str
    chat_id: str  # main signals channel
    channel: str
    startup_chat_id: Optional[str] = None  # startup / deploy notification channel

    @classmethod
    def from_env(cls) -> "TelegramConfig":
        """Load Telegram configuration from environment variables"""
        bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "")
        chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
        channel = os.getenv("TELEGRAM_CHANNEL", "")
        startup_chat_id = os.getenv("TELEGRAM_STARTUP_CHAT_ID", "")

        if not bot_token or not chat_id:
            raise ValueError("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set")

        return cls(
            bot_token=bot_token,
            chat_id=chat_id,
            channel=channel,
            startup_chat_id=startup_chat_id or None,
        )


@dataclass
class APIConfig:
    """API keys configuration"""

    binance_api_key: str
    binance_api_secret: str
    twelve_data_api_key: str

    @classmethod
    def from_env(cls) -> "APIConfig":
        """Load API configuration from environment variables"""
        binance_api_key = os.getenv("BINANCE_API_KEY", "")
        binance_api_secret = os.getenv("BINANCE_API_SECRET", "")
        twelve_data_api_key = os.getenv("TWELVE_DATA_API_KEY", "")

        if not twelve_data_api_key:  # For now, only Twelve Data is critical
            raise ValueError("TWELVE_DATA_API_KEY must be set")

        return cls(
            binance_api_key=binance_api_key,
            binance_api_secret=binance_api_secret,
            twelve_data_api_key=twelve_data_api_key,
        )


@dataclass
class RedisConfig:
    """Redis cache configuration"""

    host: str
    port: int
    db: int
    password: Optional[str]
    enabled: bool

    @classmethod
    def from_env(cls) -> "RedisConfig":
        """Load Redis configuration from environment variables"""
        return cls(
            host=os.getenv("REDIS_HOST", "localhost"),
            port=int(os.getenv("REDIS_PORT", "6379")),
            db=int(os.getenv("REDIS_DB", "0")),
            password=os.getenv("REDIS_PASSWORD") or None,
            enabled=os.getenv("REDIS_ENABLED", "true").strip().lower() not in {"false", "0", "no"},
        )


@dataclass
class TradingConfig:
    """Trading parameters configuration"""

    symbol: str
    timeframe: str
    data_limit: int
    fetch_interval: int

    @classmethod
    def from_env(cls) -> "TradingConfig":
        """Load trading configuration from environment variables"""
        return cls(
            symbol=os.getenv("SYMBOL", "BTCUSDT"),
            timeframe=os.getenv("TIMEFRAME", "1h"),
            data_limit=int(os.getenv("DATA_LIMIT", "1000")),
            fetch_interval=int(os.getenv("FETCH_INTERVAL", "300")),
        )


@dataclass
class ModelConfig:
    """Machine learning model configuration"""

    retrain_hours: int
    prediction_threshold: float
    train_test_split: float

    @classmethod
    def from_env(cls) -> "ModelConfig":
        """Load model configuration from environment variables"""
        return cls(
            retrain_hours=int(os.getenv("MODEL_RETRAIN_HOURS", "24")),
            prediction_threshold=float(os.getenv("PREDICTION_THRESHOLD", "0.6")),
            train_test_split=float(os.getenv("TRAIN_TEST_SPLIT", "0.8")),
        )


@dataclass
class IndicatorConfig:
    """Technical indicators configuration"""

    ema_period: int
    rsi_period: int
    macd_fast: int
    macd_slow: int
    macd_signal: int

    @classmethod
    def from_env(cls) -> "IndicatorConfig":
        """Load indicator configuration from environment variables"""
        return cls(
            ema_period=int(os.getenv("EMA_PERIOD", "50")),
            rsi_period=int(os.getenv("RSI_PERIOD", "14")),
            macd_fast=int(os.getenv("MACD_FAST", "12")),
            macd_slow=int(os.getenv("MACD_SLOW", "26")),
            macd_signal=int(os.getenv("MACD_SIGNAL", "9")),
        )


@dataclass
class SignalLoggerConfig:
    """Signal logging configuration"""

    outcome_policy: str

    @classmethod
    def from_env(cls) -> "SignalLoggerConfig":
        """Load signal logger configuration from environment variables"""
        policy = os.getenv("SIGNAL_OUTCOME_POLICY", "first")
        if policy not in ["first", "last", "record"]:
            raise ValueError(f"Invalid outcome_policy: {policy}. Must be 'first', 'last', or 'record'")
        return cls(outcome_policy=policy)


@dataclass
class PostgresConfig:
    """PostgreSQL database configuration"""

    host: str
    port: int
    database: str
    user: str
    password: str

    @classmethod
    def from_env(cls) -> "PostgresConfig":
        """Load PostgreSQL configuration from environment variables"""
        return cls(
            host=os.getenv("POSTGRES_HOST", "localhost"),
            port=int(os.getenv("POSTGRES_PORT", "5432")),
            database=os.getenv("POSTGRES_DB", "novax"),
            user=os.getenv("POSTGRES_USER", "novax_user"),
            password=os.getenv("POSTGRES_PASSWORD", "novax_password"),
        )


@dataclass
class SignalConfig:
    """Trading signal threshold configuration"""

    buy_confidence_threshold: float
    sell_confidence_threshold: float

    @classmethod
    def from_env(cls) -> "SignalConfig":
        """Load signal configuration from environment variables"""
        return cls(
            buy_confidence_threshold=float(os.getenv("BUY_CONFIDENCE_THRESHOLD", "0.65")),
            sell_confidence_threshold=float(os.getenv("SELL_CONFIDENCE_THRESHOLD", "0.65")),
        )


@dataclass
class StrategyConfig:
    """Strategy configuration"""

    strategies: dict

    @classmethod
    def from_env(cls) -> "StrategyConfig":
        """Load strategy configuration from environment or defaults"""
        # Default configuration for strategies
        default_strategies = {
            "ema_trend": {
                "enabled": True,
                "ema_fast": 9,
                "ema_slow": 21,
                "ema_trend": 200,
            },
            "smc": {"enabled": True, "swing_lookback": 5},
            "mean_reversion": {
                "enabled": True,
                "rsi_period": 14,
                "bb_length": 20,
                "bb_std": 2.0,
                "rsi_overbought": 70,
                "rsi_oversold": 30,
            },
            "asian_range": {"enabled": True},
            "supply_demand": {"enabled": True, "lookback": 50},
        }
        return cls(strategies=default_strategies)


@dataclass
class AppConfig:
    """Main application configuration"""

    app_name: str
    environment: str
    log_level: str
    log_file: str

    @classmethod
    def from_env(cls) -> "AppConfig":
        """Load application configuration from environment variables"""
        return cls(
            app_name=os.getenv("APP_NAME", "Novax Trading Bot"),
            environment=os.getenv("ENVIRONMENT", "production"),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            log_file=os.getenv("LOG_FILE", "logs/novax.log"),
        )


class Config:
    """Master configuration class combining all config sections"""

    def __init__(self):
        """Initialize all configuration sections"""
        self.app = AppConfig.from_env()
        self.telegram = TelegramConfig.from_env()
        self.apis = APIConfig.from_env()
        self.redis = RedisConfig.from_env()
        self.trading = TradingConfig.from_env()
        self.model = ModelConfig.from_env()
        self.indicators = IndicatorConfig.from_env()
        self.signals = SignalConfig.from_env()
        self.signal_logger = SignalLoggerConfig.from_env()
        self.postgres = PostgresConfig.from_env()
        self.strategies = StrategyConfig.from_env()

    def validate(self) -> bool:
        """
        Validate all configuration settings
        Returns True if valid, raises ValueError if invalid
        """
        # Validate timeframe
        valid_timeframes = ["1m", "3m", "5m", "15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d", "3d", "1w", "1M"]
        if self.trading.timeframe not in valid_timeframes:
            raise ValueError(f"Invalid timeframe: {self.trading.timeframe}")

        # Validate thresholds
        if not (0 <= self.model.prediction_threshold <= 1):
            raise ValueError("prediction_threshold must be between 0 and 1")

        if not (0 <= self.signals.buy_confidence_threshold <= 1):
            raise ValueError("buy_confidence_threshold must be between 0 and 1")

        if not (0 <= self.signals.sell_confidence_threshold <= 1):
            raise ValueError("sell_confidence_threshold must be between 0 and 1")

        return True


# Global configuration instance
config = Config()
