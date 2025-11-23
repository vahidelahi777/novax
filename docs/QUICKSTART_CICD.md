# Quick Start: GitHub Actions CI/CD

## 🚀 5-Minute Setup

### 1. Generate SSH Key
```bash
ssh-keygen -t ed25519 -C "github-deploy" -f ~/.ssh/github_deploy_key
```

### 2. Add Public Key to Server
```bash
ssh-copy-id -i ~/.ssh/github_deploy_key.pub root@YOUR_SERVER_IP
```

### 3. Add Secrets to GitHub
Go to: `Settings` → `Secrets and variables` → `Actions` → `New repository secret`

Add these 3 secrets:
- `SERVER_HOST`: Your server IP
- `SERVER_USER`: `root`
- `SSH_PRIVATE_KEY`: Content of `~/.ssh/github_deploy_key` file

### 4. Push Workflow
```bash
git add .github/workflows/deploy.yml scripts/deploy.sh docs/
git commit -m "Add CI/CD pipeline"
git push origin main
```

### 5. Watch It Deploy! 🎉
Go to **Actions** tab on GitHub and watch the magic happen!

---

For detailed instructions, see [CICD_SETUP.md](./CICD_SETUP.md)
