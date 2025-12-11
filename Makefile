.PHONY: help install dev-install test lint format clean run monitor backtest docker-build docker-up docker-down docker-logs backup

# Default target
.DEFAULT_GOAL := help

# Variables
PYTHON := python3
PIP := $(PYTHON) -m pip
PYTEST := $(PYTHON) -m pytest
BLACK := $(PYTHON) -m black
ISORT := $(PYTHON) -m isort
FLAKE8 := $(PYTHON) -m flake8
MYPY := $(PYTHON) -m mypy

# Help target
help: ## Show this help message
	@echo "🚀 Novax - Smart Money Concepts Trading System"
	@echo ""
	@echo "Available targets:"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'
	@echo ""

# Installation
install: ## Install production dependencies
	@echo "📦 Installing production dependencies..."
	$(PIP) install -r requirements.txt
	@echo "✅ Installation complete!"

dev-install: ## Install development dependencies
	@echo "📦 Installing development dependencies..."
	$(PIP) install -r requirements.txt
	$(PIP) install -r requirements-dev.txt 2>/dev/null || $(PIP) install pytest black isort flake8 mypy
	@echo "✅ Development environment ready!"

install-editable: ## Install package in editable mode
	@echo "📦 Installing package in editable mode..."
	$(PIP) install -e .
	@echo "✅ Package installed!"

# Testing
test: ## Run all tests
	@echo "🧪 Running tests..."
	$(PYTEST) tests/ -v

test-unit: ## Run unit tests only
	@echo "🧪 Running unit tests..."
	$(PYTEST) tests/unit/ -v

test-integration: ## Run integration tests only
	@echo "🧪 Running integration tests..."
	$(PYTEST) tests/integration/ -v

test-coverage: ## Run tests with coverage report
	@echo "🧪 Running tests with coverage..."
	$(PYTEST) tests/ --cov=novax --cov-report=html --cov-report=term
	@echo "📊 Coverage report: htmlcov/index.html"

# Code Quality
lint: ## Run linting checks
	@echo "🔍 Running linting..."
	$(FLAKE8) novax/ tests/
	@echo "✅ Linting passed!"

format: ## Format code with black and isort
	@echo "🎨 Formatting code..."
	$(BLACK) novax/ tests/ scripts/
	$(ISORT) novax/ tests/ scripts/
	@echo "✅ Code formatted!"

type-check: ## Run type checking with mypy
	@echo "🔍 Running type checks..."
	$(MYPY) novax/
	@echo "✅ Type checking passed!"

check: lint type-check test ## Run all checks (lint, type-check, test)

# Running
run: ## Run production system
	@echo "🚀 Starting Novax production system..."
	$(PYTHON) -m novax

monitor: ## Run monitoring dashboard
	@echo "📊 Starting monitoring dashboard..."
	$(PYTHON) -m novax monitor

backtest: ## Run backtesting
	@echo "🔬 Running backtest..."
	$(PYTHON) -m novax backtest

optimize: ## Run parameter optimization
	@echo "🔧 Running parameter optimization..."
	$(PYTHON) tools/optimizer.py

# Docker
docker-build: ## Build Docker images
	@echo "🐳 Building Docker images..."
	cd docker && docker-compose build
	@echo "✅ Docker images built!"

docker-up: ## Start Docker containers
	@echo "🐳 Starting Docker containers..."
	cd docker && docker-compose up -d
	@echo "✅ Containers started!"

docker-down: ## Stop Docker containers
	@echo "🐳 Stopping Docker containers..."
	cd docker && docker-compose down
	@echo "✅ Containers stopped!"

docker-logs: ## View Docker logs
	cd docker && docker-compose logs -f

docker-restart: docker-down docker-up ## Restart Docker containers

docker-ps: ## Show Docker container status
	cd docker && docker-compose ps

docker-clean: ## Remove Docker containers and volumes
	@echo "🐳 Cleaning Docker containers and volumes..."
	cd docker && docker-compose down -v
	@echo "✅ Cleaned!"

# Database
db-init: ## Initialize database
	@echo "🗄️  Initializing database..."
	psql -U novax -d novax -f scripts/init.sql
	@echo "✅ Database initialized!"

db-backup: ## Backup database
	@echo "💾 Backing up database..."
	./scripts/backup.sh 2>/dev/null || pg_dump -U novax novax > backup_$(shell date +%Y%m%d_%H%M%S).sql
	@echo "✅ Database backed up!"

# Maintenance
clean: ## Clean temporary files and caches
	@echo "🧹 Cleaning..."
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "htmlcov" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name ".coverage" -delete
	@echo "✅ Cleaned!"

clean-logs: ## Clean log files
	@echo "🧹 Cleaning logs..."
	rm -rf logs/*.log 2>/dev/null || true
	@echo "✅ Logs cleaned!"

clean-all: clean clean-logs docker-clean ## Clean everything
	@echo "✅ Everything cleaned!"

# Development
shell: ## Open Python shell with project context
	@echo "🐍 Opening Python shell..."
	$(PYTHON) -i -c "from novax import *; print('Novax modules imported')"

deps-update: ## Update dependencies
	@echo "📦 Updating dependencies..."
	$(PIP) install --upgrade -r requirements.txt
	@echo "✅ Dependencies updated!"

deps-check: ## Check for outdated dependencies
	@echo "📦 Checking for outdated dependencies..."
	$(PIP) list --outdated

# Documentation
docs-serve: ## Serve documentation locally
	@echo "📚 Serving documentation..."
	@echo "Documentation available at: file://$(PWD)/docs/README.md"
	@echo "Press Ctrl+C to stop"

# Production
prod-setup: ## Setup production environment
	@echo "🚀 Setting up production environment..."
	cp config/.env.example config/.env
	@echo "⚠️  Please edit config/.env with your settings"
	@echo "✅ Setup complete!"

prod-start: ## Start production system
	@echo "🚀 Starting production..."
	./scripts/production.sh start

prod-stop: ## Stop production system
	@echo "🛑 Stopping production..."
	./scripts/production.sh stop

prod-status: ## Check production status
	./scripts/production.sh status

prod-logs: ## View production logs
	./scripts/production.sh logs

# Local Deployment
deploy: ## Deploy system locally with Docker
	@echo "🚀 Deploying Novax locally..."
	@chmod +x scripts/deploy_local.sh
	@./scripts/deploy_local.sh

deploy-quick: ## Quick deploy (skip checks)
	@echo "🚀 Quick deploy..."
	@cd docker && docker-compose up -d --build
	@echo "✅ Services started!"

undeploy: docker-down ## Stop and remove deployment

# Quick commands
quick-test: ## Quick test (unit tests only)
	$(PYTEST) tests/unit/ -v -x

quick-check: ## Quick check (lint + quick test)
	$(FLAKE8) novax/ && $(PYTEST) tests/unit/ -v -x

# Info
info: ## Show project information
	@echo "📊 Project Information:"
	@echo ""
	@echo "  Name: Novax"
	@echo "  Version: 2.0.0"
	@echo "  Python: $(shell $(PYTHON) --version)"
	@echo "  Location: $(PWD)"
	@echo ""
	@echo "Structure:"
	@tree -L 2 -I 'venv|.venv|__pycache__|.git' --dirsfirst | head -20

version: ## Show version
	@echo "Novax v2.0.0"
