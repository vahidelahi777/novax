#!/bin/bash
# Setup script to configure SSH access on Hetzner server for GitHub Actions

echo "🔧 Setting up SSH access on Hetzner server..."
echo ""

# Public key to add
PUBLIC_KEY="ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIBWIBIjlp5377eGo0Qmp6AA5cZjqCjl1/azpkBKNjq7P github-actions-deploy-novax"

echo "Run these commands on your Hetzner server (46.62.160.111):"
echo ""
echo "# Login to server"
echo "ssh gitman@46.62.160.111"
echo ""
echo "# Create .ssh directory if it doesn't exist"
echo "mkdir -p ~/.ssh"
echo "chmod 700 ~/.ssh"
echo ""
echo "# Add public key"
echo "echo '$PUBLIC_KEY' >> ~/.ssh/authorized_keys"
echo "chmod 600 ~/.ssh/authorized_keys"
echo ""
echo "# Verify it was added"
echo "cat ~/.ssh/authorized_keys"
echo ""
echo "✅ After running these commands, test the connection:"
echo "ssh -i ~/.ssh/novax_deploy_key gitman@46.62.160.111"
