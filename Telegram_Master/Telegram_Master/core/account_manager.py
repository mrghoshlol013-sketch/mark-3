# core/account_manager.py

import os
import json
import asyncio
from typing import List, Any, Optional
from telethon import TelegramClient, errors
from telethon.sessions import StringSession

# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────
CONFIG_PATH = os.path.join("config", "accounts.json")
DEFAULT_API_ID_KEY = "api_id"
DEFAULT_API_HASH_KEY = "api_hash"
DEFAULT_SESSION_KEY = "session"  # can be file path or string session


# ─────────────────────────────────────────────
# HELPER: Safe JSON Read/Write
# ─────────────────────────────────────────────
def _read_json(path: str, default=None):
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _write_json(path: str, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"⚠️ Failed to write {path}: {e}")


# ─────────────────────────────────────────────
# MODERN ASYNC CLIENT MANAGEMENT
# ─────────────────────────────────────────────
async def create_client_from_entry(entry: dict) -> TelegramClient:
    """
    Create and start a Telethon client from a JSON entry.
    Entry fields supported:
      - api_id (int)
      - api_hash (str)
      - session (str) -> can be path or StringSession
      - name (optional): friendly name
    """
    api_id = int(entry[DEFAULT_API_ID_KEY])
    api_hash = entry[DEFAULT_API_HASH_KEY]
    session = entry.get(DEFAULT_SESSION_KEY, None) or entry.get("name", None) or "anon"

    # Detect session type: file path, StringSession, or named file under config/ / sessions/
    if isinstance(session, str) and os.path.isfile(session) and session.endswith(".session"):
        client = TelegramClient(session, api_id, api_hash)
    else:
        try:
            if isinstance(session, str) and len(session) > 50 and not os.path.isfile(session):
                client = TelegramClient(StringSession(session), api_id, api_hash)
            else:
                sess_name = os.path.join("config", f"{session}.session")
                phone_digits = str(entry.get("phone") or "").replace("+", "").strip()
                if phone_digits:
                    for cand in (
                        os.path.join("sessions", f"{phone_digits}.session"),
                        os.path.join("config", f"{phone_digits}.session"),
                        sess_name,
                    ):
                        if os.path.isfile(cand):
                            sess_name = cand
                            break
                client = TelegramClient(sess_name, api_id, api_hash)
        except Exception:
            client = TelegramClient(session, api_id, api_hash)

    await client.connect()

    if not await client.is_user_authorized():
        print(f"⚠️ Client for '{session}' is NOT authorized. Please login manually.")
    else:
        print(f"✅ Client '{entry.get('name', session)}' connected successfully.")

    return client


async def get_active_clients(config_path: str = CONFIG_PATH) -> List[Any]:
    """Load all accounts from JSON and return connected TelegramClient list."""
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"accounts.json not found at {config_path}")

    entries = _read_json(config_path, default=[])
    if not isinstance(entries, list):
        entries = []

    clients = []
    for entry in entries:
        if not isinstance(entry, dict):
            print(f"⚠️ Skipping invalid account entry: {entry}")
            continue
        try:
            client = await create_client_from_entry(entry)
            clients.append(client)
        except Exception as e:
            print(f"❌ Failed to create client for {entry.get('name', entry)}: {e}")
    return clients


async def disconnect_clients(clients: List[Any]):
    """Disconnect all active clients safely."""
    for c in clients:
        try:
            await c.disconnect()
        except Exception:
            pass


# ─────────────────────────────────────────────
# LEGACY BACKWARD COMPATIBILITY FUNCTIONS
# (for older main.py versions)
# ─────────────────────────────────────────────
def list_accounts() -> list:
    """Return list of accounts from config/accounts.json"""
    data = _read_json(CONFIG_PATH, default=[])
    if not isinstance(data, list):
        return []
    return data


