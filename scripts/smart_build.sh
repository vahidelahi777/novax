#!/bin/bash

# Smart build script with caching
# این script از Docker layer caching استفاده می‌کنه

set -e

cd "$(dirname "$0")/.."

echo "🏗️  Building Novax with optimized caching..."
echo ""

# Check if requirements changed
REQUIREMENTS_HASH=$(md5 -q requirements.txt 2>/dev/null || md5sum requirements.txt | awk '{print $1}')
CACHE_FILE=".docker_cache_hash"

if [ -f "$CACHE_FILE" ]; then
    OLD_HASH=$(cat "$CACHE_FILE")
    if [ "$REQUIREMENTS_HASH" = "$OLD_HASH" ]; then
        echo "✅ Requirements unchanged - using cached dependencies"
        USE_CACHE="--cache-from novax:latest"
    else
        echo "📦 Requirements changed - rebuilding dependencies layer"
        USE_CACHE=""
    fi
else
    echo "🆕 First build - no cache available"
    USE_CACHE=""
fi

echo ""
echo "Building Docker image..."
docker build \
    -f docker/Dockerfile \
    -t novax:latest \
    $USE_CACHE \
    .

# Save hash for next build
echo "$REQUIREMENTS_HASH" > "$CACHE_FILE"

echo ""
echo "✅ Build completed successfully!"
echo ""
echo "Image layers:"
docker images novax:latest --format "table {{.Repository}}\t{{.Tag}}\t{{.Size}}\t{{.CreatedAt}}"
echo ""
echo "💡 Tip: Code changes will use cached dependency layers"
echo "   Only rebuilding when requirements.txt changes"
