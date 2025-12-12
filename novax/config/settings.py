"""
Configuration Management for SMC Trading System
Loads settings from YAML and environment variables
"""

import os
import yaml
from dataclasses import dataclass, field
from typing import Dict, Any, Optional
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


@dataclass
class DatabaseConfig:
    """PostgreSQL database configuration"""
    host: str = "localhost"
    port: int = 5432
    database: str = "novax_v2"
    user: str = "novax"
    password: str = ""
    pool_size: int = 10
    
    @classmethod
    def from_env(cls) -> 'DatabaseConfig':
        return cls(
            host=os.getenv("DB_HOST") or os.getenv("DATABASE_HOST") or os.getenv("POSTGRES_HOST", "localhost"),
            port=int(os.getenv("DB_PORT") or os.getenv("DATABASE_PORT") or os.getenv("POSTGRES_PORT", "5432")),
            database=os.getenv("DB_NAME") or os.getenv("DATABASE_NAME") or os.getenv("POSTGRES_DB", "novax_v2"),
            user=os.getenv("DB_USER") or os.getenv("DATABASE_USER") or os.getenv("POSTGRES_USER", "novax"),
            password=os.getenv("DB_PASSWORD") or os.getenv("DATABASE_PASSWORD") or os.getenv("POSTGRES_PASSWORD", ""),
            pool_size=int(os.getenv("DB_POOL_SIZE", "10"))
        )


@dataclass
class RedisConfig:
    """Redis cache configuration"""
    host: str = "localhost"
    port: int = 6379
    db: int = 0
    password: Optional[str] = None
    enabled: bool = True
    ttl_seconds: int = 3600
    
    @classmethod
    def from_env(cls) -> 'RedisConfig':
        return cls(
            host=os.getenv("REDIS_HOST", "localhost"),
            port=int(os.getenv("REDIS_PORT", "6379")),
            db=int(os.getenv("REDIS_DB", "0")),
            password=os.getenv("REDIS_PASSWORD"),
            enabled=os.getenv("REDIS_ENABLED", "true").lower() == "true",
            ttl_seconds=int(os.getenv("REDIS_TTL", "3600"))
        )


@dataclass
class TelegramConfig:
    """Telegram bot configuration"""
    bot_token: str = ""
    chat_id: str = ""
    startup_chat_id: str = ""
    enabled: bool = True
    
    @classmethod
    def from_env(cls) -> 'TelegramConfig':
        return cls(
            bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
            chat_id=os.getenv("TELEGRAM_CHAT_ID", ""),
            startup_chat_id=os.getenv("TELEGRAM_STARTUP_CHAT_ID", ""),
            enabled=os.getenv("TELEGRAM_ENABLED", "true").lower() == "true"
        )


@dataclass
class ExchangeConfig:
    """Exchange API configuration"""
    exchange_name: str = "binance"
    api_key: str = ""
    api_secret: str = ""
    testnet: bool = True
    rate_limit: int = 1200
    
    @classmethod
    def from_env(cls) -> 'ExchangeConfig':
        return cls(
            exchange_name=os.getenv("EXCHANGE_NAME", "binance"),
            api_key=os.getenv("EXCHANGE_API_KEY", ""),
            api_secret=os.getenv("EXCHANGE_API_SECRET", ""),
            testnet=os.getenv("EXCHANGE_TESTNET", "true").lower() == "true",
            rate_limit=int(os.getenv("EXCHANGE_RATE_LIMIT", "1200"))
        )


@dataclass
class MarketDataConfig:
    """Market data feed configuration"""
    provider: str = "twelvedata"
    api_key: str = ""
    fallback_api_keys: list = field(default_factory=list)
    use_websocket: bool = True
    cache_candles: bool = True
    
    @classmethod
    def from_env(cls) -> 'MarketDataConfig':
        # Get primary key
        primary_key = os.getenv("TWELVE_DATA_API_KEY") or os.getenv("DATA_API_KEY", "")
        
        # Get fallback keys (comma-separated)
        fallback_keys = []
        fallback_str = os.getenv("TWELVE_DATA_FALLBACK_KEYS", "")
        if fallback_str:
            fallback_keys = [k.strip() for k in fallback_str.split(",") if k.strip()]
        
        return cls(
            provider=os.getenv("DATA_PROVIDER", "twelvedata"),
            api_key=primary_key,
            fallback_api_keys=fallback_keys,
            use_websocket=os.getenv("USE_WEBSOCKET", "true").lower() == "true",
            cache_candles=os.getenv("CACHE_CANDLES", "true").lower() == "true"
        )


