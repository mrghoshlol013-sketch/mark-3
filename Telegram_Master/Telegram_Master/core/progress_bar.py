import sys
import time
import threading
import shutil
from pathlib import Path


class SimpleProgress:
    """
    Advanced single-line progress bar for upload/download tasks.
    ✅ Dynamic percentage in a single bar
    ✅ Cumulative & per-item progress
    ✅ Album mode
    ✅ Thread-safe
    ✅ ETA, speed, elapsed
    """

    def __init__(self, total_items: int = 1, prefix: str = "", file_path: str = None, album_mode: bool = False):
        # If file_path provided, treat total_items as file size in bytes
        if file_path:
            file_path = Path(file_path)
            if file_path.exists() and file_path.is_file():
                total_items = file_path.stat().st_size

        self.total = max(int(total_items), 1)
        self.current = 0
        self.prefix = prefix or "Progress"
        self.stage = ""
        self.start_time = time.time()
        self.bar_len = 30
        self.album_mode = album_mode

        # Thread-safety
        self._lock = threading.Lock()
        self._last_update_time = self.start_time
        self._last_bytes = 0
        self._speed_avg = 0.0
        self.is_tty = sys.stdout.isatty()
        self.done_flag = False

        # For multi-item tracking
        self._item_idx = 0
        self._total_items = total_items

    # -----------------------------
    # Helpers
    # -----------------------------
    @staticmethod
    def _format_size(size_bytes: float) -> str:
        size_bytes = max(size_bytes, 0)
        for unit in ["B", "KB", "MB", "GB", "TB"]:
            if size_bytes < 1024:
                return f"{size_bytes:.2f}{unit}"
            size_bytes /= 1024
        return f"{size_bytes:.2f}PB"

    @staticmethod
    def _format_time(seconds: float) -> str:
        return time.strftime("%H:%M:%S", time.gmtime(max(0, seconds)))

    def _get_terminal_width(self):
        try:
            return shutil.get_terminal_size().columns
        except Exception:
            return 120

    def _safe_write(self, text: str):
        if self.is_tty:
            width = self._get_terminal_width()
            sys.stdout.write("\r" + text[:width - 1])
            sys.stdout.flush()
        else:
            print(text)

    # -----------------------------
    # Stage Control
    # -----------------------------
    def set_stage(self, stage_name: str):
        with self._lock:
            self.stage = stage_name
            self.start_time = time.time()
            self._last_update_time = self.start_time
            self._last_bytes = 0
            self.current = 0
            self._speed_avg = 0.0
            self.done_flag = False
            self._item_idx = 0
            if self.is_tty:
                sys.stdout.write("\r\033[2K")
                sys.stdout.flush()
            else:
                print(f"🔹 {self.stage}...")

    # -----------------------------
    # Core Progress Update
    # -----------------------------
    def update(self, current_bytes: int = None, total_bytes: int = None,
               item_idx: int = None, total_items: int = None):
        """
        Update progress dynamically.
        Supports per-file or cumulative multi-file progress.
        """
        if self.done_flag:
            return

        with self._lock:
            now = time.time()

            # Update total if new value provided
            if total_bytes is not None and total_bytes > 0:
                self.total = max(int(total_bytes), 1)

            if current_bytes is not None:
                self.current = max(0, min(float(current_bytes), float(self.total)))

            if item_idx is not None:
                self._item_idx = item_idx
            if total_items is not None:
                self._total_items = total_items

            # Percentage
            percent = (self.current / self.total) * 100
            percent = min(percent, 100.0)

            # Speed calculation
            elapsed = now - self.start_time
            delta_time = max(now - self._last_update_time, 0.05)
            delta_bytes = max(self.current - self._last_bytes, 0)
            instant_speed = delta_bytes / delta_time

            # Smooth average speed
            self._speed_avg = self._speed_avg * 0.85 + instant_speed * 0.15 if self._speed_avg else instant_speed

            self._last_bytes = self.current
            self._last_update_time = now

            # ETA
            remaining = (self.total - self.current) / self._speed_avg if self._speed_avg > 0 else 0
            speed_str = self._format_size(self._speed_avg) + "/s"
            elapsed_str = self._format_time(elapsed)
            remaining_str = self._format_time(remaining)

            # Progress bar
            filled_len = int(self.bar_len * percent / 100)
            bar = "█" * filled_len + "-" * (self.bar_len - filled_len)

            # Multi-item info
            item_info = ""
            if self.album_mode and self._total_items > 1:
                item_info = f"({self._item_idx}/{self._total_items}) "

            line = (
                f"{self.prefix} | {self.stage} {item_info}| "
                f"[{bar}] {percent:6.2f}% | "
                f"{self._format_size(self.current)}/{self._format_size(self.total)} | "
                f"{speed_str} | ETA: {remaining_str} | Elapsed: {elapsed_str}"
            )

            self._safe_write(line)

    # -----------------------------
    # Completion
    # -----------------------------
    def done(self):
        with self._lock:
            if self.done_flag:
                return
            self.done_flag = True
            total_time = time.time() - self.start_time
            self.current = self.total
            bar = "█" * self.bar_len
            final_line = (
                f"{self.prefix} | {self.stage} ✅ Done | "
                f"[{bar}] 100.00% | {self._format_size(self.total)} | "
                f"Total Time: {self._format_time(total_time)}"
            )
            if self.is_tty:
                sys.stdout.write("\r\033[2K" + final_line + "\n")
                sys.stdout.flush()
            else:
                print(final_line)

    # -----------------------------
    # Telethon Callback Wrapper
    # -----------------------------
    def callback(self):
        return lambda current, total=None: self.update(current, total)