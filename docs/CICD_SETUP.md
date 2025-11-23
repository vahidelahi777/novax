# GitHub Actions CI/CD Setup Guide

This guide will help you set up automatic deployment to your Hetzner server whenever you push to the `main` branch.

## 📋 Prerequisites

- GitHub repository with your code
- Hetzner server with Docker and Docker Compose installed
- SSH access to your server

---

## 🔧 Step 1: Generate SSH Key Pair (if you don't have one)

On your **local machine** or **server**:

```bash
# Generate SSH key pair
ssh-keygen -t ed25519 -C "github-actions-deploy" -f ~/.ssh/github_deploy_key

# This creates two files:
# - github_deploy_key (private key - for GitHub)
# - github_deploy_key.pub (public key - for server)
```

---

## 🔐 Step 2: Add Public Key to Server

On your **Hetzner server**:

```bash
# Copy the public key content
cat ~/.ssh/github_deploy_key.pub

# Add it to authorized_keys
mkdir -p ~/.ssh
echo "YOUR_PUBLIC_KEY_CONTENT" >> ~/.ssh/authorized_keys
chmod 600 ~/.ssh/authorized_keys
chmod 700 ~/.ssh
```

Or if you generated the key locally:

```bash
# From local machine, copy public key to server
ssh-copy-id -i ~/.ssh/github_deploy_key.pub root@YOUR_SERVER_IP
```

---

## 🎯 Step 3: Add Secrets to GitHub Repository

1. Go to your GitHub repository
2. Navigate to **Settings** → **Secrets and variables** → **Actions**
3. Click **New repository secret** and add the following:

### Required Secrets:

| Secret Name | Value | Description |
|-------------|-------|-------------|
| `SERVER_HOST` | `your.server.ip` | Your Hetzner server IP address |
| `SERVER_USER` | `root` | SSH username (usually root) |
| `SSH_PRIVATE_KEY` | `<private key content>` | Content of `github_deploy_key` file |
| `SERVER_PORT` | `22` | SSH port (optional, defaults to 22) |

### How to get SSH_PRIVATE_KEY content:

```bash
# Display private key content
cat ~/.ssh/github_deploy_key

# Copy the entire output including:
# -----BEGIN OPENSSH PRIVATE KEY-----
# ... key content ...
# -----END OPENSSH PRIVATE KEY-----
```

Paste this entire content into the `SSH_PRIVATE_KEY` secret.

---

## 🚀 Step 4: Prepare Server

On your **Hetzner server**:

```bash
# Ensure project is cloned
cd /opt
git clone https://github.com/vahidelahi777/nova.git nova
cd nova

# Set up .env file
cp .env.example .env
nano .env  # Configure with your tokens

# Create required directories and set permissions
mkdir -p logs data models
chown -R 1000:1000 logs data models

# Make deploy script executable
chmod +x scripts/deploy.sh

# Test manual deployment
./scripts/deploy.sh
```

---

## ✅ Step 5: Commit and Push Workflow

On your **local machine**:

```bash
cd /tmp/novax

# Add the workflow files
git add .github/workflows/deploy.yml
git add scripts/deploy.sh

# Commit
git commit -m "Add GitHub Actions CI/CD workflow"

# Push to GitHub
git push origin main
```

---

## 🎉 Step 6: Verify Deployment

1. Go to your GitHub repository
2. Click on **Actions** tab
3. You should see the "Deploy to Hetzner Server" workflow running
4. Click on it to see live logs

The workflow will:
- ✅ Pull latest code from GitHub
- ✅ Build Docker images
- ✅ Restart containers
- ✅ Show container status and logs

---

## 🔄 How It Works

### Automatic Deployment:
Every time you push to `main` branch, GitHub Actions will:
1. Connect to your server via SSH
2. Pull latest code
3. Build and restart containers
4. Verify deployment success

### Manual Deployment:
You can also trigger deployment manually:
1. Go to **Actions** tab on GitHub
2. Select "Deploy to Hetzner Server" workflow
3. Click **Run workflow** → **Run workflow**

---

## 🐛 Troubleshooting

### Issue: SSH Connection Failed

```bash
# Test SSH connection locally
ssh -i ~/.ssh/github_deploy_key root@YOUR_SERVER_IP

# Check server SSH logs
tail -f /var/log/auth.log
```

### Issue: Permission Denied on /opt/nova

```bash
# On server, fix ownership
chown -R root:root /opt/nova
chmod -R 755 /opt/nova
```

### Issue: Docker Compose Command Not Found

```bash
# Verify Docker Compose is installed
docker compose version

# If not, install it
apt-get update
apt-get install docker-compose-plugin
```

### Issue: Container Keeps Restarting

```bash
# Check logs on server
cd /opt/nova
docker compose logs -f novax

# Common issues:
# - Missing .env file
# - Wrong permissions on logs directory
# - Invalid Telegram credentials
```

---

## 📊 Monitoring Deployments

### View Deployment Logs on Server:

```bash
# Real-time logs
tail -f /opt/nova/deploy.log

# Container logs
docker compose logs -f novax

# Container status
docker compose ps
```

### GitHub Actions Logs:
- All deployment logs are visible in GitHub Actions tab
- You can download logs for debugging

---

## 🔒 Security Best Practices

1. **Never commit `.env` file** - it's in `.gitignore`
2. **Use strong SSH keys** - ED25519 is recommended
3. **Limit SSH access** - consider using fail2ban
4. **Rotate keys periodically** - update GitHub secrets
5. **Use separate deploy user** - instead of root (optional)

---

## 🎯 Next Steps

### Optional Enhancements:

1. **Add Telegram Notifications:**
   Uncomment lines in `scripts/deploy.sh` to get deployment notifications

2. **Add Health Checks:**
   Create a health check endpoint and verify it in workflow

3. **Add Rollback:**
   Keep previous Docker images for quick rollback

4. **Add Staging Environment:**
   Create a `staging` branch for testing before production

5. **Add Tests:**
   Run `test_bot.py` in CI before deploying

---

## 📝 Example Enhanced Workflow (Optional)

```yaml
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      - name: Install dependencies
        run: pip install -r requirements.txt
      - name: Run tests
        run: python -m pytest tests/
  
  deploy:
    needs: test
    runs-on: ubuntu-latest
    # ... rest of deploy job
```

---

## 📞 Support

If you encounter issues:
1. Check GitHub Actions logs
2. Check server logs: `docker compose logs`
3. Review deployment log: `/opt/nova/deploy.log`

---

**Last Updated:** November 23, 2025  
**Version:** 1.0
