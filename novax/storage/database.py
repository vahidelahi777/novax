"""
PostgreSQL Database Manager
Stores signals, trades, and performance metrics
"""

import psycopg2
from psycopg2 import pool, extras
from typing import Dict, List, Optional, Any
from datetime import datetime
import logging
import json

from ..core.types import TradingSignal, Trade, TradeStatus, SignalSide
from ..config.settings import DatabaseConfig

logger = logging.getLogger(__name__)


class DatabaseManager:
    """
    PostgreSQL database manager for production data
    
    Tables:
    - signals: Trading signals generated
    - trades: Executed trades
    - performance: Daily/monthly performance metrics
    - system_logs: System events and errors
    """
    
    def __init__(self, config: DatabaseConfig):
        """
        Args:
            config: Database configuration
        """
        self.config = config
        self.connection_pool = None
        self._initialize_pool()
    
    def _initialize_pool(self):
        """Initialize connection pool"""
        try:
            self.connection_pool = psycopg2.pool.SimpleConnectionPool(
                minconn=1,
                maxconn=self.config.pool_size,
                host=self.config.host,
                port=self.config.port,
                database=self.config.database,
                user=self.config.user,
                password=self.config.password
            )
            
            logger.info(f"✅ Database pool initialized: {self.config.host}:{self.config.port}/{self.config.database}")
            
            # Create tables if they don't exist
            self._create_tables()
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize database pool: {e}")
            raise
    
    def _get_connection(self):
        """Get connection from pool"""
        return self.connection_pool.getconn()
    
    def _return_connection(self, conn):
        """Return connection to pool"""
        self.connection_pool.putconn(conn)
    
    def _create_tables(self):
        """Create database tables if they don't exist"""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            
            # Signals table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS signals (
                    id SERIAL PRIMARY KEY,
                    signal_id VARCHAR(50) UNIQUE NOT NULL,
                    symbol VARCHAR(20) NOT NULL,
                    side VARCHAR(10) NOT NULL,
                    entry_price DECIMAL(12, 6) NOT NULL,
                    stop_loss DECIMAL(12, 6) NOT NULL,
                    take_profit_1 DECIMAL(12, 6),
                    take_profit_2 DECIMAL(12, 6),
                    take_profit_3 DECIMAL(12, 6),
                    confidence_score DECIMAL(5, 2),
                    htf_timeframe VARCHAR(10),
                    ltf_timeframe VARCHAR(10),
                    htf_trend VARCHAR(20),
                    order_block_type VARCHAR(20),
                    risk_reward_ratio DECIMAL(5, 2),
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    metadata JSONB
                )
            """)
            
            # Trades table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS trades (
                    id SERIAL PRIMARY KEY,
                    trade_id VARCHAR(50) UNIQUE NOT NULL,
                    signal_id VARCHAR(50) REFERENCES signals(signal_id),
                    symbol VARCHAR(20) NOT NULL,
                    side VARCHAR(10) NOT NULL,
                    status VARCHAR(20) NOT NULL,
                    entry_price DECIMAL(12, 6) NOT NULL,
                    entry_time TIMESTAMP NOT NULL,
                    exit_price DECIMAL(12, 6),
                    exit_time TIMESTAMP,
                    stop_loss DECIMAL(12, 6) NOT NULL,
                    position_size DECIMAL(12, 6) NOT NULL,
                    pnl DECIMAL(12, 6),
                    pnl_percent DECIMAL(8, 4),
                    commission DECIMAL(10, 4),
                    duration_minutes INTEGER,
                    exit_reason VARCHAR(50),
                    notes TEXT,
                    metadata JSONB,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Performance table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS performance (
                    id SERIAL PRIMARY KEY,
                    date DATE NOT NULL UNIQUE,
                    starting_balance DECIMAL(12, 2) NOT NULL,
                    ending_balance DECIMAL(12, 2) NOT NULL,
                    total_trades INTEGER DEFAULT 0,
                    winning_trades INTEGER DEFAULT 0,
                    losing_trades INTEGER DEFAULT 0,
                    total_pnl DECIMAL(12, 2) DEFAULT 0,
                    win_rate DECIMAL(5, 2) DEFAULT 0,
                    profit_factor DECIMAL(8, 4) DEFAULT 0,
                    max_drawdown_percent DECIMAL(5, 2) DEFAULT 0,
                    sharpe_ratio DECIMAL(8, 4) DEFAULT 0,
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # System logs table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS system_logs (
                    id SERIAL PRIMARY KEY,
                    level VARCHAR(20) NOT NULL,
                    component VARCHAR(50) NOT NULL,
                    message TEXT NOT NULL,
                    error_details TEXT,
                    metadata JSONB,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create indices
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_signals_symbol ON signals(symbol);
                CREATE INDEX IF NOT EXISTS idx_signals_created_at ON signals(created_at);
                CREATE INDEX IF NOT EXISTS idx_trades_status ON trades(status);
                CREATE INDEX IF NOT EXISTS idx_trades_entry_time ON trades(entry_time);
                CREATE INDEX IF NOT EXISTS idx_performance_date ON performance(date);
                CREATE INDEX IF NOT EXISTS idx_system_logs_level ON system_logs(level);
            """)
            
            conn.commit()
            logger.info("✅ Database tables created/verified")
            
        except Exception as e:
            logger.error(f"❌ Error creating tables: {e}")
            conn.rollback()
            raise
        finally:
            cursor.close()
            self._return_connection(conn)
    
    def save_candles(self, symbol: str, timeframe: str, candles: List[Dict]) -> bool:
        """
        Save candle data for ML training
        
        Args:
            symbol: Trading symbol
            timeframe: Timeframe (15min, 1h, etc)
            candles: List of candle dicts with OHLC
            
        Returns:
            True if successful
        """
        if not candles:
            return False
        
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            # Insert or update candles
            for candle in candles:
                cursor.execute("""
                    INSERT INTO market_data (
                        symbol, timeframe, timestamp,
                        open_price, high_price, low_price, close_price, volume
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (symbol, timestamp, timeframe) 
                    DO UPDATE SET
                        open_price = EXCLUDED.open_price,
                        high_price = EXCLUDED.high_price,
                        low_price = EXCLUDED.low_price,
                        close_price = EXCLUDED.close_price,
                        volume = EXCLUDED.volume
                """, (
                    symbol,
                    timeframe,
                    candle.get('timestamp'),
                    float(candle.get('open', 0)),
                    float(candle.get('high', 0)),
                    float(candle.get('low', 0)),
                    float(candle.get('close', 0)),
                    float(candle.get('volume', 0))
                ))
            
            conn.commit()
            logger.debug(f"✅ Saved {len(candles)} candles: {symbol} {timeframe}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error saving candles: {e}")
            conn.rollback()
            return False
        finally:
            cursor.close()
            self._return_connection(conn)
    
    def save_signal(self, signal: TradingSignal) -> bool:
        """
        Save trading signal to database
        
        Args:
            signal: TradingSignal object
            
        Returns:
            True if successful
        """
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO signals (
                    signal_id, symbol, side, entry_price, stop_loss,
                    take_profit_1, take_profit_2, take_profit_3,
                    confidence_score, htf_timeframe, ltf_timeframe,
                    htf_trend, order_block_type, risk_reward_ratio, notes, metadata
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (signal_id) DO UPDATE SET
                    confidence_score = EXCLUDED.confidence_score,
                    notes = EXCLUDED.notes,
                    metadata = EXCLUDED.metadata
            """, (
                signal.signal_id,
                signal.symbol,
                signal.side.value,
                float(signal.entry_price),
                float(signal.stop_loss),
                float(signal.take_profits[0]) if len(signal.take_profits) > 0 else None,
                float(signal.take_profits[1]) if len(signal.take_profits) > 1 else None,
                float(signal.take_profits[2]) if len(signal.take_profits) > 2 else None,
                float(signal.confidence_score),
                signal.htf_timeframe.value,
                signal.ltf_timeframe.value,
                signal.htf_trend.value,
                signal.order_block_type.value if signal.order_block_type else None,
                float(signal.risk_reward_ratio),
                signal.notes,
                json.dumps(signal.metadata)
            ))
            
            conn.commit()
            logger.info(f"✅ Signal saved: {signal.signal_id}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error saving signal: {e}")
            conn.rollback()
            return False
        finally:
            cursor.close()
            self._return_connection(conn)
    
    def save_trade(self, trade: Trade) -> bool:
        """
        Save trade to database
        
        Args:
            trade: Trade object
            
        Returns:
            True if successful
        """
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO trades (
                    trade_id, signal_id, symbol, side, status,
                    entry_price, entry_time, exit_price, exit_time,
                    stop_loss, position_size, pnl, pnl_percent,
                    commission, duration_minutes, exit_reason, notes, metadata
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (trade_id) DO UPDATE SET
                    status = EXCLUDED.status,
                    exit_price = EXCLUDED.exit_price,
                    exit_time = EXCLUDED.exit_time,
                    pnl = EXCLUDED.pnl,
                    pnl_percent = EXCLUDED.pnl_percent,
                    duration_minutes = EXCLUDED.duration_minutes,
                    exit_reason = EXCLUDED.exit_reason,
                    notes = EXCLUDED.notes,
                    metadata = EXCLUDED.metadata,
                    updated_at = CURRENT_TIMESTAMP
            """, (
                trade.trade_id,
                trade.signal.signal_id,
                trade.signal.symbol,
                trade.signal.side.value,
                trade.status.value,
                float(trade.entry_price_actual) if trade.entry_price_actual else float(trade.signal.entry_price),
                trade.entry_time,
                float(trade.exit_price) if trade.exit_price else None,
                trade.exit_time,
                float(trade.stop_loss_current),
                float(trade.position_size),
                float(trade.pnl) if trade.pnl else None,
                float(trade.pnl_percent) if trade.pnl_percent else None,
                float(trade.commission) if trade.commission else 0.0,
                trade.duration_minutes,
                trade.exit_reason,
                trade.notes,
                json.dumps(trade.metadata)
            ))
            
            conn.commit()
            logger.info(f"✅ Trade saved: {trade.trade_id} ({trade.status.value})")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error saving trade: {e}")
            conn.rollback()
            return False
        finally:
            cursor.close()
            self._return_connection(conn)
    
    def get_active_trades(self) -> List[Dict]:
        """Get all active trades"""
        conn = self._get_connection()
        try:
            cursor = conn.cursor(cursor_factory=extras.RealDictCursor)
            
            cursor.execute("""
                SELECT * FROM trades
                WHERE status = 'open'
                ORDER BY entry_time DESC
            """)
            
            trades = cursor.fetchall()
            return [dict(trade) for trade in trades]
            
        except Exception as e:
            logger.error(f"Error fetching active trades: {e}")
            return []
        finally:
            cursor.close()
            self._return_connection(conn)
    
    def get_recent_signals(self, limit: int = 10) -> List[Dict]:
        """Get recent signals"""
        conn = self._get_connection()
        try:
            cursor = conn.cursor(cursor_factory=extras.RealDictCursor)
            
            cursor.execute("""
                SELECT * FROM signals
                ORDER BY created_at DESC
                LIMIT %s
            """, (limit,))
            
            signals = cursor.fetchall()
            return [dict(signal) for signal in signals]
            
        except Exception as e:
            logger.error(f"Error fetching recent signals: {e}")
            return []
        finally:
            cursor.close()
            self._return_connection(conn)
    
    def log_system_event(
        self,
        level: str,
        component: str,
        message: str,
        error_details: Optional[str] = None,
        metadata: Optional[Dict] = None
    ):
        """Log system event"""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO system_logs (level, component, message, error_details, metadata)
                VALUES (%s, %s, %s, %s, %s)
            """, (
                level,
                component,
                message,
                error_details,
                json.dumps(metadata) if metadata else None
            ))
            
            conn.commit()
            
        except Exception as e:
            logger.error(f"Error logging system event: {e}")
            conn.rollback()
        finally:
            cursor.close()
            self._return_connection(conn)
    
    def close(self):
        """Close database connection pool"""
        if self.connection_pool:
            self.connection_pool.closeall()
            logger.info("✅ Database connections closed")
