#!/bin/bash

# Novax Structure Migration Script
# Migrates from v2/ nested structure to flat novax/ package

set -e

echo "🔄 Starting Novax structure migration..."
echo ""

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# ==============================================================================
# Core Trading Logic
# ==============================================================================
echo -e "${BLUE}📦 Migrating core trading logic...${NC}"

# Copy types first (needed by other modules)
cp v2/core/types.py novax/core/types.py
echo -e "${GREEN}✓${NC} types.py"

# Copy signal generator
cp v2/core/signals/smc_generator.py novax/core/signals.py
echo -e "${GREEN}✓${NC} signals.py"

# Copy risk management
if [ -f v2/core/risk/manager.py ]; then
    cp v2/core/risk/manager.py novax/core/risk.py
elif [ -f v2/core/risk/calculator.py ]; then
    cp v2/core/risk/calculator.py novax/core/risk.py
fi
echo -e "${GREEN}✓${NC} risk.py"

# Copy market structure
cp v2/core/structure/detector.py novax/core/market_structure.py
echo -e "${GREEN}✓${NC} market_structure.py"

# Copy order blocks
cp v2/core/ob/detector.py novax/core/order_blocks.py
echo -e "${GREEN}✓${NC} order_blocks.py"

# Copy indicators if exists
if [ -f v2/core/indicators.py ]; then
    cp v2/core/indicators.py novax/core/indicators.py
    echo -e "${GREEN}✓${NC} indicators.py"
fi

# ==============================================================================
# Configuration
# ==============================================================================
echo ""
echo -e "${BLUE}⚙️  Migrating configuration...${NC}"

cp v2/config/settings.py novax/config/settings.py
echo -e "${GREEN}✓${NC} settings.py"

cp v2/.env.example config/.env.example
echo -e "${GREEN}✓${NC} .env.example"

# ==============================================================================
# Data & Infrastructure
# ==============================================================================
echo ""
echo -e "${BLUE}💾 Migrating data infrastructure...${NC}"

cp v2/production/data_feed.py novax/data/feed.py
echo -e "${GREEN}✓${NC} data/feed.py"

cp v2/production/cache.py novax/data/cache.py
echo -e "${GREEN}✓${NC} data/cache.py"

# ==============================================================================
# Storage
# ==============================================================================
echo ""
echo -e "${BLUE}🗄️  Migrating storage...${NC}"

cp v2/production/database.py novax/storage/database.py
echo -e "${GREEN}✓${NC} storage/database.py"

# ==============================================================================
# Notifications
# ==============================================================================
echo ""
echo -e "${BLUE}📱 Migrating notifications...${NC}"

cp v2/production/notifier.py novax/notifications/telegram.py
echo -e "${GREEN}✓${NC} notifications/telegram.py"

# ==============================================================================
# Monitoring
# ==============================================================================
echo ""
echo -e "${BLUE}📊 Migrating monitoring...${NC}"

cp v2/production/monitor.py novax/monitoring/dashboard.py
echo -e "${GREEN}✓${NC} monitoring/dashboard.py"

# Copy production runner
cp v2/production/runner.py novax/monitoring/runner.py
echo -e "${GREEN}✓${NC} monitoring/runner.py"

# ==============================================================================
# Backtesting
# ==============================================================================
echo ""
echo -e "${BLUE}🔬 Migrating backtesting...${NC}"

if [ -d v2/pipelines/backtest ]; then
    cp v2/pipelines/backtest/backtester.py novax/backtest/engine.py 2>/dev/null || true
    cp v2/pipelines/backtest/metrics.py novax/backtest/metrics.py 2>/dev/null || true
    echo -e "${GREEN}✓${NC} backtest/"
fi

# ==============================================================================
# Docker
# ==============================================================================
echo ""
echo -e "${BLUE}🐳 Migrating Docker configuration...${NC}"

cp v2/Dockerfile docker/Dockerfile
echo -e "${GREEN}✓${NC} Dockerfile"

cp v2/docker-compose.yml docker/docker-compose.yml
echo -e "${GREEN}✓${NC} docker-compose.yml"

