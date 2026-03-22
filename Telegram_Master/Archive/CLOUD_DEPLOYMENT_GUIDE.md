# FREE Cloud Deployment Guide (No Credit Card Required)

## Option 1: GitHub Actions (RECOMMENDED) ⭐

### Setup (takes 5 minutes):

1. **Push to GitHub**
   ```bash
   cd d:\Backups\Telegram_Master
   git init
   git add .
   git commit -m "Initial commit"
   git branch -M main
   git remote add origin https://github.com/YOUR_USERNAME/Telegram_Master.git
   git push -u origin main
   ```

2. **Add Secrets to GitHub**
   - Go to: Settings → Secrets and variables → Actions
   - Click "New repository secret" and add:
     - `RELAY_SRC`: your source channel (e.g., @mychannel)
     - `RELAY_TGT`: your target channel
     - `TELEGRAM_API_ID`: from https://my.telegram.org
     - `TELEGRAM_API_HASH`: from https://my.telegram.org
     - `TELEGRAM_PHONE`: your Telegram phone number

3. **Done!** 
   - The workflow runs automatically on schedule (daily at midnight UTC)
   - Or trigger manually from Actions tab
   - Progress saves to Git automatically

### Storage: Uses GitHub's 3GB free limit per repo ✅

**Costs:** FREE forever

---

## Option 2: Render.com (Free Tier)

1. Go to https://render.com
2. Sign up (no credit card needed for free tier)
3. Create "New" → "Web Service"
4. Connect your GitHub repo
5. Settings:
   - Name: `telegram-master`
   - Environment: Docker
   - Region: Choose closest to you
   - Free plan: 0.5GB RAM, but enough for this

**Costs:** FREE (with limitations)

---

## Option 3: Replit (Free Tier)

1. Go to https://replit.com
2. Click "Create" → "Import from GitHub"
3. Paste: https://github.com/YOUR_USERNAME/Telegram_Master
4. Click "Import"
5. It auto-runs when you visit

**Costs:** FREE (with limitations)

---

## Option 4: Self-Hosted on Your PC (24/7)

Run this to keep it running even when you close the terminal:

```bash
# Install Task Scheduler trigger
# Create scheduled task to run daily at midnight
$trigger = New-JobTrigger -Daily -At 12:00am
$action = New-ScheduledTaskAction -Execute "python" -Argument "d:\Backups\Telegram_Master\Telegram_Master\main.py"
Register-ScheduledTask -TaskName "TelegramMaster" -Trigger $trigger -Action $action -RunLevel Highest
```

**Costs:** FREE (electricity only)

---

## Quick Start - GitHub Actions Method:

```powershell
# 1. Initialize Git repo
cd d:\Backups\Telegram_Master
git init
git add .
git commit -m "Initial commit"

# 2. Create GitHub repo at https://github.com/new
# 3. Push code
git remote add origin https://github.com/YOUR_USERNAME/Telegram_Master.git
git push -u origin main

# 4. Add secrets in GitHub (Settings → Secrets)
# 5. .github/workflows/deploy.yml runs automatically!
```

---

## Need Help?

- **GitHub Actions not triggering?** Check: Actions tab → Workflows tab → Click "deploy" → Scroll down to see logs
- **Files not saving?** Make sure git commits are pushed
- **Want to run manually?** Go to Actions tab → Click "Run workflow" button

**Choose Option 1 (GitHub Actions) for the simplest setup! 🚀**
