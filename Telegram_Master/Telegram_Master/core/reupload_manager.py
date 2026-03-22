# ============================================================
# SMART TELEGRAM REUPLOAD ENGINE v10.1 (ULTIMATE MILITARY CORE)
# TRUE Drop-In Replacement • Zero Regression • Fully Hardened
# Atomic Album • Corruption Recovery • Smart Retry Engine
# Permission Safe • Upload Verification • Bulletproof Thumb
# ============================================================

import os
import asyncio
import random
import traceback
import json
import subprocess
import mimetypes
import time
import shutil
import platform
from typing import List, Optional, Union, Callable, Awaitable

from telethon.errors import (
    FloodWaitError,
    ChatWriteForbiddenError,
    UserBannedInChannelError,
    RPCError,
)
from telethon.tl.types import (
    DocumentAttributeVideo,
    InputMediaUploadedPhoto,
    InputMediaUploadedDocument,
)

try:
    from core.progress_bar import SimpleProgress
except Exception:
    SimpleProgress = None


# ───────────────── CONFIG ─────────────────
DEFAULT_TIMEOUT = 21600
MAX_TIMEOUT = 252000
MIN_DELAY = 10
MAX_DELAY = 30
MAX_RETRIES = 5
MAX_FLOODWAIT = 3900
MAX_THUMB_SIZE = 200 * 1024
TELEGRAM_ALBUM_LIMIT = 10

_global_delay_factor = 1.0
_ffmpeg_checked = False

# ───────────────── CROSS-PLATFORM FFMPEG DETECTION ─────────────────
def _get_ffmpeg_paths():
    """Detect FFmpeg paths for cross-platform support (Windows/Linux)."""
    # Try system PATH first (Linux/Codespaces will have it here)
    ffmpeg_in_path = shutil.which("ffmpeg")
    ffprobe_in_path = shutil.which("ffprobe")
    
    if ffmpeg_in_path and ffprobe_in_path:
        return ffmpeg_in_path, ffprobe_in_path
    
    # Windows fallback: try hardcoded path
    if platform.system() == "Windows":
        windows_ffmpeg = r"D:\ffmpeg\bin\ffmpeg.exe"
        windows_ffprobe = r"D:\ffmpeg\bin\ffprobe.exe"
        if os.path.isfile(windows_ffmpeg) and os.path.isfile(windows_ffprobe):
            return windows_ffmpeg, windows_ffprobe
    
    # If not found, return None tuple (will be caught by ensure_ffmpeg)
    return None, None

FFMPEG_BIN, FFPROBE_BIN = _get_ffmpeg_paths()


