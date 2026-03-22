# FixedUploaderBot (Smart Telegram Uploader)

In the **Mark-2** repo this app lives in the `Telegram_Master/` folder — run all commands from here unless noted.

A multi-account Telegram **user client** (Telethon), not a Bot API bot. It uploads, forwards, and relays media between channels or folders with progress tracking and resumable state.

---

## Features

- Multi-account sessions
- Folder upload, relay (download → reupload), channel management JSONs
- Progress and duplicate avoidance (`config/progress.json`)
- Flood-wait handling

---

## Local setup

**Requirements:** Python 3.10+, [FFmpeg](https://ffmpeg.org/) on the PATH (for video thumbnails).

```bash
cd Telegram_Master   # if you cloned repo Mark-2 from GitHub
pip install -r requirements.txt
cp config/accounts.example.json config/accounts.json
cp config/channels.example.json config/channels.json
# Edit both files with your API credentials and targets.
python main.py
```

Get `api_id` / `api_hash` from [my.telegram.org](https://my.telegram.org). The first login may ask for a Telegram login code in the terminal.

---

## GitHub repository

1. Create an empty repo on GitHub (no README/license if you will push existing files).
2. From the `Telegram_Master` folder (or repo root if only this app):

```bash
git init
git add .
git commit -m "Initial import"
git branch -M main
git remote add origin https://github.com/YOUR_USER/YOUR_REPO.git
git push -u origin main
```

**Security:** `config/accounts.json`, `config/channels.json`, `*.session`, `storage/`, and `.env` are listed in `.gitignore`. Never commit API hashes, phone numbers, or session files. Use the `*.example.json` files as templates only.

---

## Cloud / server hosting

You can run in two ways:

1. **Interactive** — menus and first-time login (`python main.py` or `docker compose run --rm app`).
2. **Headless** — no terminal input: **relay** or **upload-folder** via env vars or flags (good for Docker workers, cron, many PaaS workers).

**Requirement for headless:** the account must **already be logged in**. Copy `*.session` files to the server (see `sessions/` or paths in `accounts.json`), or put a Telethon **StringSession** in the `session` field. Headless mode cannot ask for an SMS code.

---

### Headless usage (cloud)

Environment variables (or CLI overrides):

| Variable | Meaning |
|----------|---------|
| `UPLOADER_MODE=headless` | Same idea as `--cloud` (either one enables headless) |
| `UPLOADER_CMD` | `relay` or `upload-folder` |
| `RELAY_SRC` / `RELAY_TGT` | Source and target for relay (username, link, or id) |
| `UPLOAD_FOLDER` / `UPLOAD_TARGET` | Local folder path and destination for `upload-folder` |
| `ACCOUNTS_JSON` | Optional JSON array of accounts (full control in one secret) |
| `TELEGRAM_API_ID` / `TELEGRAM_API_HASH` | App credentials from [my.telegram.org](https://my.telegram.org) — **not enough alone**; you still need a session below |
| `TELETHON_STRING_SESSION` or `SESSION_STRING` | Authorized Telethon string session (good for PaaS secrets) |
| `TELEGRAM_SESSION_PATH` | Path to a `.session` file (e.g. mounted volume) |
| `TELEGRAM_PHONE` | E.164 phone; uses existing `sessions/{digits}.session` if that file is present |
| `TELEGRAM_ACCOUNT_NAME` | Optional label (default `env`) |

CLI examples:

```bash
python main.py --cloud --cmd relay --relay-src "@source" --relay-tgt "@target"
python main.py --cloud --cmd upload-folder --folder /path/to/media --target "@channel"
```

Docker Compose **worker** (no TTY): copy `.env.example` → `.env`, set `RELAY_SRC`, `RELAY_TGT`, ensure sessions exist under `./sessions`, then:

```bash
docker compose build
docker compose --profile cloud up worker
```

For `upload-folder`, set `UPLOADER_CMD=upload-folder`, `UPLOAD_FOLDER`, and `UPLOAD_TARGET` in `.env` and mount a volume for that folder if needed.

---

### Option A — Docker interactive (menus + first login)

```bash
git clone https://github.com/YOUR_USER/YOUR_REPO.git
cd YOUR_REPO
cp config/accounts.example.json config/accounts.json
# Edit config/accounts.json; copy .session files into sessions/ or config/ as needed.
docker compose build
docker compose run --rm app
```

### Option B — Python on a VPS

```bash
sudo apt update && sudo apt install -y python3-venv ffmpeg
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Use `tmux` or `screen` for long interactive sessions.

### CI

Pushes to `main` / `master` run a workflow that installs dependencies and byte-compiles the project (`.github/workflows/ci.yml`).

---

## Important limitations

- **Terms of service:** Automating a user account may violate Telegram’s rules for your use case. Use responsibly.
- **Not a Bot API app:** You need a user session, not a `@BotFather` token.
- **Persistence:** Back up `config/`, `sessions/`, and `storage/` if you rely on progress and logins.
