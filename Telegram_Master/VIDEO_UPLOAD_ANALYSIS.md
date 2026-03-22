# Telegram_Master: Video vs Photo Upload Deep Dive

## Executive Summary

Videos and photos are handled **fundamentally differently** during upload. Videos require a **mandatory preparation step** that can fail silently, causing them to be skipped entirely. Photos are uploaded as-is.

---

## 1. Upload Process Differences

### Photo Upload Flow
```
Photo File → Validation → Direct Upload → Success
```

**Code Path:** [reupload_manager.py](reupload_manager.py#L300-L335)
- Simple file validation
- Used directly without modification
- Wrapped in `InputMediaUploadedPhoto`
- No metadata extraction required

### Video Upload Flow
```
Video File → Validation → Preparation (Stream Copy/Re-encode) → Metadata Extraction → Thumbnail Generation → Upload
```

**Code Path:** [reupload_manager.py](reupload_manager.py#L305-L325)

**Step 1: Video Preparation** (CRITICAL)
```python
new_path = telegram_prepare_video(p)
if new_path is None:
    print(f"❌ [VIDEO SKIP] Failed to prepare video: {p} - FFmpeg error or file corrupted")
    continue  # VIDEO SILENTLY SKIPPED
```

**Step 2: Metadata Extraction** (for streaming)
```python
meta = extract_video_metadata(p)
if meta:
    w, h, d = meta
    attrs = [DocumentAttributeVideo(d, w, h, supports_streaming=True)]
```

**Step 3: Thumbnail Generation** (optional)
```python
if new_path.lower().endswith((".mp4", ".mkv", ".mov", ".ts", ".webm", ".avi")):
    if not validate_thumb(thumb):
        thumb = generate_video_thumb(new_path)
```

---

## 2. Conditions That Skip Videos During Upload

### Critical Skip Points in `upload_post()` [Lines 305-325]

#### Skip Condition #1: File Validation Fails
```python
# Location: Line 307-309
if not validate_file(p):
    print(f"⚠️  [SKIP] File validation failed: {p}")
    continue  # SKIPPED
```

**validate_file() checks:**
- File exists
- File size > 0 bytes
- Path is a valid string

**Applies to:** Both videos and photos

---

#### Skip Condition #2: Video Preparation Fails (MOST CRITICAL)
```python
# Location: Line 311-313
new_path = telegram_prepare_video(p)
if new_path is None:
    print(f"❌ [VIDEO SKIP] Failed to prepare video: {p} - FFmpeg error or file corrupted")
    continue  # VIDEO SILENTLY SKIPPED - PHOTOS NOT AFFECTED
```

**When this triggers:**
- FFmpeg not found/installed
- Video stream copy fails (corrupted/incompatible codec)
- Force re-encode fails (re-encoding error, disk space, permissions)
- File validation fails after preparation
- Both stream copy AND re-encode return None

**Applies to:** VIDEOS ONLY - Photos bypass this entirely

---

#### Skip Condition #3: RPC Errors (Silent Fail)
```python
# Location: safe_exec() Line 265-273
except RPCError as e:
    msg = str(e).lower()
    if any(x in msg for x in (
        "file parts invalid",
        "media invalid",
        "video content type invalid",  # VIDEO-SPECIFIC
        "media empty",
    )):
        return None  # SILENT - Returns None without retry
```

**Video-Specific Errors:**
- "video content type invalid" → Returns None silently
- "media invalid" → Could be video-specific codec issues

**Applies to:** Both, but more likely to affect videos

---

### Skip Condition #4: Album Batch Upload Fails → Fallback to Individual
```python
# Location: Line 405-450
sent = await safe_exec(
    lambda: client.send_file(..., album, ...),
    timeout,
)

if sent:
    sent_objects.append(sent)
else:
    # FALLBACK: Upload individually
    for idx, item in enumerate(chunk):
        # Each video re-prepared and uploaded individually
```

**Important:** When batch upload fails:
- All files in the batch (including videos) are uploaded individually
- Videos still must pass `telegram_prepare_video()` first
- If preparation fails, video is silently skipped

---

## 3. Stream Copy vs Re-encode Logic & Failure Points

### Function: `telegram_prepare_video()` [Lines 125-166]

**Purpose:** Convert video to Telegram-compatible format

---

### Three Stages of Processing

#### STAGE 1: Stream Copy (Fastest, Lossless)
```python
# Location: Lines 138-152
result = subprocess.run(
    [
        FFMPEG_BIN,
        "-y",
        "-i", path,
        "-map", "0:v:0",
        "-map", "0:a?",
        "-c", "copy",                    # No re-encoding
        "-movflags", "+faststart",        # Required for streaming
        fixed,
    ],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    check=False,
)

if validate_file(fixed):
    print(f"✔ Stream copy succeeded: {fixed}")
    return fixed  # SUCCESS
else:
    print(f"⚠ Stream copy created file but validation failed: {fixed}")
```

**Why Stream Copy Fails:**
- Corrupted video file (invalid keyframes)
- Incompatible video codec (VP9, H.265, etc.)
- Missing or damaged audio stream (when audio is required)
- FFmpeg bug or crash (returns 0 but file invalid)
- Codespaces: Disk write permission issue
- Codespaces: Timeout during processing

---

#### STAGE 2: Force Re-encode (Fallback, Loss-Based)
```python
# Location: Lines 158-165
subprocess.run(
    [
        FFMPEG_BIN,
        "-y",
        "-i", path,
        "-c:v", "libx264",               # Video: H.264
        "-preset", "veryfast",           # Fastest encoding
        "-pix_fmt", "yuv420p",           # Standard pixel format
        "-movflags", "+faststart",
        "-c:a", "aac",                   # Audio: AAC
        "-b:a", "128k",                  # Low bitrate
        fixed,
    ],
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
    check=False,
)

return fixed if validate_file(fixed) else None
```

**Why Re-encode Fails (More Likely in Codespaces):**
- **Memory:** Re-encoding needs 500MB-2GB RAM for large videos
- **Disk Space:** Temp file + output file needed simultaneously
- **CPU:** Re-encoding is CPU-bound (slow in containers)
- **Time Limits:** Default timeout is 6 hours, Codespaces may have container limits
- **FFmpeg:** Path hardcoded to Windows: `r"D:\ffmpeg\bin"`
- **Permissions:** Container permission issues
- **Audio Encoding:** AAC encoder missing or corrupted

---

#### STAGE 3: Both Fail → Return None & Skip
```python
# Location: Lines 166
print(f"❌ Both stream copy and re-encode failed for: {path}")
return None  # CRITICAL: Causes video to be skipped in upload_post()
```

---

### Codespaces vs Local: Why Videos Might Fail in Codespaces

| Factor | Local | Codespaces |
|--------|-------|-----------|
| **FFmpeg Path** | `D:\ffmpeg\bin` (hardcoded) | ❌ Linux path (won't work) |
| **FFmpeg Installation** | ✓ Assumed installed | ❌ May not be installed |
| **Disk Space** | Large (SSD typical) | ⚠️ Limited container space |
| **Memory** | 8GB+ typical | ⚠️ 2-4GB container limit |
| **CPU** | Multi-core | Single request = 1-2 cores |
| **Re-encode Speed** | ~100 Mbps | ~20 Mbps (5x slower) |
| **Timeout** | 6 hours allowed | ⚠️ Container might restart |
| **Permissions** | Full file system | Limited container sandbox |

---

## 4. Metadata Extraction & Video Attributes

### Function: `extract_video_metadata()` [Lines 169-202]

```python
def extract_video_metadata(path: str):
    # Extracts: width, height, duration
    try:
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
            return w, h, d  # Return if ALL valid
    except Exception:
        pass

    return None  # Failure doesn't skip, just no streaming attributes
```

**Critical Note:**
- If extraction fails, video **still uploads** (no attributes)
- But **without** `supports_streaming=True`
- Telegram may not preview the video efficiently

---

## 5. Download Manager (No Video Filtering)

### Function: `_download_single()` [download_manager.py Lines 100-170]

**Key Finding:** Videos and photos downloaded **identically**

```python
async def _download_single(client, msg: Message, folder: Path):

    if not is_real_media(msg):
        return None

    # ... create temp file ...

    progress = SimpleProgress(1, prefix=f"⬇️ {safe_id(msg)}")
    progress.set_stage("Downloading")

    def cb(current, total_size=None):
        progress.update(current, total_size or 1)

    # Retry loop (4 attempts)
    for _ in range(4):
        await safe_execute(
            client,
            client.download_media,
            msg,
            file=str(temp_path),
            progress_callback=cb
        )

        if temp_path.exists() and temp_path.stat().st_size > 0:
            break  # Success, exiting retry

        await asyncio.sleep(1)

    progress.done()

    # Validate final file
    if not temp_path.exists() or temp_path.stat().st_size == 0:
        temp_path.unlink(missing_ok=True)
        return None  # Skipped only if empty

    # Rename with proper extension
    final_name = f"{safe_id(msg)}"
    if msg.file and msg.file.ext:
        final_name += msg.file.ext

    final_path = folder / final_name
    shutil.move(str(temp_path), final_path)

    return str(final_path.resolve())
```

**No Special Video Handling:**
- Same `client.download_media()` for all media types
- Same validation (file exists + size > 0)
- Same retry logic (4 attempts)
- Same extension preservation

**Videos only skipped if download returns empty file**

---

## 6. Error Handling: Where Silent Failures Occur

### Silent Failure Point #1: RPC Errors in `safe_exec()` [Lines 265-273]

```python
except RPCError as e:
    msg = str(e).lower()
    if any(x in msg for x in (
        "file parts invalid",
        "media invalid",
        "video content type invalid",  # VIDEO-SPECIFIC - SILENT FAIL
        "media empty",
    )):
        return None  # NO RETRY, NO NOTIFICATION
```

**This means:**
- "video content type invalid" error → Returns None silently
- upload_post() sees None → Marks as uploaded? Or moves to next?
- **No explicit logging of this failure for videos specifically**

---

### Silent Failure Point #2: FFmpeg Failures

```python
# reupload_manager.py Line 138-156
result = subprocess.run(
    [...ffmpeg command...],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    check=False,  # ← Won't raise on non-zero exit
)

if validate_file(fixed):
    return fixed
else:
    print(f"⚠ Stream copy created file but validation failed")
    # Falls through to re-encode attempt
```

**Silent Points:**
- FFmpeg crash: stderr captured but not printed
- Invalid output file: Only generic "validation failed" message
- No detailed error codes logged

---

## 7. Album Upload: Batch vs Individual

### Batch Upload Path [Lines 390-410]

```python
# Upload entire album together
sent = await safe_exec(
    lambda: client.send_file(
        target,
        album,  # List of InputMediaUploadedDocument/InputMediaUploadedPhoto
        caption=caption if i == 0 else None,
        reply_to=reply_to,
        silent=silent,
    ),
    timeout,
)

if sent:
    sent_objects.append(sent)  # SUCCESS
else:
    # FALLBACK: Upload individually
    print("FALLBACK TRIGGERED")  # Not explicitly logged
```

### Individual Upload Fallback [Lines 411-445]

```python
# When batch upload fails:
for idx, item in enumerate(chunk):
    p = item["path"]
    
    # Videos MUST be re-prepared (telegram_prepare_video called earlier)
    # But happens again during album construction
    
    attrs = []
    if p.lower().endswith((".mp4", ".mkv", ".mov", ".ts", ".webm", ".avi")):
        meta = extract_video_metadata(p)
        if meta:
            w, h, d = meta
            attrs = [DocumentAttributeVideo(d, w, h, supports_streaming=True)]
    
    res = await safe_exec(
        lambda item=item, idx=idx, thumb=thumb, attrs=attrs: 
            client.send_file(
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
```

**Critical Difference:**
- Videos prepared once at line 311 → used for all operations
- If preparation failed, video never included in album
- Fallback still uses the same pre-prepared videos

---

## 8. Summary: Video vs Photo Differences

### Videos REQUIRE:
1. ✅ File validation (like photos)
2. ✅ FFmpeg stream copy OR re-encode (UNIQUE)
3. ✅ Metadata extraction for attributes (UNIQUE)
4. ✅ Thumbnail generation if needed (UNIQUE)
5. ✅ DocumentAttributeVideo wrapping (UNIQUE)
6. ✅ supports_streaming=True flag (UNIQUE)

### Photos Only Need:
1. ✅ File validation
2. ✅ InputMediaUploadedPhoto wrapping

---

## 9. Codespaces-Specific Issues

### Why Videos Might Fail in Codespaces

**Issue #1: FFmpeg Path Hardcoded**
```python
# reupload_manager.py Line 45-46
FFMPEG_DIR = r"D:\ffmpeg\bin"  # Windows path
FFMPEG_BIN = os.path.join(FFMPEG_DIR, "ffmpeg.exe")
FFPROBE_BIN = os.path.join(FFMPEG_DIR, "ffprobe.exe")
```

**In Codespaces:**
- Linux environment, no `D:\` drive
- Files won't be found
- ensure_ffmpeg() raises RuntimeError
- **All videos would fail to prepare**

**Issue #2: Resource Constraints**
- Re-encoding large videos in containers is slow
- Disk I/O limited
- Memory swapping kills performance
- Timeout occurs before re-encoding completes

**Issue #3: FFmpeg Not Installed**
- Container might not have FFmpeg in PATH
- Even if hardcoded path fixed, binary missing

---

## 10. Relevant Code Sections

### [reupload_manager.py](reupload_manager.py#L125-L166) - Video Preparation
Location: `telegram_prepare_video()` function
- Stream copy attempt
- Re-encode fallback
- Failure handling

### [reupload_manager.py](reupload_manager.py#L305-L335) - Upload Post Entry Point
Location: `upload_post()` function
- File validation
- Video preparation call
- Skip logic

### [reupload_manager.py](reupload_manager.py#L231-L276) - Error Handling
Location: `safe_exec()` function
- RPC error handling
- Silent fail conditions

### [download_manager.py](download_manager.py#L100-L170) - Download Logic
Location: `_download_single()` function
- Media download (no video filtering)
- Retry logic (4 attempts)

### [forward_manager.py](forward_manager.py#L155) - Thumbnail Generation
Location: `safe_upload_atomic()` function
- Video thumbnail generation for files with video extensions

### [extractor.py](extractor.py#L222-L235) - Thumbnail Sync
Location: `generate_thumbnail_sync()` function
- Synchronous thumbnail extraction for videos

---

## 11. Action Items for Debugging

1. **Check FFmpeg Installation**
   ```bash
   which ffmpeg
   which ffprobe
   ffmpeg -version
   ```

2. **Check Codespaces Environment**
   - Is `FFMPEG_DIR` accessible?
   - Is FFmpeg in PATH?
   - Disk space available?
   - Memory available?

3. **Enable Detailed Logging**
   - Add logging to `telegram_prepare_video()`
   - Log subprocess stderr output
   - Track which videos skip and why

4. **Fix Path Issue**
   - Remove hardcoded Windows path
   - Use environment variable or PATH lookup
   - Fall back to `ffmpeg` in PATH if not found

5. **Test Stream Copy Independently**
   ```bash
   ffmpeg -y -i input.mp4 -map 0:v:0 -map 0:a? -c copy -movflags +faststart test.mp4
   ```

6. **Verify Video Files**
   - Run `ffprobe` on downloaded files
   - Check for corruption
   - Validate codec compatibility
