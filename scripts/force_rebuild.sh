#!/bin/bash

# Force rebuild script
set -e

cd "$(dirname "$0")/../docker"

echo "🧹 Cleaning up..."
docker-compose down -v

echo "🔨 Building fresh images (this will take a few minutes)..."
docker-compose build --no-cache --progress=plain

echo "🚀 Starting services..."
docker-compose up -d

echo "⏳ Waiting for services to start..."
sleep 10

echo "📊 Container status:"
docker-compose ps

echo ""
echo "📝 Recent logs:"
docker-compose logs --tail=20 novax

echo ""
echo "✅ Deployment complete!"
echo "View logs: docker-compose -f docker/docker-compose.yml logs -f novax"
