"""
PostgreSQL models and session factory.
Run `python -m data.database` once to create all tables.
"""
from datetime import datetime
from sqlalchemy import (
    create_engine, Column, Integer, String, Float, DateTime,
    Boolean, Text, ForeignKey, UniqueConstraint, Index
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from config.settings import DATABASE_URL

engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=10)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base = declarative_base()


# ─── Candles ──────────────────────────────────────────────────────────────────
class Candle(Base):
    __tablename__ = "candles"

    id         = Column(Integer, primary_key=True, index=True)
    symbol     = Column(String(16), nullable=False)
    timeframe  = Column(String(8),  nullable=False)
    time       = Column(DateTime,   nullable=False)
    open       = Column(Float,      nullable=False)
    high       = Column(Float,      nullable=False)
    low        = Column(Float,      nullable=False)
    close      = Column(Float,      nullable=False)
    tick_volume= Column(Float,      default=0)
    spread     = Column(Float,      default=0)
    real_volume= Column(Float,      default=0)

    __table_args__ = (
        UniqueConstraint("symbol", "timeframe", "time", name="uq_candle"),
        Index("ix_candle_symbol_tf_time", "symbol", "timeframe", "time"),
    )


# ─── Signals ──────────────────────────────────────────────────────────────────
class Signal(Base):
    __tablename__ = "signals"

    id           = Column(Integer, primary_key=True, index=True)
    created_at   = Column(DateTime, default=datetime.utcnow, nullable=False)
    symbol       = Column(String(16), nullable=False)
    timeframe    = Column(String(8),  nullable=False)
    direction    = Column(String(8),  nullable=False)   # BUY | SELL
    score        = Column(Float,      nullable=False)   # 0-100
    entry        = Column(Float,      nullable=False)
    sl           = Column(Float,      nullable=False)
    tp1          = Column(Float,      nullable=False)
    tp2          = Column(Float)
    tp3          = Column(Float)
    sl_pips      = Column(Float)
    reasoning    = Column(Text)
    strategies   = Column(Text)                         # JSON list of triggers

    predictions  = relationship("Prediction", back_populates="signal")
    trade        = relationship("Trade", back_populates="signal", uselist=False)

    __table_args__ = (
        Index("ix_signal_symbol_created", "symbol", "created_at"),
    )


# ─── Predictions (outcome scoring) ────────────────────────────────────────────
class Prediction(Base):
    __tablename__ = "predictions"

    id             = Column(Integer, primary_key=True, index=True)
    signal_id      = Column(Integer, ForeignKey("signals.id"), nullable=False)
    created_at     = Column(DateTime, default=datetime.utcnow)
    evaluated_at   = Column(DateTime)
    status         = Column(String(16), default="OPEN")  # OPEN | WIN | LOSS | PARTIAL | EXPIRED
    tp_hit         = Column(Integer, default=0)          # 0=none, 1=TP1, 2=TP2, 3=TP3
    sl_hit         = Column(Boolean, default=False)
    max_price      = Column(Float)                       # best price reached in signal direction
    pips_gained    = Column(Float, default=0)
    rr_achieved    = Column(Float, default=0)
    close_price    = Column(Float)
    notes          = Column(Text)

    signal = relationship("Signal", back_populates="predictions")


# ─── Live Trades ──────────────────────────────────────────────────────────────
class Trade(Base):
    __tablename__ = "trades"

    id          = Column(Integer, primary_key=True, index=True)
    signal_id   = Column(Integer, ForeignKey("signals.id"), nullable=True)
    ticket      = Column(Integer, unique=True, index=True)   # MT5 ticket
    symbol      = Column(String(16), nullable=False)
    direction   = Column(String(8))
    lot_size    = Column(Float)
    open_price  = Column(Float)
    sl          = Column(Float)
    tp1         = Column(Float)
    opened_at   = Column(DateTime)
    closed_at   = Column(DateTime)
    close_price = Column(Float)
    profit      = Column(Float)
    status      = Column(String(16), default="OPEN")   # OPEN | CLOSED | ERROR
    comment     = Column(Text)

    signal = relationship("Signal", back_populates="trade")


def init_db():
    """Create all tables."""
    Base.metadata.create_all(bind=engine)
    print("✅  Database tables created / verified.")


def get_db():
    """Dependency-injection helper — yields a session and closes it after use."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


if __name__ == "__main__":
    init_db()
