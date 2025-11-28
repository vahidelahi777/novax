# GitHub Actions CI/CD Setup

This document outlines the CI/CD pipeline setup using GitHub Actions for the Novax Trading Bot.

## Workflow Overview

The CI/CD pipeline includes the following jobs:

1. **Lint and Test** - Runs on every push and PR
2. **Build and Push** - Builds and pushes Docker image on main branch pushes
3. **Deploy** - Deploys to production server on main branch pushes

## Required GitHub Secrets

Add the following secrets to your GitHub repository settings:

### Production Deployment Secrets
- `HETZNER_HOST` - Your Hetzner server IP address
- `HETZNER_USER` - SSH username for the server
- `HETZNER_SSH_KEY` - Private SSH key for server access
- `HETZNER_PORT` - SSH port (default: 22)

### Application Secrets
These should match your `.env` file variables:
- `TELEGRAM_BOT_TOKEN` - Telegram bot token
- `TELEGRAM_CHAT_ID` - Telegram chat ID for notifications
- `TWELVE_DATA_API_KEY` - Twelve Data API key
- `DATABASE_URL` - PostgreSQL connection string
- `REDIS_URL` - Redis connection string

## Environment Setup

### Local Development
1. Copy `.env.example` to `.env`
2. Fill in your API keys and configuration
3. Run `make install` to install dependencies
4. Run `make test` to run tests locally

### Production Server
Ensure your production server has:
- Docker and Docker Compose installed
- SSH access configured
- Environment variables set in `.env` file
- Proper firewall rules for database and Redis ports

## Workflow Triggers

- **Push to main/develop**: Full CI pipeline
- **Pull Request**: Linting and testing only
- **Manual dispatch**: Can be triggered manually for testing

## Branch Protection

Consider setting up branch protection rules:
- Require PR reviews
- Require status checks to pass
- Require branches to be up to date

## Monitoring

Monitor your deployments through:
- GitHub Actions logs
- Docker container logs on server
- Telegram notifications from the bot
- Application health checks

## Troubleshooting

### Common Issues

1. **SSH Connection Failed**: Check `HETZNER_SSH_KEY` format and server firewall
2. **Docker Build Failed**: Check Dockerfile and base image availability
3. **Tests Failing**: Run `make test` locally to debug
4. **Deployment Failed**: Check server resources and Docker Compose configuration

### Logs
- CI logs: GitHub Actions tab
- Application logs: `docker-compose logs novax-bot`
- Server logs: Check systemd/docker service status