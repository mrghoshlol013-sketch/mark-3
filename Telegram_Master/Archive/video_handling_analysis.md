# Video Handling Analysis - Telegram_Master Codebase

## Executive Summary
**Videos are NOT being skipped.** The codebase has comprehensive, explicit support for video uploads with special handling (thumbnails, metadata, re-encoding). No conditions are found that would filter out or skip video files.

---

## 1. HOW VIDEOS ARE HANDLED DURING REUPLOAD/FORWARD

### A. **Reupload Manager** (`reupload_manager.py`)

#### 1.1 Video Recognition (Line 126)
```python
def telegram_prepare_video(path: str) -> Optional[str]:
    if not path.lower().endswith((".mp4", ".mkv", ".mov", ".ts", ".webm", ".avi")):
        return path
```
**Supported formats:** `.mp4`, `.mkv`, `.mov`, `.ts`, `.webm`, `.avi`

#### 1.2 Video Preparation Pipeline
Videos go through a 3-step process before upload:

1. **Stream Copy** (Lines 126-160)
   - Attempts fast copy without re-encoding
   - Sets `movflags=+faststart` for Telegram optimization
   - Returns prepared file if successful

2. **Force Re-encode Fallback** (Lines 261-280)
   - If stream copy fails, video is re-encoded
   - Uses libx264 codec, 128k audio, veryfast preset
   - Output: New `.mp4` file

3. **Return None Only If Both Fail** (Line 160)
   ```python
   if new_path is None:
       continue  # File is skipped only if preparation returns None
   ```
   **THIS IS THE ONLY SKIP CONDITION FOR VIDEOS**

#### 1.3 Thumbnail Generation (Lines 101-122)
- Auto-generates `.jpg` thumbnail from video at 1-second mark
- Scales to 320px width
- Only applied to `.mp4`, `.mkv`, `.mov`, `.ts`, `.webm`, `.avi` files
- Line 315: `if not validate_thumb(thumb): thumb = generate_video_thumb(new_path)`

#### 1.4 Video Metadata Extraction (Lines 165-194)
```python
def extract_video_metadata(path: str):
    # Extracts: width, height, duration
    # Used for DocumentAttributeVideo attributes
```
Applied at:
- **Single file upload** (Line 335): Creates `DocumentAttributeVideo` 
- **Album upload** (Line 417): Creates `DocumentAttributeVideo`
- **Fallback individual send** (Line 460): Creates `DocumentAttributeVideo`

---

### B. **Forward Manager** (`forward_manager.py`)

#### 1.5 Video Detection in Forward (Line 53)
```python
async def safe_upload_atomic(client, tgt, paths: List[str], caption: str):
    for p in paths:
        thumb = find_or_generate_thumbnail(p) if Path(p).suffix.lower() in (".mp4", ".mkv", ".mov") else None
```

#### 1.6 Download Path Handling (Lines 105-150)
- Downloads all media from messages that have media (no video filter)
- Line 119: `media_msgs = [m for m in msgs if getattr(m, "media", None)]`
- **NO skip for videos after download**

