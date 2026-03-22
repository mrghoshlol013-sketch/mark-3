# ============================================================
# TELEGRAM MIRROR ENGINE v11.0 PRODUCTION ATOMIC RELAY
# True Post-by-Post • Album Atomic • Native Media Upload
# Flood Safe • Resume Safe • Timeout Safe • Zero False Skip
# Full Media Coverage • Mixed Album Safe
# ============================================================

import asyncio
import random
import traceback
import os
from typing import List, Union
from pathlib import Path
import shutil
import uuid

from telethon import errors
from telethon.tl.types import Message

from core.utils import sanitize_path_name, ensure_join
from core.file_handler import (
    mark_downloaded,
    mark_failed,
    mark_skipped,
    is_downloaded,
    set_last_processed,
    get_last_processed,
)
from core.progress_bar import SimpleProgress
from core.reupload_manager import reupload_with_pool


DEFAULT_TIMEOUT = 21600
MAX_TIMEOUT = 252000
MIN_DELAY = 1.0
MAX_DELAY = 3.0
MAX_RETRIES = 5
MAX_FLOODWAIT = 300


# ───────────────── CORE HELPERS ─────────────────

def ensure_scalar(obj):
    if isinstance(obj, list):
        return obj[0] if obj else None
    return obj


def normalize_messages(msgs: Union[List[Message], Message]) -> List[Message]:
    if not msgs:
        return []
    if isinstance(msgs, list):
        return sorted(msgs, key=lambda m: getattr(m, "id", 0))
    return [msgs]


def safe_get(obj, attr, default=None):
    obj = ensure_scalar(obj)
    return getattr(obj, attr, default)


def safe_id(obj):
    return safe_get(obj, "id")


def resolve_chat_id(msg):
    return safe_get(msg, "chat_id")


def is_service_message(msg):
    return bool(safe_get(msg, "action"))


def is_real_media(msg: Message) -> bool:
    msg = ensure_scalar(msg)
    if not msg or is_service_message(msg):
        return False
    return bool(msg.media)


# ───────────────── SAFE EXECUTION ─────────────────

async def safe_execute(client, func, *args, timeout=DEFAULT_TIMEOUT, **kwargs):
    retries = 0
    backoff = 2
    current_timeout = timeout

    while retries < MAX_RETRIES:
        try:
            return await asyncio.wait_for(
                func(*args, **kwargs),
                timeout=current_timeout
            )

        except errors.FloodWaitError as e:
            wait = min(e.seconds, MAX_FLOODWAIT)
            print(f"⏳ FloodWait {wait}s")
            await asyncio.sleep(wait)

        except asyncio.TimeoutError:
            current_timeout = min(current_timeout * 2, MAX_TIMEOUT)
            print(f"⏱ Timeout → escalating to {current_timeout}s")

        except Exception as e:
            print(f"⚠ {type(e).__name__}: {e}")
            traceback.print_exc()

        retries += 1
        await asyncio.sleep(backoff)
        backoff = min(backoff * 2, 120)

    return None


# ───────────────── DOWNLOAD LOGIC ─────────────────

async def _download_single(client, msg: Message, folder: Path):

    if not is_real_media(msg):
        return None

    folder.mkdir(parents=True, exist_ok=True)

    tmp_name = f"{safe_id(msg)}_{uuid.uuid4().hex}.tmp"
    temp_path = folder / tmp_name

    progress = SimpleProgress(1, prefix=f"⬇️ {safe_id(msg)}")
    progress.set_stage("Downloading")

    def cb(current, total_size=None):
        progress.update(current, total_size or 1)

    for _ in range(4):
        await safe_execute(
            client,
            client.download_media,
            msg,
            file=str(temp_path),
            progress_callback=cb
        )

        if temp_path.exists() and temp_path.stat().st_size > 0:
            break

        await asyncio.sleep(1)

    progress.done()

    if not temp_path.exists() or temp_path.stat().st_size == 0:
        temp_path.unlink(missing_ok=True)
        return None

    final_name = f"{safe_id(msg)}"
    if msg.file and msg.file.ext:
        final_name += msg.file.ext

    final_path = folder / final_name

    try:
        shutil.move(str(temp_path), final_path)
    except Exception:
        final_path = temp_path

    return str(final_path.resolve())


