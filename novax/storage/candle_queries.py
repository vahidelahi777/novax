"""
Database Query Helpers for Strategy Worker

Provides convenient functions for querying market_data candles
from the database using SQLAlchemy.
"""

import pandas as pd
from datetime import datetime, timedelta
from typing import Optional, List
from sqlalchemy import text, and_
from sqlalchemy.orm import Session
import logging

logger = logging.getLogger(__name__)


def query_candles_raw(
    session: Session,
    symbol: str,
    timeframe: str,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    limit: Optional[int] = None
) -> pd.DataFrame:
    """
    Query candles from market_data table using raw SQL
    
    Args:
        session: SQLAlchemy session
        symbol: Symbol name (e.g., "XAU/USD")
        timeframe: Timeframe (e.g., "1m", "5m", "15m", "1h")
        start_time: Optional start datetime
        end_time: Optional end datetime
        limit: Optional limit on number of candles
        
    Returns:
        DataFrame with columns: timestamp, open, high, low, close, volume
    """
    # Build query
    query = """
        SELECT 
            timestamp,
            open_price as open,
            high_price as high,
            low_price as low,
            close_price as close,
            volume
        FROM market_data
        WHERE symbol = :symbol
          AND timeframe = :timeframe
    """
    
    params = {"symbol": symbol, "timeframe": timeframe}
    
    if start_time:
        query += " AND timestamp >= :start_time"
        params["start_time"] = start_time
    
    if end_time:
        query += " AND timestamp <= :end_time"
        params["end_time"] = end_time
    
    query += " ORDER BY timestamp ASC"
    
    if limit:
        query += " LIMIT :limit"
        params["limit"] = limit
    
    # Execute query
    result = session.execute(text(query), params)
    rows = result.fetchall()
    
    if not rows:
        logger.warning(f"No candles found for {symbol} {timeframe}")
        return pd.DataFrame()
    
    # Convert to DataFrame
    df = pd.DataFrame(rows, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df = df.set_index('timestamp')
    
    # Convert to float
    for col in ['open', 'high', 'low', 'close', 'volume']:
        df[col] = df[col].astype(float)
    
    logger.info(f"✅ Loaded {len(df)} candles for {symbol} {timeframe}")
    return df


def query_latest_candles(
    session: Session,
    symbol: str,
    timeframe: str,
    count: int = 200
) -> pd.DataFrame:
    """
    Query the latest N candles for a symbol/timeframe
    
    Args:
        session: SQLAlchemy session
        symbol: Symbol name
        timeframe: Timeframe
        count: Number of latest candles to fetch
        
    Returns:
        DataFrame with OHLCV data
    """
    query = """
        SELECT 
            timestamp,
            open_price as open,
            high_price as high,
            low_price as low,
            close_price as close,
            volume
        FROM market_data
        WHERE symbol = :symbol
          AND timeframe = :timeframe
        ORDER BY timestamp DESC
        LIMIT :count
    """
    
    result = session.execute(
        text(query),
        {"symbol": symbol, "timeframe": timeframe, "count": count}
    )
    rows = result.fetchall()
    
    if not rows:
        logger.warning(f"No candles found for {symbol} {timeframe}")
        return pd.DataFrame()
    
    # Convert to DataFrame
    df = pd.DataFrame(rows, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    
    # Convert to float
    for col in ['open', 'high', 'low', 'close', 'volume']:
        df[col] = df[col].astype(float)
    
    # Sort ascending (oldest first)
    df = df.sort_values('timestamp').reset_index(drop=True)
    
    logger.info(f"✅ Loaded latest {len(df)} candles for {symbol} {timeframe}")
    return df


def query_candles_daterange(
    session: Session,
    symbol: str,
    timeframe: str,
    start_date: str,
    end_date: str
) -> pd.DataFrame:
    """
    Query candles for a specific date range
    
    Args:
        session: SQLAlchemy session
        symbol: Symbol name
        timeframe: Timeframe
        start_date: Start date string (YYYY-MM-DD)
        end_date: End date string (YYYY-MM-DD)
        
    Returns:
        DataFrame with OHLCV data
    """
    start_dt = datetime.strptime(start_date, "%Y-%m-%d")
    end_dt = datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)  # Include end date
    
    return query_candles_raw(
        session=session,
        symbol=symbol,
        timeframe=timeframe,
        start_time=start_dt,
        end_time=end_dt
    )


def get_candle_count(
    session: Session,
    symbol: str,
    timeframe: str
) -> int:
    """
    Get total count of candles for symbol/timeframe
    
    Args:
        session: SQLAlchemy session
        symbol: Symbol name
        timeframe: Timeframe
        
    Returns:
        Count of candles
    """
    query = """
        SELECT COUNT(*) as count
        FROM market_data
        WHERE symbol = :symbol
          AND timeframe = :timeframe
    """
    
    result = session.execute(
        text(query),
        {"symbol": symbol, "timeframe": timeframe}
    )
    row = result.fetchone()
    return row[0] if row else 0


def get_latest_timestamp(
    session: Session,
    symbol: str,
    timeframe: str
) -> Optional[datetime]:
    """
    Get the latest timestamp for symbol/timeframe
    
    Args:
        session: SQLAlchemy session
        symbol: Symbol name
        timeframe: Timeframe
        
    Returns:
        Latest timestamp or None
    """
    query = """
        SELECT MAX(timestamp) as latest
        FROM market_data
        WHERE symbol = :symbol
          AND timeframe = :timeframe
    """
    
    result = session.execute(
        text(query),
        {"symbol": symbol, "timeframe": timeframe}
    )
    row = result.fetchone()
    return row[0] if row and row[0] else None


def get_available_symbols(session: Session) -> List[str]:
    """
    Get list of available symbols in market_data
    
    Args:
        session: SQLAlchemy session
        
    Returns:
        List of symbol names
    """
    query = "SELECT DISTINCT symbol FROM market_data ORDER BY symbol"
    result = session.execute(text(query))
    return [row[0] for row in result.fetchall()]


def get_available_timeframes(session: Session, symbol: str) -> List[str]:
    """
    Get list of available timeframes for a symbol
    
    Args:
        session: SQLAlchemy session
        symbol: Symbol name
        
    Returns:
        List of timeframe strings
    """
    query = """
        SELECT DISTINCT timeframe 
        FROM market_data 
        WHERE symbol = :symbol 
        ORDER BY timeframe
    """
    result = session.execute(text(query), {"symbol": symbol})
    return [row[0] for row in result.fetchall()]


def ensure_symbol_and_timeframes_exist(
    session: Session,
    symbol_name: str,
    timeframe_names: List[str]
) -> tuple:
    """
    Ensure Symbol and Timeframe records exist in database
    Returns (symbol_model, timeframe_models_dict)
    
    Args:
        session: SQLAlchemy session
        symbol_name: Symbol name (e.g., "XAU/USD")
        timeframe_names: List of timeframe names (e.g., ["1m", "5m", "15m", "1h"])
        
    Returns:
        Tuple of (Symbol model, dict of {timeframe_name: Timeframe model})
    """
    from novax.storage.models import Symbol, Timeframe, SymbolType
    
    # Get or create Symbol
    symbol = session.query(Symbol).filter_by(name=symbol_name).first()
    if not symbol:
        logger.info(f"Creating Symbol: {symbol_name}")
        symbol = Symbol(
            name=symbol_name,
            type=SymbolType.METAL if "XAU" in symbol_name or "XAG" in symbol_name else SymbolType.FOREX,
            description=f"Auto-created for {symbol_name}",
            is_active=True
        )
        session.add(symbol)
        session.commit()
    
    # Timeframe seconds mapping
    timeframe_seconds = {
        "1m": 60,
        "5m": 300,
        "15m": 900,
        "1h": 3600,
        "4h": 14400,
        "1d": 86400
    }
    
    # Get or create Timeframes
    timeframe_models = {}
    for tf_name in timeframe_names:
        tf = session.query(Timeframe).filter_by(name=tf_name).first()
        if not tf:
            logger.info(f"Creating Timeframe: {tf_name}")
            tf = Timeframe(
                name=tf_name,
                seconds=timeframe_seconds.get(tf_name, 60),
                display_name=f"{tf_name.upper()}",
                is_active=True
            )
            session.add(tf)
            session.commit()
        timeframe_models[tf_name] = tf
    
    return symbol, timeframe_models
