-- PostgreSQL initialization script for Novax Trading Bot

-- Create database and user (already done via environment variables)
-- This script sets up the schema

-- Signals table for storing trading signals
CREATE TABLE IF NOT EXISTS signals (
    id SERIAL PRIMARY KEY,
    signal_id VARCHAR(64) UNIQUE NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    entry_time TIMESTAMP NOT NULL,
    entry_price DECIMAL(20,8) NOT NULL,
    stop_loss DECIMAL(20,8),
    target1 DECIMAL(20,8),
    target2 DECIMAL(20,8),
    signal_type VARCHAR(10),
    confidence VARCHAR(10),
    message_id VARCHAR(50),
    outcome VARCHAR(10),
    close_time TIMESTAMP,
    close_price DECIMAL(20,8),
    duration INTEGER,
    reason TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Signal events table for storing detailed event history
CREATE TABLE IF NOT EXISTS signal_events (
    id SERIAL PRIMARY KEY,
    signal_id VARCHAR(64) NOT NULL REFERENCES signals(signal_id) ON DELETE CASCADE,
    event_ts TIMESTAMP NOT NULL,
    outcome VARCHAR(10),
    close_time TIMESTAMP,
    close_price DECIMAL(20,8),
    duration INTEGER,
    reason TEXT,
    hit_target VARCHAR(10),
    max_reached_pct DECIMAL(10,4),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Market data table for storing OHLCV data
CREATE TABLE IF NOT EXISTS market_data (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    open_price DECIMAL(20,8) NOT NULL,
    high_price DECIMAL(20,8) NOT NULL,
    low_price DECIMAL(20,8) NOT NULL,
    close_price DECIMAL(20,8) NOT NULL,
    volume DECIMAL(20,8),
    timeframe VARCHAR(10) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(symbol, timestamp, timeframe)
);

-- Trading performance table for analytics
CREATE TABLE IF NOT EXISTS trading_performance (
    id SERIAL PRIMARY KEY,
    date DATE NOT NULL,
    total_signals INTEGER DEFAULT 0,
    winning_signals INTEGER DEFAULT 0,
    losing_signals INTEGER DEFAULT 0,
    win_rate DECIMAL(5,2),
    total_pnl DECIMAL(20,8) DEFAULT 0,
    avg_win DECIMAL(20,8),
    avg_loss DECIMAL(20,8),
    max_drawdown DECIMAL(20,8),
    sharpe_ratio DECIMAL(10,4),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(date)
);

-- ML model versions table
CREATE TABLE IF NOT EXISTS ml_models (
    id SERIAL PRIMARY KEY,
    model_name VARCHAR(100) NOT NULL,
    version VARCHAR(20) NOT NULL,
    model_type VARCHAR(50),
    accuracy DECIMAL(5,4),
    features TEXT,
    training_data_start TIMESTAMP,
    training_data_end TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(model_name, version)
);

-- ML predictions table
CREATE TABLE IF NOT EXISTS ml_predictions (
    id SERIAL PRIMARY KEY,
    signal_id VARCHAR(64),
    model_version_id INTEGER REFERENCES ml_models(id),
    prediction_score DECIMAL(5,4),
    prediction_class VARCHAR(10),
    confidence DECIMAL(5,4),
    features_used JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for better performance
CREATE INDEX IF NOT EXISTS idx_signals_symbol ON signals(symbol);
CREATE INDEX IF NOT EXISTS idx_signals_entry_time ON signals(entry_time);
CREATE INDEX IF NOT EXISTS idx_signals_outcome ON signals(outcome);
CREATE INDEX IF NOT EXISTS idx_signal_events_signal_id ON signal_events(signal_id);
CREATE INDEX IF NOT EXISTS idx_market_data_symbol_timestamp ON market_data(symbol, timestamp);
CREATE INDEX IF NOT EXISTS idx_trading_performance_date ON trading_performance(date);

-- Create updated_at trigger function
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Create trigger for signals table
CREATE TRIGGER update_signals_updated_at BEFORE UPDATE ON signals
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();