#!/bin/bash
# Final deployment after fixes

cd "$(dirname "$0")/../docker"

echo "🔨 Building novax image..."
docker compose build novax

echo ""
echo "🚀 Starting all services..."
docker compose up -d

echo ""
echo "⏳ Waiting for services to start..."
sleep 10

echo ""
echo "📊 Container status:"
docker compose ps

echo ""
echo "📝 Checking novax_trading logs..."
docker logs novax_trading --tail 20

echo ""
echo "✅ Deployment script complete!"
