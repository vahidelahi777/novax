"""
PostgreSQL Database Manager for Novax Trading Bot
Handles all database operations for signals, market data, and ML models
"""

import logging
from typing import Dict, Optional, Any
from datetime import datetime, date
from decimal import Decimal
import json

import pandas as pd
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Numeric, Text, Date, ForeignKey, Index, func, case, UniqueConstraint
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
from sqlalchemy.pool import QueuePool

logger = logging.getLogger(__name__)

Base = declarative_base()


class Signal(Base):
    """Trading signal database model"""

    __tablename__ = "signals"

    id = Column(Integer, primary_key=True)
    signal_id = Column(String(64), unique=True, nullable=False, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    entry_time = Column(DateTime, nullable=False, index=True)
    entry_price = Column(Numeric(20, 8), nullable=False)
    stop_loss = Column(Numeric(20, 8))
    target1 = Column(Numeric(20, 8))
    target2 = Column(Numeric(20, 8))
    signal_type = Column(String(10))
    confidence = Column(String(10))
    message_id = Column(String(50))
    outcome = Column(String(10), index=True)
    close_time = Column(DateTime)
    close_price = Column(Numeric(20, 8))
    duration = Column(Integer)
    reason = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationship
    events = relationship("SignalEvent", back_populates="signal", cascade="all, delete-orphan")


class SignalEvent(Base):
    """Signal event history database model"""

    __tablename__ = "signal_events"

    id = Column(Integer, primary_key=True)
    signal_id = Column(String(64), ForeignKey("signals.signal_id", ondelete="CASCADE"), nullable=False, index=True)
    event_ts = Column(DateTime, nullable=False)
    outcome = Column(String(10))
    close_time = Column(DateTime)
    close_price = Column(Numeric(20, 8))
    duration = Column(Integer)
    reason = Column(Text)
    hit_target = Column(String(10))
    max_reached_pct = Column(Numeric(10, 4))
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationship
    signal = relationship("Signal", back_populates="events")


class MarketData(Base):
    """Market data OHLCV database model"""

    __tablename__ = "market_data"

    id = Column(Integer, primary_key=True)
    symbol = Column(String(20), nullable=False)
    timestamp = Column(DateTime, nullable=False)
    open_price = Column(Numeric(20, 8), nullable=False)
    high_price = Column(Numeric(20, 8), nullable=False)
    low_price = Column(Numeric(20, 8), nullable=False)
    close_price = Column(Numeric(20, 8), nullable=False)
    volume = Column(Numeric(20, 8))
    timeframe = Column(String(10), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_market_data_symbol_timestamp", "symbol", "timestamp"),
        UniqueConstraint("symbol", "timeframe", "timestamp", name="uq_market_data_symbol_timeframe_timestamp"),
    )


class TradingPerformance(Base):
    """Trading performance analytics database model"""

    __tablename__ = "trading_performance"

    id = Column(Integer, primary_key=True)
    date = Column(Date, nullable=False, unique=True, index=True)
    total_signals = Column(Integer, default=0)
    winning_signals = Column(Integer, default=0)
    losing_signals = Column(Integer, default=0)
    win_rate = Column(Numeric(5, 2))
    total_pnl = Column(Numeric(20, 8), default=0)
    avg_win = Column(Numeric(20, 8))
    avg_loss = Column(Numeric(20, 8))
    max_drawdown = Column(Numeric(20, 8))
    sharpe_ratio = Column(Numeric(10, 4))
    created_at = Column(DateTime, default=datetime.utcnow)


class MLModelPrediction(Base):
    """ML model predictions database model"""

    __tablename__ = "ml_predictions"

    id = Column(Integer, primary_key=True)
    signal_id = Column(String(64))
    model_version_id = Column(Integer, ForeignKey("ml_models.id"))
    prediction_score = Column(Numeric(5, 4))
    prediction_class = Column(String(10))
    confidence = Column(Numeric(5, 4))
    features_used = Column(Text)  # JSON string
    created_at = Column(DateTime, default=datetime.utcnow)


class DatabaseManager:
    def get_last_market_data_timestamp(self, symbol: str, timeframe: str):
        """Get the latest timestamp for a symbol/timeframe in market_data."""
        try:
            with self.get_session() as session:
                result = session.query(MarketData.timestamp).filter_by(symbol=symbol, timeframe=timeframe).order_by(MarketData.timestamp.desc()).first()
                if not result:
                    return None
                ts = result[0]
                # Normalize to naive datetime (UTC assumed)
                try:
                    import pandas as _pd

                    ts_pd = _pd.to_datetime(ts)
                    if getattr(ts_pd, "tzinfo", None) is not None:
                        ts_pd = ts_pd.tz_convert(None)
                    return ts_pd
                except Exception:
                    return ts
        except Exception as e:
            logger.error(f"Failed to get last market_data timestamp: {e}")
            return None
    """PostgreSQL database manager for Novax"""

    def __init__(
        self,
        host: str = "localhost",
        port: int = 5432,
        database: str = "novax",
        user: str = "novax_user",
        password: str = "novax_password",
    ):
        self.database_url = f"postgresql://{user}:{password}@{host}:{port}/{database}"
        self.engine = create_engine(
            self.database_url, poolclass=QueuePool, pool_size=10, max_overflow=20, pool_timeout=30, pool_recycle=3600
        )
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)

        # Create tables
        Base.metadata.create_all(bind=self.engine)
        logger.info("Database tables created/verified")

    def get_session(self) -> Session:
        """Get database session"""
        return self.SessionLocal()

    def save_signal(self, signal_data: Dict[str, Any]) -> Optional[str]:
        """Save trading signal to database"""
        try:
            with self.get_session() as session:
                # Check if signal already exists
                existing = session.query(Signal).filter_by(signal_id=signal_data["signal_id"]).first()
                if existing:
                    logger.warning(f"Signal {signal_data['signal_id']} already exists")
                    return signal_data["signal_id"]

                signal = Signal(
                    signal_id=signal_data["signal_id"],
                    symbol=signal_data["symbol"],
                    entry_time=pd.to_datetime(signal_data["entry_time"]),
                    entry_price=Decimal(str(signal_data["entry_price"])),
                    stop_loss=Decimal(str(signal_data.get("stop_loss"))) if signal_data.get("stop_loss") else None,
                    target1=Decimal(str(signal_data.get("target1"))) if signal_data.get("target1") else None,
                    target2=Decimal(str(signal_data.get("target2"))) if signal_data.get("target2") else None,
                    signal_type=signal_data.get("signal_type"),
                    confidence=signal_data.get("confidence"),
                    message_id=signal_data.get("message_id"),
                    outcome=signal_data.get("outcome"),
                )
                session.add(signal)
                session.commit()
                logger.info(f"Signal {signal.signal_id} saved to database")
                return signal.signal_id
        except Exception as e:
            logger.error(f"Failed to save signal: {e}")
            return None

    def update_signal_outcome(
        self,
        signal_id: str,
        outcome: str,
        close_time: str,
        close_price: float,
        duration: int,
        reason: str,
        hit_target: Optional[str] = None,
        max_reached_pct: Optional[float] = None,
    ) -> bool:
        """Update signal outcome and add event"""
        try:
            with self.get_session() as session:
                signal = session.query(Signal).filter_by(signal_id=signal_id).first()
                if not signal:
                    logger.warning(f"Signal {signal_id} not found")
                    return False

                # Update signal
                signal.outcome = outcome
                signal.close_time = pd.to_datetime(close_time)
                signal.close_price = Decimal(str(close_price))
                signal.duration = duration
                signal.reason = reason

                # Add event
                event = SignalEvent(
                    signal_id=signal_id,
                    event_ts=datetime.utcnow(),
                    outcome=outcome,
                    close_time=pd.to_datetime(close_time),
                    close_price=Decimal(str(close_price)),
                    duration=duration,
                    reason=reason,
                    hit_target=hit_target,
                    max_reached_pct=Decimal(str(max_reached_pct)) if max_reached_pct else None,
                )
                session.add(event)
                session.commit()
                logger.info(f"Signal {signal_id} outcome updated: {outcome}")
                return True
        except Exception as e:
            logger.error(f"Failed to update signal outcome: {e}")
            return False

    def save_market_data(self, symbol: str, df: pd.DataFrame, timeframe: str) -> bool:
        """Save market data to database, skipping duplicates (timestamp+symbol+timeframe)."""
        try:
            with self.get_session() as session:
                new_records = 0
                # Prepare list of row dicts and timezone-normalized timestamps
                rows = []
                for idx, row in df.iterrows():
                    if hasattr(idx, "timestamp"):
                        ts = pd.to_datetime(idx)
                    else:
                        ts = pd.to_datetime(idx)
                    try:
                        # Convert tz aware to naive for storage/comparison
                        if getattr(ts, "tzinfo", None) is not None:
                            ts = ts.tz_convert(None)
                    except Exception:
                        try:
                            ts = ts.tz_localize(None)
                        except Exception:
                            pass
                    rows.append(
                        {
                            "symbol": symbol,
                            "timestamp": ts,
                            "open_price": Decimal(str(row["open"])),
                            "high_price": Decimal(str(row["high"])),
                            "low_price": Decimal(str(row["low"])),
                            "close_price": Decimal(str(row["close"])),
                            "volume": Decimal(str(row["volume"])) if "volume" in row else None,
                            "timeframe": timeframe,
                        }
                    )
                # Build timestamp list from df (normalized to naive UTC)
                timestamps = []
                for idx, _ in df.iterrows():
                    if hasattr(idx, "timestamp"):
                        ts = pd.to_datetime(idx)
                    else:
                        ts = pd.to_datetime(idx)
                    # Normalize tz -> naive (UTC) for DB comparisons
                    try:
                        if getattr(ts, "tzinfo", None) is not None:
                            ts = ts.tz_convert(None)
                    except Exception:
                        # pandas returns Timestamp with tz-aware conversion method
                        try:
                            ts = ts.tz_localize(None)
                        except Exception:
                            pass
                    timestamps.append(ts)

                # Query existing timestamps in one go
                existing_rows = (
                    session.query(MarketData.timestamp)
                    .filter(MarketData.symbol == symbol, MarketData.timeframe == timeframe, MarketData.timestamp.in_(timestamps))
                    .all()
                )
                existing_ts_set = set([r[0] for r in existing_rows])

                # If using Postgres, bulk upsert using ON CONFLICT, otherwise fallback to inserts
                dialect = session.bind.dialect.name.lower() if session.bind and session.bind.dialect else ""
                if dialect == "postgresql":
                    try:
                        from sqlalchemy.dialects.postgresql import insert as pg_insert

                        stmt = pg_insert(MarketData.__table__).values(rows)
                        update_cols = {
                            "open_price": stmt.excluded.open_price,
                            "high_price": stmt.excluded.high_price,
                            "low_price": stmt.excluded.low_price,
                            "close_price": stmt.excluded.close_price,
                            "volume": stmt.excluded.volume,
                            "timeframe": stmt.excluded.timeframe,
                        }
                        stmt = stmt.on_conflict_do_update(
                            index_elements=["symbol", "timeframe", "timestamp"],
                            set_=update_cols,
                        )
                        session.execute(stmt)
                        session.commit()
                        new_records = len(rows)
                    except Exception as ex:
                        logger.warning(f"Postgres upsert failed, fallback to per-row inserts: {ex}")
                        for r in rows:
                            if r["timestamp"] in existing_ts_set:
                                continue
                            record = MarketData(**r)
                            session.add(record)
                            new_records += 1
                        session.commit()
                else:
                    # Fallback for non-Postgres: insert only non-existing timestamps
                    for r in rows:
                        if r["timestamp"] in existing_ts_set:
                            continue
                        record = MarketData(**r)
                        session.add(record)
                        new_records += 1
                    session.commit()

                session.commit()
                logger.info(f"Saved {new_records} new market data records for {symbol}")
                return True
        except Exception as e:
            logger.error(f"Failed to save market data: {e}")
            return False

    def get_signals_for_ml(self, days_back: int = 90) -> pd.DataFrame:
        """Get signals data for ML training"""
        try:
            with self.get_session() as session:
                query = (
                    session.query(
                        Signal.signal_id,
                        Signal.symbol,
                        Signal.entry_time,
                        Signal.entry_price,
                        Signal.stop_loss,
                        Signal.target1,
                        Signal.target2,
                        Signal.signal_type,
                        Signal.confidence,
                        Signal.outcome,
                        Signal.close_time,
                        Signal.close_price,
                        Signal.duration,
                    )
                    .filter(Signal.entry_time >= datetime.utcnow() - pd.Timedelta(days=days_back))
                    .filter(Signal.outcome.isnot(None))
                )

                df = pd.read_sql(query.statement, session.bind)
                logger.info(f"Retrieved {len(df)} signals for ML training")
                return df
        except Exception as e:
            logger.error(f"Failed to get signals for ML: {e}")
            return pd.DataFrame()

    def get_market_data_for_ml(self, symbol: str, days_back: int = 90) -> pd.DataFrame:
        """Get market data for ML feature engineering"""
        try:
            with self.get_session() as session:
                query = (
                    session.query(MarketData)
                    .filter(
                        MarketData.symbol == symbol, MarketData.timestamp >= datetime.utcnow() - pd.Timedelta(days=days_back)
                    )
                    .order_by(MarketData.timestamp)
                )

                df = pd.read_sql(query.statement, session.bind)
                logger.info(f"Retrieved {len(df)} market data records for {symbol}")
                return df
        except Exception as e:
            logger.error(f"Failed to get market data for ML: {e}")
            return pd.DataFrame()

    def get_last_n_market_data(self, symbol: str, timeframe: str, n: int = 10) -> pd.DataFrame:
        """Return last n market_data rows for a given symbol+timeframe ordered by timestamp descending.

        Returns a pandas DataFrame (may be empty).
        """
        try:
            with self.get_session() as session:
                query = (
                    session.query(MarketData)
                    .filter(MarketData.symbol == symbol, MarketData.timeframe == timeframe)
                    .order_by(MarketData.timestamp.desc())
                    .limit(int(n))
                )
                df = pd.read_sql(query.statement, session.bind)
                return df
        except Exception as e:
            logger.error(f"Failed to fetch last {n} market data for {symbol}: {e}")
            return pd.DataFrame()

    def get_performance_metrics(self, start_date: date = None, end_date: date = None) -> Dict[str, Any]:
        """Get trading performance metrics"""
        try:
            with self.get_session() as session:
                query = session.query(
                    func.count(Signal.id).label("total_signals"),
                    func.sum(case((Signal.outcome == "win", 1), else_=0)).label("wins"),
                    func.sum(case((Signal.outcome == "loss", 1), else_=0)).label("losses"),
                    func.avg(case((Signal.outcome == "win", Signal.close_price - Signal.entry_price), else_=0)).label(
                        "avg_win"
                    ),
                    func.avg(case((Signal.outcome == "loss", Signal.entry_price - Signal.close_price), else_=0)).label(
                        "avg_loss"
                    ),
                )

                if start_date:
                    query = query.filter(Signal.entry_time >= start_date)
                if end_date:
                    query = query.filter(Signal.entry_time <= end_date)

                result = session.execute(query).first()

                total = result.total_signals or 0
                wins = result.wins or 0
                losses = result.losses or 0

                metrics = {
                    "total_signals": total,
                    "winning_signals": wins,
                    "losing_signals": losses,
                    "win_rate": (wins / total * 100) if total > 0 else 0,
                    "avg_win": float(result.avg_win or 0),
                    "avg_loss": float(result.avg_loss or 0),
                }

                logger.info(f"Performance metrics: {metrics}")
                return metrics
        except Exception as e:
            logger.error(f"Failed to get performance metrics: {e}")
            return {}

    def save_ml_prediction(
        self,
        signal_id: str,
        model_version_id: int,
        prediction_score: float,
        prediction_class: str,
        confidence: float,
        features: Dict[str, Any],
    ) -> bool:
        """Save ML model prediction"""
        try:
            with self.get_session() as session:
                prediction = MLModelPrediction(
                    signal_id=signal_id,
                    model_version_id=model_version_id,
                    prediction_score=Decimal(str(prediction_score)),
                    prediction_class=prediction_class,
                    confidence=Decimal(str(confidence)),
                    features_used=json.dumps(features),
                )
                session.add(prediction)
                session.commit()
                logger.info(f"ML prediction saved for signal {signal_id}")
                return True
        except Exception as e:
            logger.error(f"Failed to save ML prediction: {e}")
            return False
