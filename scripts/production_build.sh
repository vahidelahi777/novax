#!/bin/bash

# Production Build Script - بهترین روش برای build
# این script تمام مراحل رو با monitoring انجام میده

set -e

cd "$(dirname "$0")/.."

echo "🚀 Novax Production Build"
echo "=========================="
echo ""

# Check prerequisites
echo "📋 Checking prerequisites..."
if ! command -v docker &> /dev/null; then
    echo "❌ Docker not found. Please install Docker first."
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo "❌ docker-compose not found. Please install docker-compose first."
    exit 1
fi
echo "✅ Docker and docker-compose found"
echo ""

# Check .env file
if [ ! -f "config/.env" ]; then
    echo "⚠️  config/.env not found. Creating from example..."
    if [ -f "config/.env.example" ]; then
        cp config/.env.example config/.env
        echo "✅ Created config/.env - Please edit it with your API keys"
    else
        echo "❌ config/.env.example not found"
        exit 1
    fi
fi
echo "✅ Environment file exists"
echo ""

# Show context size
CONTEXT_SIZE=$(du -sh . 2>/dev/null | awk '{print $1}')
echo "📦 Build context size: $CONTEXT_SIZE"
echo ""

# Stop existing containers
echo "🛑 Stopping existing containers..."
cd docker
docker-compose down 2>/dev/null || true
cd ..
echo ""

# Build images
echo "🏗️  Building Docker images (this may take 2-3 minutes)..."
echo "   Stage 1: Installing system dependencies..."
echo "   Stage 2: Installing Python packages (cached if unchanged)..."
echo "   Stage 3: Copying application code..."
echo ""

cd docker

# Build with output
docker-compose build novax 2>&1 | while IFS= read -r line; do
    # Show important lines
    if echo "$line" | grep -qE "(Step|=>|ERROR|Successfully|CACHED|exporting)"; then
        echo "$line"
    fi
    
    # Show package installation progress
    if echo "$line" | grep -qE "(Collecting|Installing|Successfully installed)"; then
        echo "   📦 $line"
    fi
done

BUILD_EXIT_CODE=${PIPESTATUS[0]}

if [ $BUILD_EXIT_CODE -ne 0 ]; then
    echo ""
    echo "❌ Build failed with exit code $BUILD_EXIT_CODE"
    exit $BUILD_EXIT_CODE
fi

echo ""
echo "✅ Build completed successfully!"
echo ""

# Check images
echo "📊 Image Info:"
docker images novax --format "table {{.Repository}}\t{{.Tag}}\t{{.Size}}\t{{.CreatedAt}}" | head -2
echo ""

# Start services
echo "🚀 Starting services..."
docker-compose up -d

echo ""
echo "⏳ Waiting for services to initialize..."
sleep 10

echo ""
echo "📊 Service Status:"
docker-compose ps

echo ""
echo "✅ Deployment completed!"
echo ""
echo "📝 Useful commands:"
echo "   View logs:        docker logs novax_trading -f"
echo "   Check status:     cd docker && docker-compose ps"
echo "   Stop services:    cd docker && docker-compose down"
echo "   Restart:          cd docker && docker-compose restart novax"
echo ""
echo "🔍 Quick health check:"
docker logs novax_trading --tail 20 2>&1 | head -15

cd ..