def _account_list_from_telegram_env() -> Optional[List[dict]]:
    """
    Single account from TELEGRAM_API_ID + TELEGRAM_API_HASH plus one of:
      - TELETHON_STRING_SESSION or SESSION_STRING (Telethon StringSession)
      - TELEGRAM_SESSION_PATH (path to .session file inside the container/host)
      - TELEGRAM_PHONE (+country code) with a matching sessions/{digits}.session file present

    api_id / api_hash alone cannot log in — Telegram always needs an authorized session.
    Returns None if neither API env var is set (fall through to file-based config).
    """
    aid = os.environ.get("TELEGRAM_API_ID", "").strip()
    ahash = os.environ.get("TELEGRAM_API_HASH", "").strip()
    if not aid and not ahash:
        return None
    if not aid or not ahash:
        raise ValueError("Set both TELEGRAM_API_ID and TELEGRAM_API_HASH, or unset both")

    try:
        api_id_int = int(aid)
    except ValueError as e:
        raise ValueError("TELEGRAM_API_ID must be an integer") from e

    name = (os.environ.get("TELEGRAM_ACCOUNT_NAME", "env") or "env").strip()
    sess = (
        os.environ.get("TELETHON_STRING_SESSION", "").strip()
        or os.environ.get("SESSION_STRING", "").strip()
    )
    path = os.environ.get("TELEGRAM_SESSION_PATH", "").strip()
    phone = os.environ.get("TELEGRAM_PHONE", "").strip()

    entry: dict = {"name": name, "api_id": api_id_int, "api_hash": ahash}

    if sess:
        entry["session"] = sess
        return [entry]
    if path:
        entry["session"] = path
        return [entry]
    if phone:
        entry["phone"] = phone
        return [entry]

    raise ValueError(
        "With TELEGRAM_API_ID and TELEGRAM_API_HASH you must also set one of: "
        "TELETHON_STRING_SESSION (or SESSION_STRING), TELEGRAM_SESSION_PATH (.session file), "
        "or TELEGRAM_PHONE with sessions/{phone_digits}.session available"
    )


def get_account_entries() -> List[dict]:
    """
    Accounts for this run, in order:
      1) ACCOUNTS_JSON — JSON array (full control)
      2) TELEGRAM_API_ID + TELEGRAM_API_HASH + session (see _account_list_from_telegram_env)
      3) config/accounts.json
    """
    raw = os.environ.get("ACCOUNTS_JSON", "").strip()
    if raw:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            raise ValueError(f"ACCOUNTS_JSON is not valid JSON: {e}") from e
        if not isinstance(data, list):
            raise ValueError("ACCOUNTS_JSON must be a JSON array of account objects")
        return [x for x in data if isinstance(x, dict)]

    from_env = _account_list_from_telegram_env()
    if from_env is not None:
        return from_env

    return list_accounts()


def add_account(phone_or_name: str, api_id: Any, api_hash: str, session: str = ""):
    """
    Add or update an account entry to accounts.json (legacy compatible).
    Automatically detects if it's a phone-based or named account.
    Works with both dict-based and string-based legacy data.
    """
    os.makedirs("config", exist_ok=True)
    accounts = list_accounts()

    # Normalize old entries
    normalized = []
    for acc in accounts:
        if isinstance(acc, str):
            normalized.append({"phone": acc, "api_id": None, "api_hash": None, "session": f"config/{acc}.session"})
        elif isinstance(acc, dict):
            normalized.append(acc)
    accounts = normalized

    # Check if exists
    existing = None
    for acc in accounts:
        if acc.get("name") == phone_or_name or acc.get("phone") == phone_or_name:
            existing = acc
            break

    if existing:
        existing.update({"api_id": int(api_id), "api_hash": api_hash})
        print(f"🔄 Updated existing account: {phone_or_name}")
    else:
        new_entry = {
            "name": phone_or_name,
            "phone": phone_or_name if phone_or_name.startswith("+") else None,
            "api_id": int(api_id),
            "api_hash": api_hash,
            "session": session or f"config/{phone_or_name}.session",
        }
        accounts.append(new_entry)
        print(f"✅ Added new account: {phone_or_name}")

    _write_json(CONFIG_PATH, accounts)


# ─────────────────────────────────────────────
# SELF TEST
# ─────────────────────────────────────────────
if __name__ == "__main__":
    print("Testing account manager...\n")

    async def test():
        try:
            clients = await get_active_clients()
            print(f"Loaded {len(clients)} client(s).")
            await disconnect_clients(clients)
        except Exception as e:
            print("Error:", e)

    asyncio.run(test())
