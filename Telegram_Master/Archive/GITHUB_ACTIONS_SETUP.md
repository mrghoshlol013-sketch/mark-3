# GitHub Actions Setup Guide for Telegram Master

## ✅ Workflow is Ready!

Your GitHub Actions workflow now runs in **headless cloud mode** and will:
- ✅ Run automatically **daily at midnight UTC** (configured in `deploy.yml`)
- ✅ Use environment variables instead of interactive prompts
- ✅ Relay Telegram messages from source → target channel

---

## 🔐 What You Need to Configure

### **Option A: Using Session Files (RECOMMENDED)**

1. **Generate or copy your Telegram session file**
   - Your session files are in: `Telegram_Master/sessions/` (e.g., `8801342521140.session`)
   - These authenticate you to Telegram without needing to re-login

2. **Commit session files to GitHub (PRIVATE REPO ONLY)**
   ```powershell
   cd d:\Backups\Telegram_Master
   git add Telegram_Master/sessions/*.session
   git commit -m "Add Telegram session files"
   git push origin main
   ```

   ⚠️ **IMPORTANT:** Only do this if the repo is **PRIVATE** (which it is!)

3. **Update `config/accounts.json`**
   
   Make sure your `config/accounts.json` looks like this:
   ```json
   [
     {
       "name": "MyAccount",
       "phone": "+10000000000",
       "api_id": 12345678,
       "api_hash": "your_api_hash_here",
       "session_file": "sessions/8801342521140.session"
     }
   ]
   ```

4. **Add GitHub Secrets** (https://github.com/FantasyLol01/Mark-2/settings/secrets/actions)
   - `RELAY_SRC`: `@sourceChannel` (source channel to relay FROM)
   - `RELAY_TGT`: `@targetChannel` (target channel to relay TO)
   - `TELEGRAM_API_ID`: Your API ID from https://my.telegram.org
   - `TELEGRAM_API_HASH`: Your API hash from https://my.telegram.org

---

### **Option B: Using StringSession (More Secure)**

If you don't want to commit session files, use StringSession:

1. **Get your StringSession**
   ```powershell
   cd d:\Backups\Telegram_Master\Telegram_Master
   python -c "
   from telethon.sync import TelegramClient
   from telethon.sessions import StringSession
   
   api_id = YOUR_API_ID
   api_hash = 'YOUR_API_HASH'
   
   with TelegramClient(StringSession(), api_id, api_hash) as client:
       print('StringSession:', client.session.save())
   "
   ```

2. **Add as GitHub Secret**
   - `TELEGRAM_STRING_SESSION`: (your string session)

3. **Update workflow** to use StringSession:
   ```yaml
   env:
     TELEGRAM_STRING_SESSION: ${{ secrets.TELEGRAM_STRING_SESSION }}
   ```

---

## 🔧 GitHub Secrets You Need

Go to: **https://github.com/FantasyLol01/Mark-2/settings/secrets/actions**

Add these secrets:

| Secret Name | Value | Example |
|------------|-------|---------|
| `RELAY_SRC` | Source channel link | `@mySourceChannel` or `12345678` |
| `RELAY_TGT` | Target channel link | `@myTargetChannel` or `87654321` |
| `TELEGRAM_API_ID` | From my.telegram.org | `12345678` |
| `TELEGRAM_API_HASH` | From my.telegram.org | `abc123def456...` |

---

## 🚀 Testing the Workflow

1. Go to: https://github.com/FantasyLol01/Mark-2/actions
2. Click on **"deploy"** workflow
3. Click **"Run workflow"** button
4. Watch the logs for output

### Expected Output:
```
✅ Headless login: YourName (@yourUsername)
✅ Starting relay from @source → @target
✅ Downloaded and reuploaded X messages
```

### If it Fails:
- Check the **Actions logs** for error messages
- Common errors:
  - ❌ `Not authorized` → Session file invalid or expired
  - ❌ `No accounts` → `accounts.json` not configured
  - ❌ `Relay needs RELAY_SRC + RELAY_TGT` → GitHub Secrets not set

---

## 📋 Checklist Before First Run

- [ ] ✅ Session files committed to `Telegram_Master/sessions/`
- [ ] ✅ `config/accounts.json` updated with correct paths
- [ ] ✅ GitHub Secrets added (RELAY_SRC, RELAY_TGT, TELEGRAM_API_ID, TELEGRAM_API_HASH)
- [ ] ✅ Repository is PRIVATE (never expose session files in public repos!)
- [ ] ✅ Workflow YAML has `--cloud --cmd relay` flags

---

## 📅 Schedule Customization

Edit `.github/workflows/deploy.yml` to change run schedule:

```yaml
on:
  schedule:
    # Run every day at midnight UTC
    - cron: '0 0 * * *'
    # Or run every 6 hours
    - cron: '0 */6 * * *'
    # Or run on Mondays at 9 AM UTC
    - cron: '0 9 * * 1'
```

Save and push:
```powershell
git add .github/workflows/deploy.yml
git commit -m "Update schedule"
git push origin main
```

---

## ❓ Troubleshooting

**Q: "Repository not found" error**
- Make sure your repo is public or you have access

**Q: Session files not valid**
- Session files expire after inactivity
- Regenerate by running locally: `python main.py` and logging in again

**Q: "No accounts detected"**
- Check `config/accounts.json` exists and is valid JSON
- Make sure `session_file` path is correct

**Q: Workflow not triggering at scheduled time**
- GitHub Actions schedules are in UTC
- Workflows on private repos run only if repo has had commits in last 60 days

---

**Ready? Let me know once you've:**
1. ✅ Added sessions to repo
2. ✅ Updated `config/accounts.json`  
3. ✅ Added GitHub Secrets

Then I'll help you test it! 🚀
