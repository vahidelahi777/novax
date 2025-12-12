#!/bin/bash

# Create local PostgreSQL database for Novax development
# This script creates a local database and applies migrations

set -e

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${GREEN}🗄️  Novax Database Setup${NC}"
echo "================================"

# Check if PostgreSQL is installed
if ! command -v psql &> /dev/null; then
    echo -e "${RED}❌ PostgreSQL is not installed${NC}"
    echo "Please install PostgreSQL first:"
    echo "  macOS: brew install postgresql@16"
    echo "  Ubuntu: sudo apt install postgresql-16"
    exit 1
fi

# Check if PostgreSQL is running
if ! pg_isready &> /dev/null; then
    echo -e "${YELLOW}⚠️  PostgreSQL is not running${NC}"
    echo "Starting PostgreSQL..."
    
    # Try to start PostgreSQL based on OS
    if [[ "$OSTYPE" == "darwin"* ]]; then
        brew services start postgresql@16
    else
        sudo systemctl start postgresql
    fi
    
    sleep 2
fi

# Database configuration
DB_NAME="${1:-novax}"
DB_USER="${2:-novax}"
DB_PASSWORD="${3:-novax123}"
DB_HOST="localhost"
DB_PORT="5432"

echo ""
echo "Database Configuration:"
echo "  Name: ${DB_NAME}"
echo "  User: ${DB_USER}"
echo "  Host: ${DB_HOST}"
echo "  Port: ${DB_PORT}"
echo ""

# Create database user if doesn't exist
echo -e "${GREEN}📝 Creating database user...${NC}"
psql -U postgres -tc "SELECT 1 FROM pg_user WHERE usename = '${DB_USER}'" | grep -q 1 || \
    psql -U postgres -c "CREATE USER ${DB_USER} WITH PASSWORD '${DB_PASSWORD}';"

# Create database if doesn't exist
echo -e "${GREEN}📝 Creating database...${NC}"
psql -U postgres -tc "SELECT 1 FROM pg_database WHERE datname = '${DB_NAME}'" | grep -q 1 || \
    psql -U postgres -c "CREATE DATABASE ${DB_NAME} OWNER ${DB_USER};"

# Grant privileges
echo -e "${GREEN}🔐 Granting privileges...${NC}"
psql -U postgres -c "GRANT ALL PRIVILEGES ON DATABASE ${DB_NAME} TO ${DB_USER};"
psql -U postgres -d ${DB_NAME} -c "GRANT ALL ON SCHEMA public TO ${DB_USER};"

# Set DATABASE_URL environment variable
export DATABASE_URL="postgresql://${DB_USER}:${DB_PASSWORD}@${DB_HOST}:${DB_PORT}/${DB_NAME}"

echo ""
echo -e "${GREEN}✅ Database created successfully!${NC}"
echo ""
echo "DATABASE_URL: ${DATABASE_URL}"
echo ""
echo "Add this to your .env file:"
echo "DATABASE_URL=${DATABASE_URL}"
echo ""

# Ask if user wants to create .env file
read -p "Create .env file with this configuration? (y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    if [ -f .env ]; then
        echo -e "${YELLOW}⚠️  .env file already exists. Creating backup...${NC}"
        cp .env .env.backup
    fi
    
    cp .env.example .env
    
    # Update DATABASE_URL in .env
    if [[ "$OSTYPE" == "darwin"* ]]; then
        sed -i '' "s|DATABASE_URL=.*|DATABASE_URL=${DATABASE_URL}|g" .env
    else
        sed -i "s|DATABASE_URL=.*|DATABASE_URL=${DATABASE_URL}|g" .env
    fi
    
    echo -e "${GREEN}✅ .env file created/updated${NC}"
fi

echo ""
echo -e "${GREEN}🚀 Next Steps:${NC}"
echo "1. Run migrations: python scripts/migrate.py init"
echo "2. Apply migrations: python scripts/migrate.py upgrade"
echo "3. Start Novax: python -m novax.app.main"
echo ""