@dataclass
class SMCConfig:
    """Smart Money Concepts strategy configuration"""
    # Swing Detection
    swing_lookback: int = 5
    swing_strength: int = 2
    
    # Timeframes
    htf_timeframe: str = "1h"  # Higher timeframe for trend
    ltf_timeframe: str = "5min"  # Lower timeframe for entry
    
    # Order Block Settings
    ob_lookback_candles: int = 50
    ob_min_impulse_pips: float = 20.0
    ob_max_age_candles: int = 100
    ob_buffer_percent: float = 0.1  # 0.1% buffer for zone entry
    
    # BOS Settings
    bos_min_strength: float = 10.0  # Minimum pips for BOS
    require_impulse: bool = True
    
    # Signal Requirements
    require_rejection: bool = True
    require_ltf_bos: bool = True
    require_htf_alignment: bool = True
    min_confidence_score: float = 60.0
    
    # Risk Management
    risk_per_trade: float = 1.0  # %
    min_rr_ratio: float = 2.0
    default_tp_r: list = field(default_factory=lambda: [1.0, 2.0, 3.0])
    use_break_even: bool = True
    break_even_at_r: float = 1.0
    use_trailing_stop: bool = True
    
    # Filters
    max_spread_pips: float = 5.0
    trading_hours_start: str = "00:00"
    trading_hours_end: str = "23:59"
    avoid_news_events: bool = True
    
    def __post_init__(self):
        """Validate configuration"""
        if self.risk_per_trade <= 0 or self.risk_per_trade > 5:
            raise ValueError("risk_per_trade must be between 0 and 5")
        if self.min_rr_ratio < 1.0:
            raise ValueError("min_rr_ratio must be >= 1.0")


@dataclass
class SystemConfig:
    """Main system configuration"""
    # Sub-configurations
    database: DatabaseConfig = field(default_factory=DatabaseConfig.from_env)
    redis: RedisConfig = field(default_factory=RedisConfig.from_env)
    telegram: TelegramConfig = field(default_factory=TelegramConfig.from_env)
    exchange: ExchangeConfig = field(default_factory=ExchangeConfig.from_env)
    market_data: MarketDataConfig = field(default_factory=MarketDataConfig.from_env)
    smc: SMCConfig = field(default_factory=SMCConfig)
    
    # Trading Settings
    symbols: list = field(default_factory=lambda: ["XAU/USD"])
    mode: str = "live"  # live, paper, backtest
    
    # Logging
    log_level: str = "INFO"
    log_to_file: bool = True
    log_file_path: str = "logs/novax_v2.log"
    
    # Performance
    enable_async: bool = True
    worker_threads: int = 4


def load_config_from_yaml(file_path: str = "config_v2.yml") -> Dict[str, Any]:
    """Load configuration from YAML file"""
    try:
        config_path = Path(file_path)
        if not config_path.exists():
            print(f"Warning: {file_path} not found. Using defaults.")
            return {}
        
        with open(config_path, 'r') as f:
            return yaml.safe_load(f) or {}
    except Exception as e:
        print(f"Error loading config from {file_path}: {e}")
        return {}


def create_system_config(yaml_path: str = "config_v2.yml") -> SystemConfig:
    """
    Create complete system configuration from YAML + ENV variables
    ENV variables take precedence over YAML settings
    """
    # Load YAML config
    yaml_config = load_config_from_yaml(yaml_path)
    
    # Create system config with defaults
    config = SystemConfig()
    
    # Override with YAML settings
    if "smc" in yaml_config:
        smc_dict = yaml_config["smc"]
        for key, value in smc_dict.items():
            if hasattr(config.smc, key):
                setattr(config.smc, key, value)
    
    if "symbols" in yaml_config:
        config.symbols = yaml_config["symbols"]
    
    if "mode" in yaml_config:
        config.mode = yaml_config["mode"]
    
    # Logging settings
    config.log_level = os.getenv("LOG_LEVEL", yaml_config.get("log_level", "INFO"))
    
    return config


# Singleton instance
_config: Optional[SystemConfig] = None


def get_config() -> SystemConfig:
    """Get or create the global configuration instance"""
    global _config
    if _config is None:
        _config = create_system_config()
    return _config


def reload_config(yaml_path: str = "config_v2.yml") -> SystemConfig:
    """Reload configuration from file"""
    global _config
    _config = create_system_config(yaml_path)
    return _config
