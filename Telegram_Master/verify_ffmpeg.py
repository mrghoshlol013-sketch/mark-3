#!/usr/bin/env python3
"""
FFmpeg verification script for Telegram_Master
Checks if FFmpeg is properly installed and accessible on both Windows and Codespaces/Linux
"""

import os
import shutil
import platform
import subprocess
import sys

def verify_ffmpeg():
    """Verify FFmpeg installation."""
    print("=" * 60)
    print("FFmpeg Verification for Telegram_Master")
    print("=" * 60)
    print(f"\n📌 Platform: {platform.system()} {platform.release()}")
    print(f"🐍 Python: {sys.version}\n")

    # Check PATH
    ffmpeg_in_path = shutil.which("ffmpeg")
    ffprobe_in_path = shutil.which("ffprobe")

    print("🔍 Checking system PATH...")
    if ffmpeg_in_path:
        print(f"  ✅ ffmpeg found in PATH: {ffmpeg_in_path}")
    else:
        print(f"  ❌ ffmpeg NOT found in PATH")

    if ffprobe_in_path:
        print(f"  ✅ ffprobe found in PATH: {ffprobe_in_path}")
    else:
        print(f"  ❌ ffprobe NOT found in PATH")

    # Check Windows hardcoded path
    if platform.system() == "Windows":
        print("\n🔍 Checking Windows hardcoded path...")
        windows_ffmpeg = r"D:\ffmpeg\bin\ffmpeg.exe"
        windows_ffprobe = r"D:\ffmpeg\bin\ffprobe.exe"
        
        if os.path.isfile(windows_ffmpeg):
            print(f"  ✅ ffmpeg found: {windows_ffmpeg}")
        else:
            print(f"  ❌ ffmpeg NOT found: {windows_ffmpeg}")
        
        if os.path.isfile(windows_ffprobe):
            print(f"  ✅ ffprobe found: {windows_ffprobe}")
        else:
            print(f"  ❌ ffprobe NOT found: {windows_ffprobe}")

    # Test FFmpeg versions
    print("\n🔍 Testing FFmpeg versions...")
    try:
        result = subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            version_line = result.stdout.split('\n')[0]
            print(f"  ✅ FFmpeg version: {version_line}")
        else:
            print(f"  ❌ FFmpeg version check failed")
    except Exception as e:
        print(f"  ❌ FFmpeg version check error: {e}")

    try:
        result = subprocess.run(
            ["ffprobe", "-version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            version_line = result.stdout.split('\n')[0]
            print(f"  ✅ FFprobe version: {version_line}")
        else:
            print(f"  ❌ FFprobe version check failed")
    except Exception as e:
        print(f"  ❌ FFprobe version check error: {e}")

    # Final recommendation
    print("\n" + "=" * 60)
    if (ffmpeg_in_path or (platform.system() == "Windows" and os.path.isfile(r"D:\ffmpeg\bin\ffmpeg.exe"))):
        print("✅ FFmpeg is properly configured! Videos should upload correctly.")
    else:
        print("❌ FFmpeg not found! Video uploads will fail.")
        if platform.system() == "Windows":
            print("\n📝 Windows Setup:")
            print("   1. Download FFmpeg from: https://ffmpeg.org/download.html")
            print("   2. Extract to: D:\\ffmpeg\\bin")
            print("   3. Ensure ffmpeg.exe and ffprobe.exe are in that folder")
        else:
            print("\n📝 Linux/Codespaces Setup:")
            print("   1. Run: apt-get update && apt-get install -y ffmpeg")
            print("   2. Verify: which ffmpeg && which ffprobe")
    print("=" * 60)

if __name__ == "__main__":
    verify_ffmpeg()
