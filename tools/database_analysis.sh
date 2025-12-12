#!/bin/bash
################################################################################
# Database Analysis Script for Novax Production
# این script گزارش کامل از database میده برای تحلیل
################################################################################

echo "╔════════════════════════════════════════════════════════════════════════╗"
echo "║              NOVAX DATABASE ANALYSIS REPORT                            ║"
echo "║              $(date '+%Y-%m-%d %H:%M:%S %Z')                               ║"
echo "╚════════════════════════════════════════════════════════════════════════╝"
echo ""

# PostgreSQL connection info
CONTAINER="novax_postgres"
DB_USER="novax"
DB_NAME="novax"

# Helper function for queries
run_query() {
    docker exec $CONTAINER psql -U $DB_USER -d $DB_NAME -c "$1"
}

################################################################################
# 1. MARKET DATA ANALYSIS
################################################################################
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "📊 MARKET DATA (CANDLES)"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

echo "📈 Summary by Timeframe:"
run_query "
SELECT 
    symbol,
    timeframe,
    COUNT(*) as total_candles,
    MIN(timestamp) as oldest_data,
    MAX(timestamp) as newest_data,
    ROUND(EXTRACT(EPOCH FROM (MAX(timestamp) - MIN(timestamp)))/3600, 2) as hours_covered
FROM market_data 
GROUP BY symbol, timeframe 
ORDER BY timeframe;
"
echo ""

echo "💹 Latest Price Data (Last 10 Candles):"
run_query "
SELECT 
    symbol,
    timeframe,
    timestamp,
    open_price,
    high_price,
    low_price,
    close_price,
    ROUND(((close_price - open_price) / open_price * 100), 2) as change_pct
FROM market_data 
ORDER BY timestamp DESC 
LIMIT 10;
"
echo ""

echo "📊 Price Statistics by Timeframe:"
run_query "
SELECT 
    timeframe,
    COUNT(*) as candles,
    ROUND(AVG(high_price - low_price), 2) as avg_range,
    ROUND(MAX(high_price), 2) as highest,
    ROUND(MIN(low_price), 2) as lowest,
    ROUND(AVG(volume), 0) as avg_volume
FROM market_data 
WHERE timestamp > NOW() - INTERVAL '7 days'
GROUP BY timeframe
ORDER BY timeframe;
"
echo ""

################################################################################
# 2. SIGNALS ANALYSIS
################################################################################
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "🎯 TRADING SIGNALS"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

echo "📊 Total Signals:"
run_query "SELECT COUNT(*) as total_signals FROM signals;"
echo ""

echo "🎯 Signals by Type:"
run_query "
SELECT 
    signal_type,
    confidence,
    COUNT(*) as count,
    ROUND(AVG(entry_price), 2) as avg_entry
FROM signals 
GROUP BY signal_type, confidence
ORDER BY signal_type, confidence;
"
echo ""

echo "📈 Recent Signals (Last 10):"
run_query "
SELECT 
    signal_id,
    symbol,
    signal_type,
    ROUND(entry_price, 2) as entry,
    ROUND(stop_loss, 2) as sl,
    ROUND(target1, 2) as tp1,
    ROUND(target2, 2) as tp2,
    confidence,
    outcome,
    TO_CHAR(entry_time, 'YYYY-MM-DD HH24:MI') as entry_time
FROM signals 
ORDER BY entry_time DESC 
LIMIT 10;
"
echo ""

echo "✅ Signals Performance:"
run_query "
SELECT 
    outcome,
    COUNT(*) as count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER(), 2) as percentage
FROM signals 
WHERE outcome IS NOT NULL
GROUP BY outcome
ORDER BY count DESC;
"
echo ""

################################################################################
# 3. TRADES ANALYSIS
################################################################################
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "💼 TRADES"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

echo "📊 Total Trades:"
run_query "SELECT COUNT(*) as total_trades FROM trades;"
echo ""

echo "📈 Trades by Status:"
run_query "
SELECT 
    status,
    COUNT(*) as count
FROM trades 
GROUP BY status
ORDER BY count DESC;
"
echo ""

echo "💰 Active Trades:"
run_query "
SELECT 
    trade_id,
    symbol,
    side as direction,
    status,
    ROUND(entry_price, 2) as entry,
    ROUND(stop_loss, 2) as sl,
    ROUND(pnl, 2) as pnl,
    ROUND(pnl_percent, 2) as pnl_pct,
    entry_time,
    duration_minutes
FROM trades 
WHERE status IN ('open', 'pending')
ORDER BY entry_time DESC;
"
echo ""

################################################################################
# 4. PERFORMANCE ANALYSIS
################################################################################
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "📊 PERFORMANCE METRICS"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

echo "💰 Overall Performance (Daily Summary):"
run_query "
SELECT 
    COUNT(*) as total_days,
    ROUND(AVG(total_pnl), 2) as avg_daily_pnl,
    ROUND(MAX(total_pnl), 2) as best_day,
    ROUND(MIN(total_pnl), 2) as worst_day,
    ROUND(AVG(win_rate), 2) as avg_win_rate,
    SUM(total_trades) as total_trades
FROM performance;
"
echo ""