# ==============================================================================
# Scripts
# ==============================================================================
echo ""
echo -e "${BLUE}📜 Migrating scripts...${NC}"

cp v2/production.sh scripts/production.sh
chmod +x scripts/production.sh
echo -e "${GREEN}✓${NC} production.sh"

# ==============================================================================
# Documentation
# ==============================================================================
echo ""
echo -e "${BLUE}📚 Organizing documentation...${NC}"

# Deployment docs
cp v2/DEPLOYMENT.md docs/deployment/production.md
echo -e "${GREEN}✓${NC} deployment/production.md"

# Strategy docs
cp v2/PARAMETER_GUIDE.md docs/strategy/parameters.md
echo -e "${GREEN}✓${NC} strategy/parameters.md"

if [ -f v2/OPTIMIZATION_SUMMARY.md ]; then
    cp v2/OPTIMIZATION_SUMMARY.md docs/strategy/optimization.md
    echo -e "${GREEN}✓${NC} strategy/optimization.md"
fi

# Development docs
cp v2/CODE_REVIEW.md docs/development/code_review.md
echo -e "${GREEN}✓${NC} development/code_review.md"

if [ -f v2/TESTING.md ]; then
    cp v2/TESTING.md docs/development/testing.md
    echo -e "${GREEN}✓${NC} development/testing.md"
fi

# Move other docs
cp v2/PRODUCTION_COMPLETE.md docs/deployment/complete.md 2>/dev/null || true
cp v2/QUICK_START.md docs/README.md 2>/dev/null || true

# ==============================================================================
# Tests
# ==============================================================================
echo ""
echo -e "${BLUE}🧪 Migrating tests...${NC}"

# Copy test files
if [ -f v2/test_signals.py ]; then
    cp v2/test_signals.py tests/unit/test_signals.py
    echo -e "${GREEN}✓${NC} unit/test_signals.py"
fi

if [ -f v2/test_core.py ]; then
    cp v2/test_core.py tests/unit/test_core.py
    echo -e "${GREEN}✓${NC} unit/test_core.py"
fi

if [ -f v2/test_phase3_4.py ]; then
    cp v2/test_phase3_4.py tests/integration/test_pipeline.py
    echo -e "${GREEN}✓${NC} integration/test_pipeline.py"
fi

# ==============================================================================
# Tools
# ==============================================================================
echo ""
echo -e "${BLUE}🔧 Keeping tools...${NC}"

# Tools already in root tools/ directory
echo -e "${GREEN}✓${NC} tools/ (already in place)"

# ==============================================================================
# Create __init__.py files
# ==============================================================================
echo ""
echo -e "${BLUE}📝 Creating __init__.py files...${NC}"

# Core modules
touch novax/core/__init__.py
touch novax/config/__init__.py
touch novax/data/__init__.py
touch novax/storage/__init__.py
touch novax/notifications/__init__.py
touch novax/monitoring/__init__.py
touch novax/backtest/__init__.py
touch novax/utils/__init__.py

# Tests
touch tests/__init__.py
touch tests/unit/__init__.py
touch tests/integration/__init__.py
touch tests/fixtures/__init__.py

echo -e "${GREEN}✓${NC} __init__.py files created"

# ==============================================================================
# Summary
# ==============================================================================
echo ""
echo -e "${GREEN}✅ Migration complete!${NC}"
echo ""
echo "New structure:"
echo "  novax/          - Main package"
echo "  docs/           - Documentation"
echo "  tests/          - All tests"
echo "  docker/         - Docker files"
echo "  config/         - Configuration"
echo "  scripts/        - Utility scripts"
echo ""
echo -e "${YELLOW}⚠️  Next steps:${NC}"
echo "  1. Fix imports in all Python files"
echo "  2. Update docker-compose.yml paths"
echo "  3. Update scripts to use new structure"
echo "  4. Test the new structure"
echo "  5. Remove v2/ directory"
echo ""
echo "Run: python scripts/fix_imports.py"
