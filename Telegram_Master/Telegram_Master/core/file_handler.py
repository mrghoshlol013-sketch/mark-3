# ============================================================
# PROGRESS MANAGER v2.2 (ULTRA SAFE + ATOMIC + ROBUST)
# ✅ Full thread-safe JSON handling
# ✅ Auto-backup & recovery
# ✅ Download/skipped/failed tracking
# ✅ Last processed tracking
# ✅ Atomic write + hash check
# ✅ Fully backward compatible
# ============================================================

import json
import threading
import os
import shutil
from pathlib import Path
from core.utils import BASE_DIR

# ─────────────────────────────────────────────
# CONFIG & LOCK
# ─────────────────────────────────────────────
PROGRESS_FILE = BASE_DIR / "config/progress.json"
BACKUP_FILE = BASE_DIR / "config/progress.bak.json"

_lock = threading.RLock()
_cache = None
_cache_hash = None
_download_index = {}  # O(1) lookup index

# ─────────────────────────────────────────────
# ID NORMALIZATION
# ─────────────────────────────────────────────
def _normalize_id(value):
    """Normalize Telegram IDs or composite keys safely."""
    if value is None:
        return None

    value = str(value).strip()
    if "__TO__" in value:
        parts = value.split("__TO__")
        return "__TO__".join(_normalize_id(p) for p in parts)
    try:
        return str(int(value))
    except Exception:
        return value

# ─────────────────────────────────────────────
# DEFAULT STRUCTURE
# ─────────────────────────────────────────────
def _empty_progress():
    return {
        "downloads": {},
        "skipped": {"downloads": [], "uploads": []},
        "failed": {"downloads": [], "uploads": []},
        "last_processed": {},
        "meta": {
            "auto_skip_downloaded": True,
            "version": 11,
        },
    }

# ─────────────────────────────────────────────
# STRUCTURE VALIDATION / REPAIR
# ─────────────────────────────────────────────
def _repair_structure(data):
    base = _empty_progress()
    if not isinstance(data, dict):
        return base

    for key in base:
        if key not in data or not isinstance(data[key], type(base[key])):
            data[key] = base[key]

    for mode in ["skipped", "failed"]:
        if not isinstance(data[mode], dict):
            data[mode] = {"downloads": [], "uploads": []}
        for k in ["downloads", "uploads"]:
            if not isinstance(data[mode].get(k), list):
                data[mode][k] = []

    for key in ["downloads", "last_processed", "meta"]:
        if not isinstance(data[key], dict):
            data[key] = base[key]

    return data

# ─────────────────────────────────────────────
# INDEX BUILDER
# ─────────────────────────────────────────────
def _rebuild_index(data):
    global _download_index
    new_index = {}
    for source_key, msg_list in data.get("downloads", {}).items():
        key = _normalize_id(source_key)
        if isinstance(msg_list, list):
            cleaned = set()
            for x in msg_list:
                try:
                    cleaned.add(int(x))
                except Exception:
                    continue
            new_index[key] = cleaned
        else:
            new_index[key] = set()
    _download_index = new_index

# ─────────────────────────────────────────────
# HASH (STABLE + SAFE)
# ─────────────────────────────────────────────
def _hash_data(data):
    try:
        return hash(json.dumps(data, sort_keys=True, separators=(",", ":")))
    except Exception:
        return None

# ─────────────────────────────────────────────
# LOAD / SAVE (ATOMIC + SAFE)
# ─────────────────────────────────────────────
def load_progress(force_reload=False):
    global _cache, _cache_hash
    with _lock:
        if _cache is not None and not force_reload:
            return _cache

        if not PROGRESS_FILE.exists():
            PROGRESS_FILE.parent.mkdir(parents=True, exist_ok=True)
            _cache = _empty_progress()
            _rebuild_index(_cache)
            save_progress(_cache)
            return _cache

        try:
            with PROGRESS_FILE.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            print("⚠️ progress.json corrupted — attempting recovery...")
            _attempt_recovery()
            try:
                with PROGRESS_FILE.open("r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                data = _empty_progress()

        repaired = _repair_structure(data)
        _cache = repaired
        _rebuild_index(_cache)
        _cache_hash = _hash_data(_cache)
        return _cache

def save_progress(data):
    global _cache, _cache_hash
    with _lock:
        data = _repair_structure(data)
        new_hash = _hash_data(data)
        if _cache_hash is not None and new_hash == _cache_hash:
            return

        PROGRESS_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp_file = PROGRESS_FILE.with_suffix(".tmp")

        try:
            with tmp_file.open("w", encoding="utf-8") as f:
                json.dump(data, f, indent=4, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            tmp_file.replace(PROGRESS_FILE)
        except Exception as e:
            print(f"⚠️ Failed writing progress.json: {e}")
            return

        _cache = json.loads(json.dumps(data))
        _cache_hash = new_hash
        _rebuild_index(_cache)

# ─────────────────────────────────────────────
# RECOVERY
# ─────────────────────────────────────────────
def _attempt_recovery():
    try:
        if PROGRESS_FILE.exists():
            shutil.copy(PROGRESS_FILE, BACKUP_FILE)
            print(f"🛟 Backup saved → {BACKUP_FILE}")
    except Exception:
        pass

# ─────────────────────────────────────────────
# DOWNLOAD TRACKING
# ─────────────────────────────────────────────
def mark_downloaded(msg_id: int, source_key):
    source_key = _normalize_id(source_key)
    try:
        msg_id = int(msg_id)
    except Exception:
        return

    data = load_progress()
    src_list = data["downloads"].setdefault(source_key, [])
    src_set = _download_index.setdefault(source_key, set())

    if msg_id in src_set:
        return

    src_list.append(msg_id)
    src_set.add(msg_id)

    if data["meta"].get("auto_skip_downloaded", True):
        entry = f"{source_key}:{msg_id}"
        skip_list = data["skipped"].setdefault("downloads", [])
        if entry not in skip_list:
            skip_list.append(entry)

    save_progress(data)

def is_downloaded(msg_id: int, source_key) -> bool:
    source_key = _normalize_id(source_key)
    try:
        msg_id = int(msg_id)
    except Exception:
        return False

    load_progress()
    return msg_id in _download_index.get(source_key, set())

# ─────────────────────────────────────────────
# SKIPPED / FAILED
# ─────────────────────────────────────────────
def mark_skipped(entry, mode="downloads"):
    data = load_progress()
    lst = data["skipped"].setdefault(mode, [])
    if entry not in lst:
        lst.append(entry)
        save_progress(data)

def mark_failed(entry, mode="downloads"):
    data = load_progress()
    lst = data["failed"].setdefault(mode, [])
    if entry not in lst:
        lst.append(entry)
        save_progress(data)

# ─────────────────────────────────────────────
# LAST PROCESSED
# ─────────────────────────────────────────────
def _make_key(source_id, target_id=None):
    source_id = _normalize_id(source_id)
    if target_id:
        target_id = _normalize_id(target_id)
        return f"{source_id}__TO__{target_id}"
    return source_id

def set_last_processed(source_id, msg_id, target_id=None):
    key = _make_key(source_id, target_id)
    try:
        msg_id = int(msg_id)
    except Exception:
        return

    data = load_progress()
    data["last_processed"][key] = msg_id
    save_progress(data)

def get_last_processed(source_id, target_id=None):
    key = _make_key(source_id, target_id)
    val = load_progress()["last_processed"].get(key)
    return int(val) if val is not None and isinstance(val, (int, str)) else None

print("🎯 progress_manager.py v2.2 ULTRA SAFE loaded.")