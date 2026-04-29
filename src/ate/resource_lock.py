"""
File-based device lock to prevent two tests from grabbing the same camera
at once. Uses fcntl.flock — kernel-managed locks that auto-release when the
holding process exits, so a crashed test doesn't leave a stale lock.
"""

import fcntl
import time
from pathlib import Path


class DeviceLock:
    """Context manager that holds an exclusive lock for /dev/video*."""

    def __init__(self, device, timeout_s=60):
        # /dev/video0 -> /tmp/ate-camera-dev_video0.lock
        safe_name = device.replace("/", "_").lstrip("_")
        self.lock_path = Path(f"/tmp/ate-camera-{safe_name}.lock")
        self.timeout_s = timeout_s
        self._lock_file = None

    def __enter__(self):
        self._lock_file = open(self.lock_path, "w")
        deadline = time.time() + self.timeout_s
        while True:
            try:
                fcntl.flock(self._lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except BlockingIOError:
                if time.time() > deadline:
                    self._lock_file.close()
                    self._lock_file = None
                    raise RuntimeError(
                        f"Could not acquire lock {self.lock_path} within "
                        f"{self.timeout_s}s — device held by another process"
                    )
                time.sleep(0.1)

    def __exit__(self, *exc):
        if self._lock_file:
            fcntl.flock(self._lock_file, fcntl.LOCK_UN)
            self._lock_file.close()
            self._lock_file = None
