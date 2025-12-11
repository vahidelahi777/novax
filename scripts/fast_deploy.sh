#!/bin/bash

# Fast deployment using cached builds
# این script فقط وقتی لازم باشه rebuild می‌کنه

set -e

cd "$(dirname "$0")/.."

echo "🚀 Fast Deployment with Smart Caching"
echo "======================================"
echo ""

# Check if image exists
if docker images | grep -q "novax.*latest"; then
    echo "✅ Found existing image"
    
    # Check if requirements changed
    REQUIREMENTS_HASH=$(md5 -q requirements.txt 2>/dev/null || md5sum requirements.txt | awk '{print $1}')
    CACHE_FILE=".docker_cache_hash"
    
    if [ -f "$CACHE_FILE" ] && [ "$(cat $CACHE_FILE)" = "$REQUIREMENTS_HASH" ]; then
        echo "✅ Requirements unchanged - skipping build"
        SKIP_BUILD=true
    else
        echo "📦 Changes detected - rebuilding..."
        SKIP_BUILD=false
    fi
else
    echo "🆕 No existing image - building from scratch"
    SKIP_BUILD=false
fi

echo ""

# Build only if needed
if [ "$SKIP_BUILD" != "true" ]; then
    echo "🏗️  Building image..."
    ./scripts/smart_build.sh
    echo ""
fi

# Deploy
echo "🚀 Starting services..."
cd docker
docker-compose up -d

echo ""
echo "⏳ Waiting for services to be ready..."
sleep 5

echo ""
echo "📊 Service Status:"
docker-compose ps

echo ""
echo "✅ Deployment completed!"
echo ""
echo "📝 View logs:"
echo "   docker logs novax_trading -f"
echo ""
echo "🛑 Stop services:"
echo "   cd docker && docker-compose down"
