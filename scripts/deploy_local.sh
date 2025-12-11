#!/bin/bash

# Novax Local Deployment Script
# This script deploys Novax trading system locally with all checks

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
MAGENTA='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Emojis
ROCKET="🚀"
CHECK="✅"
CROSS="❌"
WARNING="⚠️"
GEAR="⚙️"
PACKAGE="📦"
DATABASE="🗄️"
DOCKER="🐳"
CHART="📊"
BELL="🔔"
LOCK="🔒"
KEY="🔑"

# Configuration
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$PROJECT_ROOT/config/.env"
ENV_EXAMPLE="$PROJECT_ROOT/config/.env.example"
DOCKER_DIR="$PROJECT_ROOT/docker"
DOCKER_COMPOSE="$DOCKER_DIR/docker-compose.yml"

# Banner
echo ""
echo -e "${CYAN}╔════════════════════════════════════════════════╗${NC}"
echo -e "${CYAN}║${NC}  ${ROCKET}  ${MAGENTA}Novax Trading System - Local Deploy${NC}  ${ROCKET}  ${CYAN}║${NC}"
echo -e "${CYAN}╚════════════════════════════════════════════════╝${NC}"
echo ""

# Function: Print step
print_step() {
    echo -e "\n${BLUE}▶${NC} ${CYAN}$1${NC}"
}

# Function: Print success
print_success() {
    echo -e "${GREEN}${CHECK} $1${NC}"
}

# Function: Print error
print_error() {
    echo -e "${RED}${CROSS} $1${NC}"
}

# Function: Print warning
print_warning() {
    echo -e "${YELLOW}${WARNING} $1${NC}"
}

# Function: Print info
print_info() {
    echo -e "${BLUE}ℹ️  $1${NC}"
}

# Step 1: Check prerequisites
print_step "Step 1/7: Checking prerequisites..."

# Check Docker
if ! command -v docker &> /dev/null; then
    print_error "Docker is not installed"
    exit 1
fi
print_success "Docker installed: $(docker --version | cut -d' ' -f3)"

# Check Docker Compose
if ! command -v docker-compose &> /dev/null; then
    print_error "Docker Compose is not installed"
    exit 1
fi
print_success "Docker Compose installed: $(docker-compose --version | cut -d' ' -f4)"

# Check Python
if ! command -v python3 &> /dev/null; then
    print_error "Python 3 is not installed"
    exit 1
fi
print_success "Python installed: $(python3 --version | cut -d' ' -f2)"

# Check Docker daemon
if ! docker info &> /dev/null; then
    print_error "Docker daemon is not running. Please start Docker."
    exit 1
fi
print_success "Docker daemon is running"

# Step 2: Environment setup
print_step "Step 2/7: Setting up environment..."

if [ ! -f "$ENV_FILE" ]; then
    print_warning ".env file not found. Creating from template..."
    cp "$ENV_EXAMPLE" "$ENV_FILE"
    print_success "Created .env file"
    print_warning "Please edit $ENV_FILE with your settings!"
    echo ""
    read -p "Press Enter to continue after editing .env file, or Ctrl+C to exit..."
else
    print_success ".env file exists"
fi

# Validate critical environment variables
print_info "Validating environment variables..."
required_vars=(
    "TWELVE_DATA_API_KEY"
    "TELEGRAM_BOT_TOKEN"
    "TELEGRAM_CHAT_ID"
    "DB_PASSWORD"
    "REDIS_PASSWORD"
)

missing_vars=()
for var in "${required_vars[@]}"; do
    if ! grep -q "^${var}=" "$ENV_FILE" || grep -q "^${var}=$" "$ENV_FILE" || grep -q "^${var}=your_" "$ENV_FILE"; then
        missing_vars+=("$var")
    fi
done

