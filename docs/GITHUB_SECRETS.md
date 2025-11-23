# GitHub Secrets Configuration

## Required Secrets for CI/CD

Go to: https://github.com/vahidelahi777/nova/settings/secrets/actions

Click "New repository secret" and add each of these:

---

### 1. SERVER_HOST

**Name:** `SERVER_HOST`

**Value:**
```
46.62.160.111
```

---

### 2. SERVER_USER

**Name:** `SERVER_USER`

**Value:**
```
gitman
```

---

### 3. SSH_PRIVATE_KEY

**Name:** `SSH_PRIVATE_KEY`

**Value:** (Copy the entire block below)

```
-----BEGIN OPENSSH PRIVATE KEY-----
b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtzc2gtZW
QyNTUxOQAAACAViASI5aed++3hqNEJqegAOXGY6go5df2s6ZASjY6uzwAAAKDKLDHwyiwx
8AAAAAtzc2gtZWQyNTUxOQAAACAViASI5aed++3hqNEJqegAOXGY6go5df2s6ZASjY6uzw
AAAEDMzAdWsPsuyVo0R6UoEQDe8IxHWw2QPqxXuayP9Z3KYhWIBIjlp5377eGo0Qmp6AA5
cZjqCjl1/azpkBKNjq7PAAAAG2dpdGh1Yi1hY3Rpb25zLWRlcGxveS1ub3ZheAEC
-----END OPENSSH PRIVATE KEY-----
```

⚠️ **Important:** Copy everything including the BEGIN and END lines!

---

### 4. SERVER_PORT (Optional)

**Name:** `SERVER_PORT`

**Value:**
```
22
```

---

## Verification

After adding all secrets, you should see:
- ✅ SERVER_HOST
- ✅ SERVER_USER  
- ✅ SSH_PRIVATE_KEY
- ✅ SERVER_PORT (optional)

Once added, push to `main` branch and GitHub Actions will automatically deploy! 🚀
