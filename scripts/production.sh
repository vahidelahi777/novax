#!/bin/bash

# Novax V2 Production Management Script
# Usage: ./production.sh [command]

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Functions
print_header() {
    echo -e "${BLUE}===================================================================${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}===================================================================${NC}"
}

print_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

print_error() {
    echo -e "${RED}❌ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

print_info() {
    echo -e "${BLUE}ℹ️  $1${NC}"
}

# Check if .env exists
check_env() {
    if [ ! -f .env ]; then
        print_error ".env file not found!"
        print_info "Copy .env.example to .env and configure it"
        echo ""
        echo "  cp .env.example .env"
        echo "  nano .env"
        echo ""
        exit 1
    fi
}

# Check Docker
check_docker() {
    if ! command -v docker &> /dev/null; then
        print_error "Docker is not installed"
        exit 1
    fi
    
    if ! command -v docker-compose &> /dev/null; then
        print_error "Docker Compose is not installed"
        exit 1
    fi
}

# Commands

cmd_help() {
    print_header "Novax V2 Production Management"
    echo ""
    echo "Usage: ./production.sh [command]"
    echo ""
    echo "Commands:"
    echo "  setup         - Initial setup (create .env, install dependencies)"
    echo "  start         - Start all services"
    echo "  stop          - Stop all services"
    echo "  restart       - Restart all services"
    echo "  status        - Show service status"
    echo "  logs          - View logs (optional: service name)"
    echo "  monitor       - Open monitoring dashboard"
    echo "  shell         - Open shell in novax container"
    echo "  db-shell      - Open PostgreSQL shell"
    echo "  redis-shell   - Open Redis shell"
    echo "  backup        - Backup database and configuration"
    echo "  clean         - Stop and remove all containers"
    echo "  rebuild       - Rebuild and restart services"
    echo "  test          - Run tests"
    echo "  health        - Health check all services"
    echo "  help          - Show this help"
    echo ""
}

cmd_setup() {
    print_header "Initial Setup"
    
    # Check if .env exists
    if [ -f .env ]; then
        print_warning ".env already exists"
        read -p "Do you want to overwrite it? (y/N) " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            print_info "Skipping .env creation"
        else
            cp .env.example .env
            print_success ".env created"
        fi
    else
        cp .env.example .env
        print_success ".env created"
    fi
    
    print_info "Please edit .env and configure:"
    echo "  - TWELVE_DATA_API_KEY"
    echo "  - TELEGRAM_BOT_TOKEN"
    echo "  - TELEGRAM_CHAT_ID"
    echo "  - Passwords for PostgreSQL and Redis"
    echo ""
    read -p "Press Enter when ready to continue..."
    
    # Create directories
    print_info "Creating directories..."
    mkdir -p logs data backups
    print_success "Directories created"
    
    # Install Python dependencies (if not using Docker)
    if [ -d "venv" ]; then
        print_info "Virtual environment exists"
    else
        print_info "Creating virtual environment..."
        python3.11 -m venv venv
        source venv/bin/activate
        pip install -r requirements.txt
        print_success "Virtual environment created"
    fi
    
    print_success "Setup complete!"
    print_info "Next steps:"
    echo "  1. Review .env configuration"
    echo "  2. Run: ./production.sh start"
}

cmd_start() {
    print_header "Starting Novax V2 Production System"
    check_env
    check_docker
    
    docker-compose up -d
    
    print_success "Services started"
    print_info "View logs: ./production.sh logs"
    print_info "Check status: ./production.sh status"
}

cmd_stop() {
    print_header "Stopping Services"
    check_docker
    
    docker-compose stop
    print_success "Services stopped"
}

cmd_restart() {
    print_header "Restarting Services"
    check_docker
    
    docker-compose restart
    print_success "Services restarted"
}

cmd_status() {
    print_header "Service Status"
    check_docker
    
    docker-compose ps
}

cmd_logs() {
    check_docker
    
    if [ -z "$2" ]; then
        # All logs
        docker-compose logs -f
    else
        # Specific service
        docker-compose logs -f "$2"
    fi
}

cmd_monitor() {
    print_header "Monitoring Dashboard"
    check_docker
    
    docker-compose exec novax python -m v2.production.monitor
}

cmd_shell() {
    print_header "Novax Container Shell"
    check_docker
    
    docker-compose exec novax /bin/bash
}

cmd_db_shell() {
    print_header "PostgreSQL Shell"
    check_docker
    
    docker-compose exec postgres psql -U novax -d novax
}

cmd_redis_shell() {
    print_header "Redis Shell"
    check_docker
    
    docker-compose exec redis redis-cli
}

cmd_backup() {
    print_header "Backup"
    check_docker
    
    DATE=$(date +%Y%m%d_%H%M%S)
    BACKUP_DIR="backups"
    
    mkdir -p "$BACKUP_DIR"
    
    print_info "Backing up database..."
    docker-compose exec -T postgres pg_dump -U novax novax > "$BACKUP_DIR/db_$DATE.sql"
    print_success "Database backed up: $BACKUP_DIR/db_$DATE.sql"
    
    print_info "Backing up Redis..."
    docker-compose exec -T redis redis-cli SAVE
    docker cp novax_redis:/data/dump.rdb "$BACKUP_DIR/redis_$DATE.rdb"
    print_success "Redis backed up: $BACKUP_DIR/redis_$DATE.rdb"
    
    print_info "Backing up configuration..."
    cp .env "$BACKUP_DIR/env_$DATE"
    print_success "Configuration backed up: $BACKUP_DIR/env_$DATE"
    
    print_info "Backing up logs..."
    tar -czf "$BACKUP_DIR/logs_$DATE.tar.gz" logs/
    print_success "Logs backed up: $BACKUP_DIR/logs_$DATE.tar.gz"
    
    print_success "Backup complete!"
}

cmd_clean() {
    print_header "Clean Up"
    check_docker
    
    print_warning "This will remove all containers"
    read -p "Are you sure? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        print_info "Cancelled"
        exit 0
    fi
    
    docker-compose down
    print_success "Containers removed"
    
    read -p "Do you want to remove volumes (this will delete data)? (y/N) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        docker-compose down -v
        print_warning "Volumes removed"
    fi
}

cmd_rebuild() {
    print_header "Rebuild and Restart"
    check_docker
    
    print_info "Building images..."
    docker-compose build --no-cache
    
    print_info "Starting services..."
    docker-compose up -d
    
    print_success "Rebuild complete"
}

cmd_test() {
    print_header "Running Tests"
    
    if [ -d "venv" ]; then
        source venv/bin/activate
    fi
    
    # Run unit tests
    print_info "Running unit tests..."
    pytest tests/ -v
    
    print_success "Tests complete"
}

cmd_health() {
    print_header "Health Check"
    check_docker
    
    # Check containers
    print_info "Checking containers..."
    if docker-compose ps | grep -q "Up"; then
        print_success "Containers are running"
    else
        print_error "Some containers are not running"
    fi
    
    # Check database
    print_info "Checking database..."
    if docker-compose exec -T postgres psql -U novax -d novax -c "SELECT 1" > /dev/null 2>&1; then
        print_success "Database is healthy"
    else
        print_error "Database check failed"
    fi
    
    # Check Redis
    print_info "Checking Redis..."
    if docker-compose exec -T redis redis-cli ping > /dev/null 2>&1; then
        print_success "Redis is healthy"
    else
        print_error "Redis check failed"
    fi
    
    # Check data feed (if possible)
    # TODO: Add API connectivity check
    
    print_success "Health check complete"
}

# Main
case "$1" in
    setup)
        cmd_setup
        ;;
    start)
        cmd_start
        ;;
    stop)
        cmd_stop
        ;;
    restart)
        cmd_restart
        ;;
    status)
        cmd_status
        ;;
    logs)
        cmd_logs "$@"
        ;;
    monitor)
        cmd_monitor
        ;;
    shell)
        cmd_shell
        ;;
    db-shell)
        cmd_db_shell
        ;;
    redis-shell)
        cmd_redis_shell
        ;;
    backup)
        cmd_backup
        ;;
    clean)
        cmd_clean
        ;;
    rebuild)
        cmd_rebuild
        ;;
    test)
        cmd_test
        ;;
    health)
        cmd_health
        ;;
    help|"")
        cmd_help
        ;;
    *)
        print_error "Unknown command: $1"
        echo ""
        cmd_help
        exit 1
        ;;
esac
