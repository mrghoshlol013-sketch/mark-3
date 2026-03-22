# Mark-2

The Telegram uploader project is in **[`Telegram_Master/`](Telegram_Master/README.md)** (code, Docker, docs).

**GitHub Codespaces:** open this repo in a codespace — the dev container runs `pip install -r requirements.txt` (from repo root) and installs **ffmpeg** automatically. Then: `cd Telegram_Master` and `python main.py`.

### Using a codespace from your phone (mobile)

1. Sign in to [github.com](https://github.com) in **Chrome or Safari** on your phone (the GitHub app can open repos, but the full codespace UI is easiest in the **browser**).
2. Open **your repo** → tap **Code** (green button) → **Codespaces** → **Create codespace on main** (or open an existing one).
3. Wait for the environment to start. Open the **Terminal** from the **View** menu (or the bottom panel).
4. Run:
   ```bash
   cd Telegram_Master
   python main.py
   ```
5. **Tip:** Turn the phone **landscape** for a wider terminal; bookmark the codespace URL so you can return to the same machine (and the same `sessions/` until the codespace is deleted or rebuilt).
6. **Note:** Long relay jobs may stop if the codespace **times out** while idle; Telegram login codes still go to your Telegram app on the phone — that part is fine.

Do **not** commit `sessions/*.session` or secrets; they should stay only inside the codespace disk.
