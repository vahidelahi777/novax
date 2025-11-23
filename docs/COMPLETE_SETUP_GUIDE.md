# Complete CI/CD Setup - Step by Step

## 🎯 Overview

This guide will set up automatic deployment from GitHub to your Hetzner server (46.62.160.111).

---

## ✅ Part 1: Configure Server (Run on Hetzner 46.62.160.111)

### 1.1 Login to Server
```bash
ssh gitman@46.62.160.111
# Password: gitman@12345
```

### 1.2 Add SSH Public Key
```bash
# Create .ssh directory
mkdir -p ~/.ssh
chmod 700 ~/.ssh

# Add GitHub Actions public key
cat >> ~/.ssh/authorized_keys << 'EOF'
ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIBWIBIjlp5377eGo0Qmp6AA5cZjqCjl1/azpkBKNjq7P github-actions-deploy-novax
EOF

chmod 600 ~/.ssh/authorized_keys
```

### 1.3 Prepare Project Directory
```bash
# Create and set ownership
sudo mkdir -p /opt/nova
sudo chown -R gitman:gitman /opt/nova
cd /opt/nova

# Clone or pull latest code
if [ ! -d .git ]; then
  git clone https://github.com/vahidelahi777/nova.git .
else
  git pull origin main
fi

# Setup environment
cp .env.example .env
nano .env  # Edit with your tokens

# Create directories with correct permissions
mkdir -p logs data models
sudo chown -R 1000:1000 logs data models
sudo chmod -R 755 logs data models

# Make deploy script executable
chmod +x scripts/deploy.sh
```

### 1.4 Ensure Docker Access
```bash
# Add gitman to docker group
sudo usermod -aG docker gitman

# Apply group changes (logout/login)
exit
ssh gitman@46.62.160.111

# Verify
docker ps
docker compose version
```

---

## ✅ Part 2: Test SSH Connection (Run on Local Machine)

```bash
# Test SSH with the new key
ssh -i ~/.ssh/novax_deploy_key gitman@46.62.160.111

# If it works without password, you're good! ✅

# Test remote command execution
ssh -i ~/.ssh/novax_deploy_key gitman@46.62.160.111 "cd /opt/nova && pwd && git status"
```

---

## ✅ Part 3: Configure GitHub Secrets

### 3.1 Go to GitHub Repository Settings
Navigate to: https://github.com/vahidelahi777/nova/settings/secrets/actions

### 3.2 Add Secrets

Click "New repository secret" for each:

#### Secret 1: SERVER_HOST
- Name: `SERVER_HOST`
- Value: `46.62.160.111`

#### Secret 2: SERVER_USER
- Name: `SERVER_USER`
- Value: `gitman`

#### Secret 3: SSH_PRIVATE_KEY
- Name: `SSH_PRIVATE_KEY`
- Value: Run `cat ~/.ssh/novax_deploy_key` and copy the entire output including BEGIN/END lines

#### Secret 4: SERVER_PORT (optional)
- Name: `SERVER_PORT`
- Value: `22`

---

## ✅ Part 4: Deploy Workflow Files

```bash
cd /tmp/novax

# Review what will be committed
git status

# Add CI/CD files
git add .github/workflows/deploy.yml
git add scripts/deploy.sh
git add docs/

# Commit
git commit -m "Setup GitHub Actions CI/CD for Hetzner deployment"

# Push to trigger first deployment
git push origin main
```

---

## ✅ Part 5: Monitor Deployment

### 5.1 Watch GitHub Actions
Go to: https://github.com/vahidelahi777/nova/actions

You should see "Deploy to Hetzner Server" workflow running!

### 5.2 Check Logs on Server
```bash
ssh gitman@46.62.160.111

# View deployment log
tail -f /opt/nova/deploy.log

# View container logs
cd /opt/nova
docker compose logs -f novax

# Check container status
docker compose ps
```

---

## 🎉 Success Indicators

After deployment completes, you should see:

✅ Green checkmark on GitHub Actions  
✅ Container `novax-trading-bot` status: "Up"  
✅ Container `novax-redis` status: "Up"  
✅ Bot logs showing "✅ All connections successful"  
✅ Messages appearing in your Telegram channel

---

## 🔧 Quick Troubleshooting

### Problem: SSH Permission Denied
```bash
# On local machine
chmod 600 ~/.ssh/novax_deploy_key

# On server
chmod 700 ~/.ssh
chmod 600 ~/.ssh/authorized_keys
```

### Problem: Docker Permission Denied
```bash
# On server
sudo usermod -aG docker gitman
exit
# Login again
```

### Problem: Cannot Write to /opt/nova
```bash
# On server
sudo chown -R gitman:gitman /opt/nova
```

### Problem: Container Keeps Restarting
```bash
# Check logs
docker compose logs novax

# Common fixes:
# 1. Check .env file exists and has correct values
# 2. Fix permissions: sudo chown -R 1000:1000 logs/ data/ models/
# 3. Restart: docker compose down && docker compose up -d
```

---

## 📋 Verification Checklist

- [ ] SSH key added to server
- [ ] Can SSH without password: `ssh -i ~/.ssh/novax_deploy_key gitman@46.62.160.111`
- [ ] /opt/nova directory exists and owned by gitman
- [ ] .env file configured with tokens
- [ ] GitHub secrets added (all 3-4 secrets)
- [ ] Workflow pushed to GitHub
- [ ] GitHub Actions shows green ✅
- [ ] Containers running: `docker compose ps`
- [ ] Bot connected to Telegram

---

## 🚀 Next Steps

Now every time you push to `main` branch:
1. GitHub Actions triggers automatically
2. Connects to your server
3. Pulls latest code
4. Builds Docker images
5. Restarts containers
6. Bot starts analyzing markets!

You can also trigger manual deployment:
- Go to Actions tab → "Deploy to Hetzner Server" → "Run workflow"

---

**Need Help?** Check the logs:
- GitHub: https://github.com/vahidelahi777/nova/actions
- Server: `tail -f /opt/nova/deploy.log`
- Containers: `docker compose logs -f`