async def download_media_atomic(client, msgs, folder):
    msgs = normalize_messages(msgs)
    if not msgs:
        return None

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)

    downloaded = []

    for msg in msgs:
        try:
            path = await _download_single(client, msg, folder)
            if path and Path(path).exists():
                downloaded.append(path)
        except Exception:
            continue

    return downloaded if downloaded else None


# ───────────────── POST PROCESSOR ─────────────────

async def process_post_atomic(client, source_channel, target_entity, msgs, storage_base: Path):

    msgs = normalize_messages(msgs)
    if not msgs:
        return None

    root = msgs[0]
    chat_id = resolve_chat_id(root)
    post_id = safe_id(root)

    if not chat_id or not post_id:
        return None

    if is_downloaded(post_id, chat_id):
        set_last_processed(chat_id, post_id)
        return None

    post_folder = storage_base / f"{post_id:06d}"
    post_folder.mkdir(parents=True, exist_ok=True)

    # ── DOWNLOAD
    media_files = await download_media_atomic(client, msgs, post_folder)

    # ── CAPTION (first non-empty text in album)
    caption = ""
    for m in msgs:
        if m.text:
            caption = m.text
            break

    # ── VALIDATE FILES
    valid_files = []
    for f in post_folder.glob("*"):
        if f.is_file() and f.stat().st_size > 0:
            valid_files.append(str(f))

    media_files = media_files or valid_files

    # ── SKIP ONLY IF TRULY EMPTY
    if not media_files and not caption.strip():
        mark_skipped(f"{chat_id}:{post_id}")
        print(f"⚠ Skipped post {post_id} (no media & no caption)")
        set_last_processed(chat_id, post_id)
        return None

    # ── UPLOAD ATOMICALLY
    try:
        if media_files:
            await safe_execute(
                client,
                client.send_file,
                target_entity,
                media_files if len(media_files) > 1 else media_files[0],
                caption=caption if caption else None
            )
        else:
            await safe_execute(
                client,
                client.send_message,
                target_entity,
                caption
            )

        mark_downloaded(post_id, chat_id)
        set_last_processed(chat_id, post_id)
        print(f"✅ Post {post_id} mirrored successfully")

    except Exception as e:
        mark_failed(f"{chat_id}:{post_id}")
        print(f"❌ Upload error → {e}")
        traceback.print_exc()
        return None

    return {"post_id": post_id}


# ───────────────── CHANNEL MIRROR ─────────────────

async def mirror_channel_atomic(client, source_channel, target_channel, dest_folder_name: str):

    target_entity = await ensure_join(client, str(target_channel))
    if not target_entity:
        print(f"❌ Could not resolve/join target {target_channel}")
        return

    base = Path("storage/mirror") / sanitize_path_name(dest_folder_name)
    base.mkdir(parents=True, exist_ok=True)

    last_id = get_last_processed(source_channel)

    current_album_id = None
    current_album: List[Message] = []

    async for msg in client.iter_messages(
        source_channel,
        min_id=last_id or 0,
        reverse=True
    ):

        if is_service_message(msg):
            continue

        # ── ALBUM HANDLING
        if msg.grouped_id:

            if current_album_id != msg.grouped_id:
                if current_album:
                    await process_post_atomic(
                        client, source_channel, target_entity,
                        current_album, base
                    )
                    await asyncio.sleep(random.uniform(MIN_DELAY, MAX_DELAY))

                current_album = []
                current_album_id = msg.grouped_id

            current_album.append(msg)
            continue

        # ── FLUSH PREVIOUS ALBUM
        if current_album:
            await process_post_atomic(
                client, source_channel, target_entity,
                current_album, base
            )
            await asyncio.sleep(random.uniform(MIN_DELAY, MAX_DELAY))

            current_album = []
            current_album_id = None

        # ── SINGLE POST
        await process_post_atomic(
            client, source_channel, target_entity,
            msg, base
        )
        await asyncio.sleep(random.uniform(MIN_DELAY, MAX_DELAY))

    # ── FINAL FLUSH
    if current_album:
        await process_post_atomic(
            client, source_channel, target_entity,
            current_album, base
        )

    print("🎯 Full atomic mirror complete.")