#!/bin/bash
set -e

# This script automates the deployment of the Novax trading bot to a production server.
# It assumes you have SSH access to the server and that Docker and Docker Compose are installed.

# --- Configuration ---
# SSH connection details for the production server
REMOTE_USER="root"
REMOTE_HOST="YOUR_SERVER_IP" # <-- IMPORTANT: Replace with your server's IP address
# Path to the project directory on the remote server
REMOTE_DIR="/opt/novax"
# Name of the main branch to deploy from
MAIN_BRANCH="main"

# --- Script Logic ---

echo "🚀 Starting deployment process..."

# 1. Ensure we are on the main branch and it's up to date
echo "🔄 Syncing with Git repository..."
git checkout $MAIN_BRANCH
git pull origin $MAIN_BRANCH

# 2. Build and push the Docker image to a registry (e.g., Docker Hub or GitHub Container Registry)
# This step is crucial for a clean deployment, as the server will just pull the new image.
echo "📦 Building and pushing Docker image..."
# Make sure you are logged into your container registry, e.g., `docker login`
docker-compose build
# Example for Docker Hub: docker push your-username/novax-bot:latest
# Update this line with your actual image name and registry
docker push vahidelahi777/novax:latest # Assuming this is your image name

# 3. Connect to the remote server and deploy
echo "🛰️ Connecting to remote server at $REMOTE_HOST..."
ssh $REMOTE_USER@$REMOTE_HOST << EOF
    set -e
    echo "✅ Connected to server. Preparing for deployment..."

    # Navigate to the project directory, or clone it if it doesn't exist
    if [ -d "$REMOTE_DIR" ]; then
        cd $REMOTE_DIR
        echo "Git repository found. Pulling latest changes..."
        git pull origin $MAIN_BRANCH
    else
        echo "Git repository not found. Cloning..."
        git clone https://github.com/vahidelahi777/novax.git $REMOTE_DIR
        cd $REMOTE_DIR
    fi

    # Ensure the .env file exists on the server (it should be created manually once)
    if [ ! -f ".env" ]; then
        echo "⚠️ WARNING: .env file not found on the server. Please create it manually."
        # You might want to exit here if the .env is critical for startup
        # exit 1
    fi

    # Pull the latest Docker image
    echo "📥 Pulling the latest Docker image..."
    docker-compose pull

    # Stop the current containers and restart with the new image
    echo "🔄 Restarting services with the new image..."
    docker-compose up -d --remove-orphans

    # Clean up old, unused Docker images to save space
    echo "🧹 Pruning old Docker images..."
    docker image prune -f

    echo "🎉 Deployment complete! The Novax bot is now running the latest version."
EOF

echo "✅ All steps finished."
