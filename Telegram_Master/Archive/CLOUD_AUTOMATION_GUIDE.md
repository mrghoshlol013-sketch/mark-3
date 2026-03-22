# ☁️ Telegram Master - Cloud Automation Setup

## 🚀 Upgraded Cloud Automation!

Your workflow now supports **3 different automation modes** that you can configure entirely through GitHub Secrets—no code changes needed!

---

## 📋 Three Automation Modes

### **Mode 1: Relay (DEFAULT)** 🔄
Download messages from one channel and reupload to another.

**What you need in GitHub Secrets:**
- `RELAY_SRC`: Source channel (e.g., `@newsChannel`)
- `RELAY_TGT`: Target channel (e.g., `@myArchive`)

**Set this as default:** Don't add `OPERATION_MODE` variable (it defaults to relay)

---

### **Mode 2: Upload Folder** 📁
Automatically upload files from a folder to a Telegram channel.

**What you need in GitHub Secrets:**
- `OPERATION_MODE`: Set to `upload-folder`
- `UPLOAD_FOLDER`: Path to folder (e.g., `/app/storage/uploads`)
- `UPLOAD_TARGET`: Target channel (e.g., `@myChannel`)

---

### **Mode 3: Broadcast** 📢
Download from one source, upload to multiple target channels.

**What you need in GitHub Secrets:**
- `OPERATION_MODE`: Set to `broadcast`
- `BROADCAST_SRC`: Source channel (e.g., `@newsSource`)
- `BROADCAST_TARGETS`: Multiple targets (e.g., `@channel1,@channel2,@channel3`)

---

## ⚙️ Setup Instructions

### **Step 1: Add Session Files (One-time)**

```powershell
cd d:\Backups\Telegram_Master
git add Telegram_Master/sessions/*.session
git commit -m "Add Telegram sessions"
git push origin main
```

⚠️ **Only do this if your repo is PRIVATE!**

---

### **Step 2: Configure GitHub Secrets**

Go to: **https://github.com/FantasyLol01/Mark-2/settings/secrets/actions**

#### **For Relay Mode (RECOMMENDED - Default):**
```
Secret Name         | Value
────────────────────|──────────────────
RELAY_SRC           | @sourceChannel or 123456789
RELAY_TGT           | @targetChannel or 987654321
TELEGRAM_API_ID     | 12345678
TELEGRAM_API_HASH   | abc123def456...
```

#### **For Upload Folder Mode:**
```
Secret Name         | Value
────────────────────|──────────────────
OPERATION_MODE      | upload-folder
UPLOAD_FOLDER       | /app/storage/uploads
UPLOAD_TARGET       | @destinationChannel
TELEGRAM_API_ID     | 12345678
TELEGRAM_API_HASH   | abc123def456...
```

#### **For Broadcast Mode:**
```
Secret Name         | Value
────────────────────|──────────────────
OPERATION_MODE      | broadcast
BROADCAST_SRC       | @sourceChannel
BROADCAST_TARGETS   | @channel1,@channel2,@channel3
TELEGRAM_API_ID     | 12345678
TELEGRAM_API_HASH   | abc123def456...
```

---

## 📝 How to Switch Modes

### **Switch from Relay → Upload Folder:**
1. Go to: https://github.com/FantasyLol01/Mark-2/settings/secrets/actions
2. Add/Edit: `OPERATION_MODE` = `upload-folder`
3. Add: `UPLOAD_FOLDER` and `UPLOAD_TARGET`
4. Next run: Workflow automatically uses upload-folder mode

### **Switch back to Relay:**
1. Delete or update `OPERATION_MODE` variable (or set to empty)
2. Workflow reverts to relay mode automatically

---

## 🧪 Testing Your Automation

### **Option 1: Manual Trigger (No waiting for schedule)**
1. Go to: https://github.com/FantasyLol01/Mark-2/actions
2. Click on **"Deploy to GitHub Actions"** workflow
3. Click **"Run workflow"** button
4. Watch the logs in real-time