echo "📈 Recent Performance (Last 10 Days):"
run_query "
SELECT 
    date,
    ROUND(total_pnl, 2) as pnl,
    total_trades,
    winning_trades,
    losing_trades,
    ROUND(win_rate, 2) as win_rate,
    ROUND(profit_factor, 2) as pf
FROM performance 
ORDER BY date DESC 
LIMIT 10;
"
echo ""

################################################################################
# 5. SYSTEM LOGS ANALYSIS
################################################################################
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "📋 SYSTEM LOGS"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

echo "📊 Logs by Level:"
run_query "
SELECT 
    level,
    COUNT(*) as count
FROM system_logs 
GROUP BY level
ORDER BY 
    CASE level
        WHEN 'ERROR' THEN 1
        WHEN 'WARNING' THEN 2
        WHEN 'INFO' THEN 3
        WHEN 'DEBUG' THEN 4
        ELSE 5
    END;
"
echo ""

echo "📊 Logs by Component:"
run_query "
SELECT 
    component,
    COUNT(*) as total,
    SUM(CASE WHEN level = 'ERROR' THEN 1 ELSE 0 END) as errors,
    SUM(CASE WHEN level = 'WARNING' THEN 1 ELSE 0 END) as warnings
FROM system_logs 
GROUP BY component
ORDER BY total DESC
LIMIT 10;
"
echo ""

echo "⚠️ Recent Errors (Last 10):"
run_query "
SELECT 
    level,
    component,
    message,
    created_at
FROM system_logs 
WHERE level IN ('ERROR', 'WARNING')
ORDER BY created_at DESC 
LIMIT 10;
"
echo ""

################################################################################
# 6. ML MODELS & PREDICTIONS
################################################################################
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "🤖 MACHINE LEARNING"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

echo "🤖 ML Models:"
run_query "
SELECT 
    id as model_id,
    model_name,
    version,
    model_type,
    ROUND(accuracy, 4) as accuracy,
    created_at
FROM ml_models 
ORDER BY created_at DESC;
"
echo ""

echo "🔮 Recent Predictions:"
run_query "
SELECT 
    COUNT(*) as total_predictions,
    ROUND(AVG(confidence), 2) as avg_confidence
FROM ml_predictions;
"
echo ""

################################################################################
# 7. TRADING PERFORMANCE SUMMARY
################################################################################
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "💎 TRADING PERFORMANCE SUMMARY"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

echo "📊 Overall Statistics:"
run_query "
SELECT 
    COUNT(*) as total_periods,
    ROUND(SUM(total_pnl), 2) as cumulative_pnl,
    ROUND(AVG(total_pnl), 2) as avg_daily_pnl,
    SUM(total_signals) as total_signals,
    SUM(winning_signals) as total_wins,
    SUM(losing_signals) as total_losses,
    ROUND(AVG(win_rate), 2) as overall_win_rate,
    ROUND(AVG(sharpe_ratio), 2) as avg_sharpe
FROM trading_performance;
"
echo ""

echo "📈 Best Trading Days:"
run_query "
SELECT 
    date,
    ROUND(total_pnl, 2) as pnl,
    total_signals as signals,
    winning_signals as wins,
    ROUND(win_rate, 2) as win_rate
FROM trading_performance 
WHERE total_pnl > 0
ORDER BY total_pnl DESC 
LIMIT 5;
"
echo ""

echo "📉 Worst Trading Days:"
run_query "
SELECT 
    date,
    ROUND(total_pnl, 2) as pnl,
    total_signals as signals,
    losing_signals as losses,
    ROUND(win_rate, 2) as win_rate
FROM trading_performance 
WHERE total_pnl < 0
ORDER BY total_pnl ASC 
LIMIT 5;
"
echo ""

################################################################################
# 8. DATABASE HEALTH CHECK
################################################################################
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "🏥 DATABASE HEALTH"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

echo "📊 Table Sizes:"
run_query "
SELECT 
    schemaname,
    tablename,
    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS size,
    pg_total_relation_size(schemaname||'.'||tablename) as bytes
FROM pg_tables
WHERE schemaname = 'public'
ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;
"
echo ""

echo "📈 Row Counts:"
run_query "
SELECT 
    'market_data' as table_name, COUNT(*) as rows FROM market_data
UNION ALL
SELECT 'signals', COUNT(*) FROM signals
UNION ALL
SELECT 'trades', COUNT(*) FROM trades
UNION ALL
SELECT 'system_logs', COUNT(*) FROM system_logs
UNION ALL
SELECT 'performance', COUNT(*) FROM performance
UNION ALL
SELECT 'trading_performance', COUNT(*) FROM trading_performance
UNION ALL
SELECT 'ml_models', COUNT(*) FROM ml_models
UNION ALL
SELECT 'ml_predictions', COUNT(*) FROM ml_predictions
UNION ALL
SELECT 'signal_events', COUNT(*) FROM signal_events
ORDER BY rows DESC;
"
echo ""

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "✅ REPORT COMPLETED: $(date '+%Y-%m-%d %H:%M:%S')"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "💡 TIP: برای ذخیره گزارش:"
echo "   ./database_analysis.sh > report_$(date +%Y%m%d_%H%M%S).txt"
echo ""