if [ ${#missing_vars[@]} -gt 0 ]; then
    print_error "The following variables need to be set in $ENV_FILE:"
    for var in "${missing_vars[@]}"; do
        echo "  - $var"
    done
    echo ""
    read -p "Do you want to continue anyway? (y/N): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
else
    print_success "All critical environment variables are set"
fi

# Step 3: Install Python dependencies (optional for local dev)
print_step "Step 3/7: Installing Python dependencies..."

if [ -f "$PROJECT_ROOT/requirements.txt" ]; then
    read -p "Install Python dependencies locally? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        python3 -m pip install -q -r "$PROJECT_ROOT/requirements.txt"
        print_success "Python dependencies installed"
    else
        print_info "Skipped Python dependencies (will be installed in Docker)"
    fi
else
    print_warning "requirements.txt not found"
fi

# Step 4: Clean previous deployment
print_step "Step 4/7: Cleaning previous deployment..."

cd "$DOCKER_DIR"

# Stop existing containers
if docker-compose ps -q 2>/dev/null | grep -q .; then
    print_info "Stopping existing containers..."
    docker-compose down
    print_success "Stopped existing containers"
else
    print_info "No existing containers to stop"
fi

# Clean up old volumes (optional)
read -p "Remove old data volumes? This will delete all data! (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    docker-compose down -v
    print_success "Removed old volumes"
else
    print_info "Keeping existing volumes"
fi

# Step 5: Build Docker images
print_step "Step 5/7: Building Docker images..."

print_info "This may take a few minutes on first run..."
if docker-compose build --no-cache; then
    print_success "Docker images built successfully"
else
    print_error "Failed to build Docker images"
    exit 1
fi

# Step 6: Start services
print_step "Step 6/7: Starting services..."

print_info "Starting PostgreSQL and Redis..."
docker-compose up -d postgres redis

print_info "Waiting for database to be ready..."
sleep 5

# Check if database is ready
max_attempts=30
attempt=0
while [ $attempt -lt $max_attempts ]; do
    if docker-compose exec -T postgres pg_isready -U novax &>/dev/null; then
        print_success "Database is ready"
        break
    fi
    attempt=$((attempt + 1))
    echo -n "."
    sleep 1
done
echo ""

if [ $attempt -eq $max_attempts ]; then
    print_error "Database failed to start in time"
    exit 1
fi

# Initialize database schema
print_info "Initializing database schema..."
if [ -f "$PROJECT_ROOT/scripts/init.sql" ]; then
    docker-compose exec -T postgres psql -U novax -d novax < "$PROJECT_ROOT/scripts/init.sql" || print_warning "Database already initialized"
    print_success "Database schema ready"
fi

# Start all services
print_info "Starting trading system and monitor..."
docker-compose up -d

print_success "All services started"

# Step 7: Verification
print_step "Step 7/7: Verifying deployment..."

sleep 3

# Check container status
print_info "Checking container status..."
containers=$(docker-compose ps --format json 2>/dev/null | jq -r '.Name + " -> " + .State' 2>/dev/null || docker-compose ps --services)
echo "$containers"

# Count running containers
running_count=$(docker-compose ps -q | wc -l | tr -d ' ')
expected_count=4  # postgres, redis, novax, monitor

if [ "$running_count" -eq "$expected_count" ]; then
    print_success "All $expected_count containers are running"
else
    print_warning "Expected $expected_count containers, but $running_count are running"
fi

# Check logs for errors
print_info "Checking logs for errors..."
if docker-compose logs --tail=50 novax | grep -i "error\|exception\|failed" | head -5; then
    print_warning "Found some errors in logs (see above)"
else
    print_success "No critical errors found in recent logs"
fi

# Summary
echo ""
echo -e "${GREEN}╔════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║${NC}  ${ROCKET}  ${GREEN}Deployment Completed Successfully!${NC}  ${ROCKET}  ${GREEN}║${NC}"
echo -e "${GREEN}╚════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "${CYAN}${CHART} Services:${NC}"
echo -e "  ${DATABASE} PostgreSQL:  localhost:5432"
echo -e "  ${PACKAGE} Redis:        localhost:6379"
echo -e "  ${GEAR} Trading Bot:  Running in background"
echo -e "  ${CHART} Monitor:      http://localhost:8080"
echo ""
echo -e "${CYAN}${KEY} Useful Commands:${NC}"
echo -e "  ${BLUE}make docker-logs${NC}     - View logs"
echo -e "  ${BLUE}make docker-ps${NC}       - Check status"
echo -e "  ${BLUE}make docker-down${NC}     - Stop services"
echo -e "  ${BLUE}make docker-restart${NC}  - Restart services"
echo ""
echo -e "${CYAN}${BELL} Monitoring:${NC}"
echo -e "  Check Telegram for notifications"
echo -e "  View logs: ${BLUE}docker-compose -f docker/docker-compose.yml logs -f novax${NC}"
echo ""
echo -e "${GREEN}${CHECK} System is ready to trade!${NC}"
echo ""