# ───────────────── SYSTEM CHECK ─────────────────
def _check_ffmpeg_codecs():
    """Check which video codecs are available in FFmpeg."""
    try:
        result = subprocess.run(
            [FFMPEG_BIN, "-codecs"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=5,
            check=False,
        )
        output = result.stdout.decode(errors="ignore")
        encoders = {
            "libx264": "libx264" in output,
            "libx264-ultrafast": "libx264" in output,
            "mpeg4": "mpeg4" in output,
            "aac": "aac" in output,
            "libmp3lame": "libmp3lame" in output,
        }
        print(f"[FFmpeg Codecs] libx264: {encoders['libx264']}, mpeg4: {encoders['mpeg4']}, aac: {encoders['aac']}, mp3: {encoders['libmp3lame']}")
        return True
    except Exception as e:
        print(f"⚠️  Could not check FFmpeg codecs: {e}")
        return False


def ensure_ffmpeg():
    global _ffmpeg_checked
    if _ffmpeg_checked:
        return

    if not FFMPEG_BIN or not FFPROBE_BIN:
        raise RuntimeError(
            "FFmpeg / FFprobe not found. "
            "Please install FFmpeg: "
            "Windows (local): Download from https://ffmpeg.org/download.html to D:\\ffmpeg\\bin | "
            "Codespaces/Linux: Run 'apt-get install ffmpeg' or update Dockerfile"
        )

    if not (os.path.isfile(FFMPEG_BIN) and os.path.isfile(FFPROBE_BIN)):
        raise RuntimeError(
            f"FFmpeg binaries not accessible: "
            f"ffmpeg={FFMPEG_BIN} (exists: {os.path.isfile(FFMPEG_BIN)}), "
            f"ffprobe={FFPROBE_BIN} (exists: {os.path.isfile(FFPROBE_BIN)})"
        )

    _check_ffmpeg_codecs()
    _ffmpeg_checked = True


# ───────────────── NORMALIZATION ─────────────────
def normalize_inputs(paths: List[Union[str, dict]]):
    out = []
    for item in paths:
        if isinstance(item, dict):
            out.append({
                "path": item.get("path"),
                "thumb": item.get("thumb"),
            })
        else:
            out.append({"path": item, "thumb": None})
    return out


# ───────────────── VALIDATION ─────────────────
def validate_file(p: str) -> bool:
    return (
        isinstance(p, str)
        and os.path.isfile(p)
        and os.path.getsize(p) > 0
    )


def validate_thumb(p: Optional[str]) -> bool:
    return (
        isinstance(p, str)
        and os.path.isfile(p)
        and p.lower().endswith(".jpg")
        and 0 < os.path.getsize(p) <= MAX_THUMB_SIZE
    )


# ───────────────── THUMB GENERATION ─────────────────
def generate_video_thumb(path: str) -> Optional[str]:
    try:
        ensure_ffmpeg()
        thumb_path = f"{path}.thumb_{int(time.time())}.jpg"

        subprocess.run(
            [
                FFMPEG_BIN,
                "-y",
                "-i", path,
                "-ss", "00:00:01.000",
                "-vframes", "1",
                "-vf", "scale=320:-1",
                thumb_path,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )

        return thumb_path if validate_thumb(thumb_path) else None
    except Exception:
        return None


# ───────────────── VIDEO PREP ─────────────────
def telegram_prepare_video(path: str) -> Optional[str]:
    if not path.lower().endswith((".mp4", ".mkv", ".mov", ".ts", ".webm", ".avi")):
        return path

    # Try simple stream copy first
    fixed = f"{path}.tgfix_{int(time.time())}.mp4"

    try:
        ensure_ffmpeg()
        result = subprocess.run(
            [
                FFMPEG_BIN,
                "-y",
                "-i", path,
                "-map", "0:v:0",
                "-map", "0:a?",
                "-c", "copy",
                "-movflags", "+faststart",
                fixed,
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            timeout=300,
        )

        if validate_file(fixed):
            print(f"✔ Stream copy succeeded: {fixed}")
            return fixed
        else:
            print(f"⚠ Stream copy created file but validation failed: {fixed}")
            try:
                os.remove(fixed)
            except:
                pass
    except subprocess.TimeoutExpired:
        print(f"⚠ Stream copy timeout (>5min) for: {path}")
        try:
            os.remove(fixed)
        except:
            pass
    except Exception as e:
        print(f"❌ Stream copy exception: {e}")
        try:
            os.remove(fixed)
        except:
            pass

    # If stream copy fails, try force re-encoding
    import sys
    print(f"Stream copy failed - attempting force re-encode for: {path}", flush=True)
    try:
        reencoded = force_reencode(path)
        sys.stdout.flush()
        if reencoded:
            print(f"✔ Force re-encode succeeded: {reencoded}", flush=True)
            return reencoded
    except Exception as e:
        print(f"⚠️  Exception in force_reencode: {e}", flush=True)
        import traceback
        traceback.print_exc()

    print(f"❌ Both stream copy and re-encode failed for: {path}", flush=True)
    return None


# ───────────────── METADATA ─────────────────
def extract_video_metadata(path: str):
    try:
        ensure_ffmpeg()
        r = subprocess.run(
            [
                FFPROBE_BIN,
                "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=width,height",
                "-show_entries", "format=duration",
                "-of", "json",
                path,
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=20,
            check=False,
        )

        data = json.loads(r.stdout.decode(errors="ignore"))
        streams = data.get("streams") or [{}]
        fmt = data.get("format") or {}

        w = int(streams[0].get("width", 0))
        h = int(streams[0].get("height", 0))
        d = int(float(fmt.get("duration", 0)))

        if w > 0 and h > 0 and d > 0:
            return w, h, d
    except Exception:
        pass

    return None


# ───────────────── CORRUPTION RECOVERY ─────────────────
def _check_disk_space(path: str, required_gb: float = 2.0) -> bool:
    """Check if there's enough disk space for re-encoding."""
    try:
        stat = os.statvfs(os.path.dirname(path) or ".")
        free_bytes = stat.f_bavail * stat.f_frsize
        free_gb = free_bytes / (1024 ** 3)
        if free_gb < required_gb:
            print(f"⚠️  Low disk space: {free_gb:.2f}GB available, {required_gb}GB required")
            return False
        return True
    except Exception as e:
        print(f"⚠️  Could not check disk space: {e}")
        return True  # Proceed anyway


def force_reencode(path: str) -> Optional[str]:
    """Re-encode video with multiple fallback strategies."""
    import sys
    try:
        ensure_ffmpeg()
        
        if not _check_disk_space(path):
            print(f"❌ Insufficient disk space for re-encoding: {path}", flush=True)
            return None
        
        # Get file size for reference
        try:
            file_size_mb = os.path.getsize(path) / (1024 * 1024)
            print(f"📹 Re-encoding video ({file_size_mb:.1f}MB): {path}", flush=True)
        except:
            file_size_mb = 0
        
        # Multiple encoding strategies if initial libx264 fails
        encoding_strategies = [
            {
                "name": "libx264_standard",
                "codec": "-c:v libx264 -preset fast -pix_fmt yuv420p",
                "audio": "-c:a aac -b:a 128k"
            },
            {
                "name": "libx264_ultrafast",
                "codec": "-c:v libx264 -preset ultrafast -pix_fmt yuv420p",
                "audio": "-c:a aac -b:a 128k"
            },
            {
                "name": "mpeg4_fallback",
                "codec": "-c:v mpeg4 -q:v 5",
                "audio": "-c:a libmp3lame -b:a 128k"
            },
            {
                "name": "copy_video_audio_only",
                "codec": "-c:v copy",
                "audio": "-c:a aac -b:a 128k"
            },
            {
                "name": "raw_copy_all",
                "codec": "-c:v copy",
                "audio": "-c:a copy"
            },
        ]
        
        for strategy in encoding_strategies:
            fixed = f"{path}.reencoded_{strategy['name']}_{int(time.time())}.mp4"
            
            # Build FFmpeg command with strategy-specific options
            cmd = [FFMPEG_BIN, "-y", "-i", path]
            cmd.extend(strategy["codec"].split())
            cmd.extend(["-movflags", "+faststart"])
            cmd.extend(strategy["audio"].split())
            cmd.append(fixed)
            
            try:
                print(f"  📊 Trying strategy: {strategy['name']}...")
                result = subprocess.run(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=600,
                    check=False,
                )
                
                stderr_output = result.stderr.decode(errors="ignore") if result.stderr else ""
                stdout_output = result.stdout.decode(errors="ignore") if result.stdout else ""
                
                # Check if output file was created and is valid
                if os.path.isfile(fixed) and os.path.getsize(fixed) > 0:
                    if validate_file(fixed):
                        out_size_mb = os.path.getsize(fixed) / (1024 * 1024)
                        print(f"✔️  Re-encode SUCCESS with '{strategy['name']}' ({out_size_mb:.1f}MB)")
                        return fixed
                    else:
                        print(f"⚠️  Re-encode output failed validation: {fixed}")
                        try:
                            os.remove(fixed)
                        except:
                            pass
                else:
                    # Debug: show why encoding didn't produce output
                    if "Unknown encoder" in stderr_output or "Encoder" in stderr_output:
                        print(f"⚠️  Encoder not available for '{strategy['name']}', trying next...")
                    elif "audio codec" in stderr_output.lower():
                        print(f"⚠️  Audio codec issue with '{strategy['name']}', trying next...")
                    else:
                        print(f"⚠️  No output from '{strategy['name']}': {stderr_output[:100] if stderr_output else 'No stderr'}")
                    
                    # Clean up failed attempt
                    try:
                        if os.path.isfile(fixed):
                            os.remove(fixed)
                    except:
                        pass
                        
            except subprocess.TimeoutExpired:
                print(f"❌ Re-encode timeout (>10min) with '{strategy['name']}'")
                try:
                    os.remove(fixed)
                except:
                    pass
                continue
            except Exception as e:
                print(f"❌ Re-encode error with '{strategy['name']}': {e}")
                try:
                    os.remove(fixed)
                except:
                    pass
                continue
        
        print(f"❌ All re-encoding strategies failed for: {path}")
        return None
        
    except Exception as e:
        print(f"❌ Force re-encode fatal error: {e}", flush=True)
        import traceback
        traceback.print_exc()
        return None


# ───────────────── PERMISSION CHECK ─────────────────
async def check_permissions(client, target):
    try:
        entity = await client.get_entity(target)

        if hasattr(entity, "broadcast") or hasattr(entity, "megagroup"):
            perms = await client.get_permissions(entity, client.me)
            if hasattr(perms, "send_messages") and not perms.send_messages:
                return False
    except (ChatWriteForbiddenError, UserBannedInChannelError):
        return False
    except Exception:
        pass

    return True


# ───────────────── SAFE EXEC ─────────────────
async def safe_exec(func: Callable[[], Awaitable], timeout):
    timeout = min(timeout, MAX_TIMEOUT)
    retry = 0
    backoff = 5

    while retry < MAX_RETRIES:
        try:
            return await asyncio.wait_for(func(), timeout)

        except FloodWaitError as e:
            await asyncio.sleep(min(e.seconds, MAX_FLOODWAIT))

        except (asyncio.TimeoutError, ConnectionError):
            await asyncio.sleep(backoff)

        except (ChatWriteForbiddenError, UserBannedInChannelError):
            return None

        except RPCError as e:
            msg = str(e).lower()
            if any(x in msg for x in (
                "file parts invalid",
                "media invalid",
                "video content type invalid",
                "media empty",
            )):
                return None
            await asyncio.sleep(backoff)

        except RuntimeError:
            # Propagate cancellation / explicit runtime errors immediately
            raise
        except Exception:
            traceback.print_exc()
            await asyncio.sleep(backoff)

        retry += 1
        backoff = min(backoff * 1.7, 120)

    return None


# ───────────────── MIME ─────────────────
def guess_mime(path: str):
    return mimetypes.guess_type(path)[0] or "application/octet-stream"


# ───────────────── UPLOAD CORE ─────────────────
async def upload_post(client, target, items, caption, reply_to, silent, timeout, progress, cancel_event=None):
    if not await check_permissions(client, target):
        return None

    prepared = []
    for entry in items:
        p = entry["path"]
        if not validate_file(p):
            print(f"⚠️  [SKIP] File validation failed: {p}")
            continue

        new_path = telegram_prepare_video(p)
        if new_path is None:
            print(f"❌ [VIDEO SKIP] Failed to prepare video: {p} - FFmpeg error or file corrupted")
            continue
        
        print(f"✅ [VIDEO OK] Prepared: {p}")
        thumb = entry.get("thumb")

        if new_path.lower().endswith((".mp4", ".mkv", ".mov", ".ts", ".webm", ".avi")):
            if not validate_thumb(thumb):
                thumb = generate_video_thumb(new_path)

        prepared.append({"path": new_path, "thumb": thumb})

    if not prepared:
        if caption:
            return await client.send_message(target, caption, reply_to=reply_to)
        return None

    stickers = [x for x in prepared if x["path"].lower().endswith((".webp", ".tgs"))]
    media = [x for x in prepared if x not in stickers]

    uploaded_bytes = 0

    def make_cb():
        last = 0

        def cb(cur, total=None):
            nonlocal last, uploaded_bytes
            # Allow cancellation from the callback
            if cancel_event is not None and getattr(cancel_event, "is_set", lambda: False)():
                raise RuntimeError("Upload cancelled by user")
            delta = cur - last
            last = cur
            if delta > 0:
                uploaded_bytes += delta
            if progress:
                progress.update(uploaded_bytes)

        return cb

    # ───── SINGLE ─────
    if len(media) == 1:
        item = media[0]
        p = item["path"]
        thumb = item["thumb"] if validate_thumb(item["thumb"]) else None

        attrs = []
        if p.lower().endswith((".mp4", ".mkv", ".mov", ".ts", ".webm", ".avi")):
            meta = extract_video_metadata(p)
            if meta:
                w, h, d = meta
                attrs = [DocumentAttributeVideo(d, w, h, supports_streaming=True)]

        try:
            result = await safe_exec(
                lambda: client.send_file(
                    target,
                    p,
                    caption=caption,
                    thumb=thumb,
                    attributes=attrs,
                    supports_streaming=True,
                    reply_to=reply_to,
                    silent=silent,
                    progress_callback=make_cb(),
                ),
                timeout,
            )
        except RuntimeError:
            # cancellation requested
            raise

        if not result and p.lower().endswith((".mp4", ".mkv", ".mov", ".ts", ".webm", ".avi")):
            fixed = force_reencode(p)
            if fixed:
                result = await safe_exec(
                    lambda: client.send_file(
                        target,
                        fixed,
                        caption=caption,
                        supports_streaming=True,
                        reply_to=reply_to,
                        silent=silent,
                    ),
                    timeout,
                )
        return result

    # ───── ALBUM ─────
    sent_objects = []
    for i in range(0, len(media), TELEGRAM_ALBUM_LIMIT):
        chunk = media[i:i + TELEGRAM_ALBUM_LIMIT]
        album = []

        for item in chunk:
            p = item["path"]

            try:
                file = await safe_exec(
                    lambda: client.upload_file(p, progress_callback=make_cb()),
                    timeout,
                )
            except RuntimeError:
                raise
            
            # If upload failed and it's a video, try force re-encode and retry
            if not file and p.lower().endswith((".mp4", ".mkv", ".mov", ".ts", ".webm", ".avi")):
                print(f"⚠️  Album upload failed for {p}, attempting force re-encode...")
                fixed = force_reencode(p)
                if fixed:
                    try:
                        file = await safe_exec(
                            lambda: client.upload_file(fixed, progress_callback=make_cb()),
                            timeout,
                        )
                    except RuntimeError:
                        raise
            
            if not file:
                print(f"⚠️  Skipping item (upload failed): {p}")
                continue

            if p.lower().endswith((".jpg", ".png")):
                album.append(InputMediaUploadedPhoto(file))
                continue

            thumb_file = None
            if validate_thumb(item["thumb"]):
                thumb_file = await safe_exec(
                    lambda: client.upload_file(item["thumb"]),
                    timeout,
                )

            attrs = []
            if p.lower().endswith((".mp4", ".mkv", ".mov", ".ts", ".webm", ".avi")):
                meta = extract_video_metadata(p)
                if meta:
                    w, h, d = meta
                    attrs = [DocumentAttributeVideo(d, w, h, supports_streaming=True)]

            album.append(
                InputMediaUploadedDocument(
                    file=file,
                    mime_type=guess_mime(p),
                    attributes=attrs,
                    thumb=thumb_file,
                )
            )

        if not album:
            continue

        sent = await safe_exec(
            lambda: client.send_file(
                target,
                album,
                caption=caption if i == 0 else None,
                reply_to=reply_to,
                silent=silent,
            ),
            timeout,
        )

        if sent:
            # collect sent message(s)
            sent_objects.append(sent)
        else:
            # fallback: send items individually and collect results
            for idx, item in enumerate(chunk):
                p = item["path"]
                thumb = item.get("thumb")
                
                # Set video attributes if it's a video file
                attrs = []
                if p.lower().endswith((".mp4", ".mkv", ".mov", ".ts", ".webm", ".avi")):
                    meta = extract_video_metadata(p)
                    if meta:
                        w, h, d = meta
                        attrs = [DocumentAttributeVideo(d, w, h, supports_streaming=True)]
                
                res = await safe_exec(
                    lambda item=item, idx=idx, thumb=thumb, attrs=attrs: client.send_file(
                        target,
                        item["path"],
                        caption=caption if i == 0 and idx == 0 else None,
                        thumb=thumb,
                        attributes=attrs,
                        reply_to=reply_to,
                        silent=silent,
                        supports_streaming=True,
                    ),
                    timeout,
                )
                if res:
                    sent_objects.append(res)

        await asyncio.sleep(random.uniform(MIN_DELAY, MAX_DELAY) * _global_delay_factor)

    for s in stickers:
        res = await safe_exec(
            lambda s=s: client.send_file(target, s["path"], silent=silent),
            timeout,
        )
        if res:
            sent_objects.append(res)

    # Return collected sent objects when available, else None to indicate no uploads were sent
    if not sent_objects:
        if caption:
            # If caption-only message was sent, that's a success, but we already returned above
            return None
        return None  # No successful uploads
    if len(sent_objects) == 1:
        return sent_objects[0]
    return sent_objects


# ───────────────── ENGINE ─────────────────
async def reupload_with_pool(
    clients,
    target,
    paths,
    caption="",
    timeout=DEFAULT_TIMEOUT,
    reply_to=None,
    silent=False,
    cancel_event=None,
):
    if not clients:
        return None

    normalized = normalize_inputs(paths)

    total = sum(
        os.path.getsize(x["path"])
        for x in normalized
        if validate_file(x["path"])
    )

    progress = None
    if SimpleProgress and total > 0:
        progress = SimpleProgress(total, prefix="⬆️ Uploading")
        progress.set_stage("Uploading")
        result = await upload_post(
            clients[0], target, normalized, caption, reply_to, silent, timeout, progress, cancel_event=cancel_event
        )
    else:
        result = await upload_post(
            clients[0], target, normalized, caption, reply_to, silent, timeout, None, cancel_event=cancel_event
        )

    if progress:
        progress.done()

    return result


# ───────────────── WRAPPER ─────────────────
class Uploader:
    def __init__(self, clients):
        self.clients = clients

    async def reupload(self, *args, **kwargs):
        return await reupload_with_pool(self.clients, *args, **kwargs)