#!/bin/bash

# Quick deployment script
# Usage: ./deploy.sh

set -e

echo "🚀 Novax Quick Deploy"
echo ""

# Go to docker directory
cd "$(dirname "$0")/docker"

# Stop existing containers
echo "📦 Stopping existing containers..."
docker compose down

# Build with latest code
echo "🔨 Building Docker images..."
docker compose build novax monitor

# Start all services
echo "▶️  Starting services..."
docker compose up -d

# Wait a bit for services to start
sleep 5

# Show status
echo ""
echo "📊 Services Status:"
docker compose ps

echo ""
echo "✅ Deployment complete!"
echo ""
echo "📝 View logs:"
echo "  docker compose -f docker/docker-compose.yml logs -f novax"
echo ""
echo "🛑 Stop services:"
echo "  docker compose -f docker/docker-compose.yml down"
