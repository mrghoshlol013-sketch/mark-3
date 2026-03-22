# ============================================================
# SMART TELEGRAM ENTITY CORE v3.2-ABSOLUTE-HARDENED
# ✅ WindowsPath Immunity • Invite Safe • Cache Safe
# ✅ Zero Feature Loss • Atomic IO • Flood Safe
# ✅ Thread-safe JSON • Full drop-in replacement
# ============================================================

import os
import re
import json
import asyncio
import shutil
import threading
from pathlib import Path
from telethon import TelegramClient, errors
from telethon.tl.functions.messages import ImportChatInviteRequest, CheckChatInviteRequest
from telethon.tl.functions.channels import JoinChannelRequest, GetFullChannelRequest
from telethon.tl.types import PeerChannel

# ─────────────────────────────────────────────
# TYPE ENFORCER
# ─────────────────────────────────────────────
def force_str(value) -> str:
    """Absolute immunity against WindowsPath leaks."""
    if isinstance(value, Path):
        return str(value)
    return str(value) if value is not None else ""

# ─────────────────────────────────────────────
# PATHS
# ─────────────────────────────────────────────
BASE_DIR = Path(__file__).parent.parent
SESSION_DIR = BASE_DIR / "sessions"
STORAGE_DIR = BASE_DIR / "storage"
DOWNLOAD_DIR = STORAGE_DIR / "downloads"
UPLOAD_DIR = STORAGE_DIR / "uploads"
CONFIG_DIR = BASE_DIR / "config"
ENTITIES_CACHE_FILE = CONFIG_DIR / "entities.json"
PROGRESS_FILE = CONFIG_DIR / "progress.json"
LEGACY_PROGRESS_FILE = BASE_DIR / "progress.json"

_json_lock = threading.RLock()

# ─────────────────────────────────────────────
# DIRECTORY SAFETY
# ─────────────────────────────────────────────
def ensure_dirs():
    for folder in [SESSION_DIR, DOWNLOAD_DIR, UPLOAD_DIR, CONFIG_DIR]:
        folder.mkdir(parents=True, exist_ok=True)

def migrate_progress_json():
    ensure_dirs()
    if LEGACY_PROGRESS_FILE.exists() and not PROGRESS_FILE.exists():
        try:
            shutil.move(str(LEGACY_PROGRESS_FILE), str(PROGRESS_FILE))
        except Exception:
            pass

migrate_progress_json()

# ─────────────────────────────────────────────
# SANITIZER
# ─────────────────────────────────────────────
def sanitize_path_name(name: str) -> str:
    name = force_str(name)
    sanitized = re.sub(r'[<>:"/\\|?*]', "_", name)
    sanitized = sanitized.strip().replace(" ", "_")
    return sanitized[:100] or "unnamed"

# ─────────────────────────────────────────────
# TELEGRAM CLIENT CREATION
# ─────────────────────────────────────────────
async def create_client(acc: dict) -> TelegramClient:
    ensure_dirs()
    phone = force_str(acc["phone"]).replace("+", "")
    session_file = str(SESSION_DIR / f"{phone}.session")
    client = TelegramClient(session_file, acc["api_id"], acc["api_hash"])
    await client.connect()
    if not await client.is_user_authorized():
        try:
            await client.send_code_request(acc["phone"])
            code = input(f"Enter code for {acc['phone']}: ").strip()
            await client.sign_in(acc["phone"], code)
        except errors.SessionPasswordNeededError:
            pw = input("Two-step password: ").strip()
            await client.sign_in(password=pw)
        except Exception as e:
            print(f"❌ Login failed: {e}")
            raise
    async for _ in client.iter_dialogs():
        break
    return client

# ─────────────────────────────────────────────
# IDENTIFIER NORMALIZATION
# ─────────────────────────────────────────────
def normalize_identifier(identifier: str) -> str:
    identifier = force_str(identifier).strip()
    identifier = identifier.replace("https://", "").replace("http://", "")
    identifier = identifier.replace("www.", "")
    if identifier.startswith("t.me/"):
        identifier = identifier.replace("t.me/", "")
    if identifier.startswith("joinchat/"):
        identifier = "+" + identifier.replace("joinchat/", "", 1)
    return identifier

