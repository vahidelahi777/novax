#!/bin/bash
################################################################################
# Quick Database Check - خلاصه سریع وضعیت
################################################################################

CONTAINER="novax_postgres"
DB_USER="novax"
DB_NAME="novax"

run_query() {
    docker exec $CONTAINER psql -U $DB_USER -d $DB_NAME -t -c "$1" | sed 's/^[ \t]*//;s/[ \t]*$//'
}

echo "╔════════════════════════════════════════╗"
echo "║   NOVAX QUICK STATUS CHECK            ║"
echo "╚════════════════════════════════════════╝"
echo ""

# Market Data
candles=$(run_query "SELECT COUNT(*) FROM market_data;")
latest=$(run_query "SELECT MAX(timestamp) FROM market_data;")
echo "📊 Candles: $candles | آخرین: $latest"

# Signals
signals=$(run_query "SELECT COUNT(*) FROM signals;")
echo "🎯 Signals: $signals"

# Trades
trades=$(run_query "SELECT COUNT(*) FROM trades WHERE status IN ('open', 'pending');")
echo "💼 Active Trades: $trades"

# Errors
errors=$(run_query "SELECT COUNT(*) FROM system_logs WHERE level = 'ERROR' AND created_at > NOW() - INTERVAL '1 hour';")
echo "⚠️  Errors (last hour): $errors"

# Latest Price
price=$(run_query "SELECT ROUND(close_price, 2) FROM market_data WHERE timeframe='1min' ORDER BY timestamp DESC LIMIT 1;")
echo "💰 Current Price: \$$price"

echo ""
echo "✅ Status: OK"
