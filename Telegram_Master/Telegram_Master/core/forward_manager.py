# ============================================================
# FORWARD MANAGER v6.1 TRUE ATOMIC ZERO-FALSE-SKIP
# Album Atomic • Single Atomic • Native Media Upload
# Resume Safe • NSFW Safe • Broadcast Safe
# No Size Rejection • No False Empty Skip
# ============================================================

import os
import asyncio
import random
from pathlib import Path
from typing import Any, List, Optional, Union, AsyncIterable
from telethon import errors
from telethon.tl.types import Message

from core.utils import VERBOSE, ensure_join
from core.file_handler import is_downloaded, mark_downloaded, mark_failed, mark_skipped
from core.reupload_manager import Uploader
from core.download_manager import download_media_atomic
from core.extractor import generate_thumbnail_sync

try:
    from core.nsfw_safety import is_nsfw_safe
except ImportError:
    is_nsfw_safe = None


# ───────────────── CONFIG ─────────────────
MIN_DELAY = 10
MAX_DELAY = 30
VERBOSE = True


# ───────────────── UTILITIES ─────────────────
def safe_str(value) -> str:
    return "" if value is None else str(value)


def normalize_item(item) -> List[Message]:
    if not item:
        return []
    if isinstance(item, list):
        flat = []
        for i in item:
            flat.extend(i if isinstance(i, list) else [i])
        return flat
    return [item]


def root_message(item) -> Optional[Message]:
    msgs = normalize_item(item)
    return msgs[0] if msgs else None


def safe_msg_id(msg: Message) -> Optional[int]:
    return getattr(msg, "id", None)


def entity_id(entity: Union[int, str, Any]) -> Union[int, str]:
    return getattr(entity, "id", entity)


def metadata_key(src_id: int, tgt_id: int) -> str:
    return f"{src_id}__TO__{tgt_id}"


def has_media_or_text(item):
    msgs = normalize_item(item)
    for m in msgs:
        if getattr(m, "media", None):
            return True
        text = getattr(m, "message", "")
        if isinstance(text, str) and text.strip():
            return True
    return False


# ───────────────── THUMBNAIL ─────────────────
def find_or_generate_thumbnail(file_path: str) -> Optional[str]:
    try:
        file_path = Path(str(file_path))
    except Exception:
        return None

    thumb = file_path.with_suffix(".jpg")

    try:
        if thumb.exists() and thumb.stat().st_size > 0:
            return str(thumb)
    except Exception:
        pass

    try:
        success = generate_thumbnail_sync(str(file_path), str(thumb), overwrite=True)
        if success and thumb.exists() and thumb.stat().st_size > 0:
            return str(thumb)
    except Exception:
        pass

    return None


# ───────────────── DOWNLOAD ─────────────────
async def download_messages_from_item(client, item, src):
    msgs = normalize_item(item)
    base_folder = Path("temp_downloads") / safe_str(entity_id(src))
    base_folder.mkdir(parents=True, exist_ok=True)

    media_msgs = [m for m in msgs if getattr(m, "media", None)]

    if not media_msgs:
        return []

    try:
        result = await download_media_atomic(client, media_msgs, base_folder)
    except Exception:
        return []

    paths = []

    if isinstance(result, dict) and result.get("type") == "media":
        folder = Path(result.get("folder", ""))
        if folder.exists():
            for f in folder.iterdir():
                try:
                    if f.is_file() and f.stat().st_size > 0:
                        paths.append(str(f))
                except Exception:
                    continue

    elif isinstance(result, list):
        for p in result:
            try:
                path_obj = Path(str(p))
                if path_obj.exists() and path_obj.stat().st_size > 0:
                    paths.append(str(path_obj))
            except Exception:
                continue

    elif isinstance(result, Path):
        if result.exists() and result.stat().st_size > 0:
            paths.append(str(result))

    return paths


# ───────────────── SAFE UPLOAD ─────────────────
async def safe_upload_atomic(client, tgt, paths: List[str], caption: str):
    uploader = Uploader([client])
    max_retries = 3
    retry_count = 0
    
    while retry_count < max_retries:
        try:
            upload_items = []
            for p in paths:
                thumb = find_or_generate_thumbnail(p) if Path(p).suffix.lower() in (".mp4", ".mkv", ".mov") else None
                upload_items.append({"path": p, "thumb": thumb})

            result = await uploader.reupload(
                target=tgt,
                paths=upload_items,
                caption=caption,
                silent=False,
            )

            if result:
                return True
            else:
                # Upload returned None/falsy - fail after max retries
                retry_count += 1
                if retry_count < max_retries:
                    print(f"⚠️  Upload returned None, retrying... ({retry_count}/{max_retries})")
                    await asyncio.sleep(5)
                    continue

        except errors.FloodWaitError as e:
            wait = min(e.seconds, 600)
            print(f"⏳ FloodWait {wait}s, retrying...")
            await asyncio.sleep(wait)
            retry_count += 1
            continue

        except Exception as e:
            print(f"❌ Upload error: {e}")
            for p in paths:
                mark_failed({"file": str(p)})
            return False
    
    # If we exhaust retries
    print(f"❌ Upload failed after {max_retries} retries")
    for p in paths:
        mark_failed({"file": str(p)})
    return False


