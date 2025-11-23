# Hetzner Server Setup for CI/CD

## 🔐 Step 1: Add SSH Key to Server

Login to your server and run these commands:

```bash
# SSH into server
ssh gitman@46.62.160.111
# Password: gitman@12345

# Create .ssh directory
mkdir -p ~/.ssh
chmod 700 ~/.ssh

# Add the GitHub Actions public key
echo 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIBWIBIjlp5377eGo0Qmp6AA5cZjqCjl1/azpkBKNjq7P github-actions-deploy-novax' >> ~/.ssh/authorized_keys
chmod 600 ~/.ssh/authorized_keys

# Verify
cat ~/.ssh/authorized_keys
```

## 🧪 Step 2: Test SSH Connection

From your local machine:

```bash
ssh -i ~/.ssh/novax_deploy_key gitman@46.62.160.111
```

If it connects without asking for password, you're good! ✅

## 📦 Step 3: Prepare Project Directory on Server

On the server:

```bash
# Create project directory
sudo mkdir -p /opt/nova
sudo chown -R gitman:gitman /opt/nova

# Clone repository (if not already done)
cd /opt/nova
git clone https://github.com/vahidelahi777/nova.git .

# Or if already cloned, pull latest
git pull origin main

# Setup .env file
cp .env.example .env
nano .env  # Configure your tokens

# Create and set permissions for directories
mkdir -p logs data models
chown -R 1000:1000 logs data models
chmod -R 755 logs data models

# Make deploy script executable
chmod +x scripts/deploy.sh
```

## 🔑 Step 4: Add Secrets to GitHub

Go to: https://github.com/vahidelahi777/nova/settings/secrets/actions

Add these secrets:

### 1. SERVER_HOST
```
46.62.160.111
```

### 2. SERVER_USER
```
gitman
```

### 3. SSH_PRIVATE_KEY

Run this on your local machine to get the private key:
```bash
cat ~/.ssh/novax_deploy_key
```

Copy the ENTIRE output (including BEGIN and END lines) and paste into GitHub secret.

### 4. SERVER_PORT (optional)
```
22
```

## ✅ Step 5: Verify Setup

### Test on Server:
```bash
# On server, test Docker
docker --version
docker compose version

# Test git
cd /opt/nova
git status

# Test permissions
ls -la logs/ data/ models/
```

### Test SSH from Local:
```bash
ssh -i ~/.ssh/novax_deploy_key gitman@46.62.160.111 "cd /opt/nova && pwd && git status"
```

## 🚀 Step 6: Trigger First Deployment

```bash
# Commit and push the CI/CD files
git add .github/ scripts/ docs/
git commit -m "Setup GitHub Actions CI/CD"
git push origin main
```

Then watch it deploy:
https://github.com/vahidelahi777/nova/actions

## 🔧 Troubleshooting

### Can't SSH with Key
```bash
# Check permissions on local key
chmod 600 ~/.ssh/novax_deploy_key

# Check permissions on server
ssh gitman@46.62.160.111
chmod 700 ~/.ssh
chmod 600 ~/.ssh/authorized_keys
```

### Permission Denied on /opt/nova
```bash
sudo chown -R gitman:gitman /opt/nova
sudo chmod -R 755 /opt/nova
```

### Docker Permission Denied
```bash
# Add gitman to docker group
sudo usermod -aG docker gitman

# Then logout and login again
exit
ssh gitman@46.62.160.111
```

---

## 📋 Quick Checklist

- [ ] SSH key added to server
- [ ] Can SSH without password
- [ ] /opt/nova directory exists and owned by gitman
- [ ] .env file configured
- [ ] logs/data/models directories created with correct permissions
- [ ] GitHub secrets added (SERVER_HOST, SERVER_USER, SSH_PRIVATE_KEY)
- [ ] Docker and Docker Compose installed
- [ ] gitman user in docker group

Once all checked, push to GitHub and watch it deploy automatically! 🎉