# ─────────────────────────────────────────────
# THREAD-SAFE JSON IO
# ─────────────────────────────────────────────
def read_json(path: Path, default=None):
    try:
        if not path.exists():
            return default
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default

def write_json(path: Path, data):
    with _json_lock:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            with tmp.open("w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            tmp.replace(path)
        except Exception:
            pass

# ─────────────────────────────────────────────
# ENTITY CACHE
# ─────────────────────────────────────────────
def load_entities_cache():
    return read_json(ENTITIES_CACHE_FILE, {})

def save_entities_cache(data):
    write_json(ENTITIES_CACHE_FILE, data)

# ─────────────────────────────────────────────
# DIALOG RESOLUTION
# ─────────────────────────────────────────────
async def resolve_from_dialogs(client: TelegramClient, channel_id: int):
    async for dialog in client.iter_dialogs():
        ent = dialog.entity
        if getattr(ent, "id", None) == channel_id:
            return ent
    return None

# ─────────────────────────────────────────────
# ULTRA SAFE ENTITY RESOLVER
# ─────────────────────────────────────────────
async def resolve_entity_safe(client: TelegramClient, identifier: str):
    identifier = normalize_identifier(identifier)
    cache = load_entities_cache()

    # 1️⃣ CACHE
    if identifier in cache:
        try:
            return await client.get_entity(PeerChannel(cache[identifier]["id"]))
        except Exception:
            cache.pop(identifier, None)
            save_entities_cache(cache)

    # 2️⃣ PRIVATE INVITE
    if identifier.startswith("+"):
        invite_hash = identifier[1:]
        try:
            updates = await client(ImportChatInviteRequest(invite_hash))
            entity = updates.chats[0]
            cache[identifier] = {"id": entity.id}
            save_entities_cache(cache)
            return entity
        except errors.UserAlreadyParticipantError:
            try:
                invite = await client(CheckChatInviteRequest(invite_hash))
                entity = invite.chat
                cache[identifier] = {"id": entity.id}
                save_entities_cache(cache)
                return entity
            except Exception:
                return None
        except errors.FloodWaitError as e:
            await asyncio.sleep(e.seconds)
            return None
        except Exception:
            return None

    # 3️⃣ NUMERIC ID
    if identifier.startswith("-100") and identifier[1:].isdigit():
        cid = int(identifier.replace("-100", ""))
        ent = await resolve_from_dialogs(client, cid)
        if ent:
            cache[identifier] = {"id": ent.id}
            save_entities_cache(cache)
            return ent
        try:
            full = await client(GetFullChannelRequest(PeerChannel(cid)))
            ent = full.chats[0]
            cache[identifier] = {"id": ent.id}
            save_entities_cache(cache)
            return ent
        except Exception:
            return None

    # 4️⃣ USERNAME
    try:
        ent = await client.get_entity(identifier)
        cache[identifier] = {"id": ent.id}
        save_entities_cache(cache)
        return ent
    except errors.FloodWaitError as e:
        await asyncio.sleep(e.seconds)
        return None
    except Exception:
        return None

# ─────────────────────────────────────────────
# SAFE JOIN
# ─────────────────────────────────────────────
async def ensure_join(client: TelegramClient, target: str):
    target = force_str(target)
    entity = await resolve_entity_safe(client, target)
    if not entity:
        print(f"❌ Could not resolve target {target}")
        return None
    try:
        await client(JoinChannelRequest(entity))
    except errors.UserAlreadyParticipantError:
        pass
    except errors.FloodWaitError as e:
        print(f"⏳ Join FloodWait {e.seconds}s")
        await asyncio.sleep(e.seconds)
    except Exception as e:
        print(f"❌ Could not join: {type(e).__name__}: {e}")
    return entity

# ─────────────────────────────────────────────
# PROGRESS WRAPPERS
# ─────────────────────────────────────────────
def load_progress(default=None):
    migrate_progress_json()
    return read_json(PROGRESS_FILE, default or {})

def save_progress(data):
    write_json(PROGRESS_FILE, data)

# ─────────────────────────────────────────────
# VERBOSE FLAG
# ─────────────────────────────────────────────
VERBOSE = True

print("🎯 entity_core.py v3.2 HARDENED loaded.")