#### 1.7 No Video Skip Conditions
- Line 163: `if not has_media_or_text(item): return` - Checks if media OR text exists (doesn't skip videos)
- No animation filter applied to videos
- No file type restrictions

---

### C. **Main Processing** (`main.py`)

#### 1.8 Folder Upload Video Support (Line 321)
```python
if f.lower().endswith((".mp4", ".mkv", ".mov", ".jpg", ".jpeg", ".png", ".pdf", ".webp", ".gif")):
    files.append(os.path.join(root, f))
```
**Videos are explicitly included in file collection**

#### 1.9 Video Thumbnail Generation for Relay (Lines 246-253)
```python
if fpath.suffix.lower() in {".mp4", ".mkv", ".mov"}:
    thumb_path = thumbs_dir / f"{fpath.stem}.jpg"
    if not thumb_path.exists():
        try:
            generate_thumbnail_sync(str(fpath), str(thumb_path))
```

---

## 2. WHERE VIDEOS MIGHT GET SKIPPED (CRITICAL POINTS)

### ✅ Only Skip Condition: Video Preparation Failure

**Location:** `reupload_manager.py`, Line 301-307

```python
async def upload_post(client, target, items, caption, reply_to, silent, timeout, progress, cancel_event=None):
    prepared = []
    for entry in items:
        p = entry["path"]
        if not validate_file(p):
            continue

        new_path = telegram_prepare_video(p)
        if new_path is None:  # <<<< SKIP HAPPENS HERE
            continue
        # ... rest of video processing
```

**Videos are skipped ONLY if `telegram_prepare_video()` returns `None`.**

When does this happen?
- FFmpeg stream copy fails **AND**
- FFmpeg force re-encode fails **AND**
- No fallback mechanism available

---

## 3. FILE TYPE RESTRICTIONS & FILTERS

### 3.1 Video Files Explicitly Supported (Line 126)
```python
(".mp4", ".mkv", ".mov", ".ts", ".webm", ".avi")
```

### 3.2 File Validation (Line 79-85)
```python
def validate_file(p: str) -> bool:
    return (
        isinstance(p, str)
        and os.path.isfile(p)
        and os.path.getsize(p) > 0
    )
```
**No media type restrictions - ANY file >0 bytes passes validation**

### 3.3 Sticker Handling (Separate from Videos) (Line 321)
```python
stickers = [x for x in prepared if x["path"].lower().endswith((".webp", ".tgs"))]
media = [x for x in prepared if x not in stickers]
```
- Stickers handled separately but VIDEOs stay in `media` array
- Stickers uploaded last, videos uploaded first

### 3.4 NO Animation Filter for Videos
**IMPORTANT:** The `is_animation()` function in `main.py` (Lines 86-92):
```python
def is_animation(msg) -> bool:
    if not msg or not msg.media:
        return False
    doc = getattr(msg.media, "document", None)
    if doc:
        return any(getattr(a, "animated", False) for a in getattr(doc, "attributes", []))
    return getattr(msg, "gif", False)
```

**This function is defined but NEVER CALLED in the codebase for video filtering.**

---

## 4. ERROR HANDLING FOR VIDEOS

### 4.1 Safe Execution Wrapper (Lines 200-250)
```python
async def safe_exec(func: Callable[[], Awaitable], timeout):
    # Catches errors, retries, but doesn't skip videos specifically
    # Handles:
    # - FloodWaitError (waits and retries)
    # - TimeoutError (retries)
    # - ChatWriteForbiddenError (returns None)
    # - media_invalid, video_content_type_invalid (returns None)
```

Only these errors cause actual skip:
- `ChatWriteForbiddenError`
- `UserBannedInChannelError`
- `file_parts_invalid`
- `media_invalid`
- `video_content_type_invalid`
- `media_empty`

---

## 5. UPLOAD STRATEGIES FOR VIDEOS

### 5.1 Single Video Upload (Lines 333-368)
```python
if len(media) == 1:
    # Direct send with DocumentAttributeVideo attributes
    # If fails: try force_reencode() and send again
```

### 5.2 Album Upload (Videos in Groups) (Lines 371-434)
```python
for i in range(0, len(media), TELEGRAM_ALBUM_LIMIT):  # Max 10 per album
    # Upload as InputMediaUploadedDocument with video attributes
```

### 5.3 Fallback Individual Send (Lines 440-476)
If album send fails, send each item individually as document

---

## 6. SUMMARY: VIDEO SKIP CONDITIONS

| Condition | Line(s) | Result |
|-----------|---------|--------|
| `telegram_prepare_video()` returns `None` | 301-307 | ✅ **SKIPPED** |
| Invalid file size (0 bytes) | 79-85 | ✅ **SKIPPED** |
| File doesn't exist | 79-85 | ✅ **SKIPPED** |
| Send fails with forbidden error | 213-215 | ✅ **SKIPPED** |
| Send fails with banned error | 216-217 | ✅ **SKIPPED** |
| `has_media_or_text()` is False | forward_manager.py:163 | ✅ **SKIPPED** |
| Already downloaded (cached) | file_handler.py | ✅ **SKIPPED** |
| NSFW check fails (if enabled) | forward_manager.py:167 | ✅ **SKIPPED** |

---

## 7. KEY CODE BLOCKS

### Finding Videos in Upload Flow

**Reupload Manager - Video Preparation (reupload_manager.py)**
```python
# Line 126-160: telegram_prepare_video()
# Detects video format, attempts stream copy, falls back to re-encoding

# Line 165-194: extract_video_metadata()
# Gets width, height, duration for Telegram video attributes

# Line 101-122: generate_video_thumb()
# Creates thumbnail from 1-second mark

# Line 261-280: force_reencode()
# Re-encodes failed videos with h264+aac
```

**Forward Manager - Video Upload (forward_manager.py)**
```python
# Line 53: Generates thumbnail for .mp4, .mkv, .mov
# Line 105-150: Downloads media (including videos)
# Line 163: Skips only if NO media AND NO text
```

**Main - Video File Collection (main.py)**
```python
# Line 321: Explicitly includes .mp4, .mkv, .mov in file list
# Line 246-253: Generates thumbnails for videos
```

---

## CONCLUSION

**Videos are NOT being filtered or skipped during reupload/forward operations.**

The only way a video is skipped is if:
1. File doesn't exist
2. File is 0 bytes
3. `telegram_prepare_video()` fails (FFmpeg preparation fails completely)
4. Send operation fails with a Telegram-specific error
5. Message already marked as downloaded/processed

**There is NO media type restriction, NO animation filter, and NO condition that specifically targets videos for exclusion.**
