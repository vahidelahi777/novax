.PHONY: help install lint format test build clean

help: ## Show this help message
	@echo 'Usage: make [target]'
	@echo ''
	@echo 'Targets:'
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

install: ## Install dependencies
	pip install -r requirements.txt
	pip install black flake8 pytest pytest-cov

lint: ## Run linting
	flake8 app/ tests/
	black --check --diff app/ tests/

format: ## Format code with black
	black app/ tests/

test: ## Run tests
	pytest tests/ --cov=app --cov-report=html --cov-report=xml

test-verbose: ## Run tests with verbose output
	pytest tests/ -v --cov=app --cov-report=term-missing

build: ## Build Docker image
	docker build -t novax-bot .

clean: ## Clean up cache files
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type d -name "*.pyc" -delete
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name ".coverage" -delete

docker-up: ## Start Docker containers
	docker-compose up -d

docker-down: ## Stop Docker containers
	docker-compose down

docker-logs: ## Show Docker logs
	docker-compose logs -f novax-bot

docker-restart: ## Restart Docker containers
	docker-compose restart

dev: ## Run in development mode
	python -m app.main --dev