### **Option 2: Scheduled Run**
- Workflow runs automatically **every day at midnight UTC**
- Edit `.github/workflows/deploy.yml` to change schedule

---

## 📊 Schedule Customization

Edit `.github/workflows/deploy.yml` to change when it runs:

```yaml
on:
  schedule:
    # Daily at midnight UTC (current)
    - cron: '0 0 * * *'
    
    # Every 6 hours
    # - cron: '0 */6 * * *'
    
    # Every Monday at 9 AM UTC
    # - cron: '0 9 * * 1'
    
    # Every Friday at 5 PM UTC
    # - cron: '0 17 * * 5'
```

Then push:
```powershell
git add .github/workflows/deploy.yml
git commit -m "Change automation schedule"
git push origin main
```

---

## ✅ Checklist Before First Run

- [ ] Session files committed to repo
- [ ] `config/accounts.json` updated
- [ ] GitHub Secrets added (at least RELAY_SRC + RELAY_TGT)
- [ ] `TELEGRAM_API_ID` and `TELEGRAM_API_HASH` set
- [ ] Repository is PRIVATE (protect your sessions!)
- [ ] Tested manually via Actions tab

---

## 🔍 Monitoring Automation Runs

1. Go to: https://github.com/FantasyLol01/Mark-2/actions
2. Click on the latest workflow run
3. Click on **"telegram-master"** job
4. Expand **"Run Telegram Master"** section
5. Check the logs for:
   - ✅ Success: `✅ Headless login: [Your Name]`
   - ✅ Completed: `Downloaded and reuploaded X messages`
   - ❌ Errors: `❌ [Error description]`

---

## 🐛 Troubleshooting

### **"Not authorized" Error**
- **Cause:** Session file expired
- **Fix:** Delete old session, run locally to re-authenticate
  ```powershell
  rm Telegram_Master/sessions/*.session
  cd Telegram_Master
  python main.py  # Login interactively
  ```
- Then commit and push the new session file

### **"RELAY_SRC not found" Error**
- **Cause:** Channel doesn't exist or secret not set
- **Fix:** 
  - Check GitHub Secrets are added
  - Verify channel name is correct
  - Try with channel ID instead: `123456789`

### **"No accounts detected"**
- **Cause:** Session files not in repo
- **Fix:** 
  ```powershell
  git add Telegram_Master/sessions/*.session
  git commit -m "Add sessions"
  git push origin main
  ```

### **Workflow doesn't run at scheduled time**
- **Cause:** Scheduled workflows need commits in last 60 days
- **Fix:** Make a small change and push
  ```powershell
  echo "# Updated" >> README.md
  git add README.md
  git commit -m "Update"
  git push origin main
  ```

---

## 💡 Quick Examples

### **Example 1: Relay from news source to archive**
```
OPERATION_MODE: (leave empty or delete)
RELAY_SRC: @bbc_news
RELAY_TGT: @my_news_archive
```
→ Downloads all messages from @bbc_news and uploads to @my_news_archive

### **Example 2: Broadcast to 3 channels**
```
OPERATION_MODE: broadcast
BROADCAST_SRC: @media_source
BROADCAST_TARGETS: @channel_a,@channel_b,@channel_c
```
→ Downloads from @media_source once, uploads to all 3 channels

### **Example 3: Upload folder to channel**
```
OPERATION_MODE: upload-folder
UPLOAD_FOLDER: /app/storage/uploads
UPLOAD_TARGET: @my_uploads
```
→ Uploads all files from uploads folder to @my_uploads

---

## 🎯 Next Steps

1. **Add your secrets** → https://github.com/FantasyLol01/Mark-2/settings/secrets/actions
2. **Test manually** → Actions tab → "Run workflow"
3. **Monitor logs** → Click the workflow run to see details
4. **Let it run automatically** → Runs every day at midnight UTC!

**Your cloud automation is ready! 🚀**