# ───────────────── PROCESS SINGLE TARGET ─────────────────
async def process_item_single_target(clients, item, src, tgt, display_idx=None, total=None):
    client = clients[0]
    tgt = await ensure_join(client, tgt)
    if not tgt:
        return

    root = root_message(item)
    if not root:
        return

    msg_id = safe_msg_id(root)
    if not isinstance(msg_id, int):
        return

    progress_key = metadata_key(entity_id(src), entity_id(tgt))

    if not has_media_or_text(item):
        return

    if is_downloaded(msg_id, progress_key):
        return

    if is_nsfw_safe:
        try:
            if not await is_nsfw_safe(root):
                mark_skipped(f"{progress_key}:{msg_id}")
                return
        except Exception:
            pass

    paths = await download_messages_from_item(client, item, src)
    
    # Extract caption from all messages in item (preserve text, links, emojis)
    msgs = normalize_item(item)
    caption_parts = []
    seen_texts = set()
    for m in msgs:
        m_text = getattr(m, "message", "")
        if isinstance(m_text, str) and m_text.strip() and m_text not in seen_texts:
            caption_parts.append(m_text)
            seen_texts.add(m_text)
        # Extract links from entities
        if hasattr(m, "entities") and m.entities:
            for entity in m.entities:
                if hasattr(entity, "url"):
                    url = entity.url
                    if url not in seen_texts:
                        caption_parts.append(f"\n{url}")
                        seen_texts.add(url)
    caption = "\n".join(caption_parts).strip()

    success = await safe_upload_atomic(client, tgt, paths, caption)
    if success:
        mark_downloaded(msg_id, progress_key)

    # Cleanup
    for p in paths:
        try:
            path_obj = Path(str(p))
            thumb = path_obj.with_suffix(".jpg")
            if thumb.exists():
                thumb.unlink()
            if path_obj.exists():
                path_obj.unlink()
        except Exception:
            continue

    await asyncio.sleep(random.uniform(MIN_DELAY, MAX_DELAY))


# ───────────────── BROADCAST ─────────────────
async def broadcast_to_multiple_targets(clients, item, src, targets, display_idx=None, total=None):
    client = clients[0]
    root = root_message(item)
    if not root:
        return

    msg_id = safe_msg_id(root)
    if not isinstance(msg_id, int):
        return

    if not has_media_or_text(item):
        return

    resolved_targets = []
    for t in targets:
        ent = await ensure_join(client, t)
        if ent:
            resolved_targets.append(ent)

    if not resolved_targets:
        return

    paths = await download_messages_from_item(client, item, src)
    
    # Extract caption from all messages in item (preserve text, links, emojis)
    msgs = normalize_item(item)
    caption_parts = []
    seen_texts = set()
    for m in msgs:
        m_text = getattr(m, "message", "")
        if isinstance(m_text, str) and m_text.strip() and m_text not in seen_texts:
            caption_parts.append(m_text)
            seen_texts.add(m_text)
        # Extract links from entities
        if hasattr(m, "entities") and m.entities:
            for entity in m.entities:
                if hasattr(entity, "url"):
                    url = entity.url
                    if url not in seen_texts:
                        caption_parts.append(f"\n{url}")
                        seen_texts.add(url)
    caption = "\n".join(caption_parts).strip()

    for tgt in resolved_targets:
        progress_key = metadata_key(entity_id(src), entity_id(tgt))
        if is_downloaded(msg_id, progress_key):
            continue
        success = await safe_upload_atomic(client, tgt, paths, caption)
        if success:
            mark_downloaded(msg_id, progress_key)

    # Cleanup
    for p in paths:
        try:
            path_obj = Path(str(p))
            thumb = path_obj.with_suffix(".jpg")
            if thumb.exists():
                thumb.unlink()
            if path_obj.exists():
                path_obj.unlink()
        except Exception:
            continue

    await asyncio.sleep(random.uniform(MIN_DELAY, MAX_DELAY))


# ───────────────── ALBUM GROUPER ─────────────────
async def group_messages_by_album(messages: Union[List[Message], AsyncIterable[Message]]):
    album_dict = {}
    singles = []

    if hasattr(messages, "__aiter__"):
        async for msg in messages:
            if not msg:
                continue
            gid = getattr(msg, "grouped_id", None)
            if gid:
                album_dict.setdefault(gid, []).append(msg)
            else:
                singles.append(msg)
    else:
        for msg in messages:
            if not msg:
                continue
            gid = getattr(msg, "grouped_id", None)
            if gid:
                album_dict.setdefault(gid, []).append(msg)
            else:
                singles.append(msg)

    for group in album_dict.values():
        group.sort(key=lambda m: getattr(m, "id", 0))

    all_groups = [[m] for m in singles] + list(album_dict.values())
    all_groups.sort(key=lambda grp: getattr(grp[0], "id", 0))

    for group in all_groups:
        yield group


print("🚀 forward_manager.py v6.1 TRUE ATOMIC ZERO-FALSE-SKIP loaded.")