"""
N5 — non-existent device.
N6 — device busy (we hold it from a parallel subprocess and try to use it).
"""

import subprocess
import time
from pathlib import Path

import pytest

from ate.camera import Camera


def test_non_existent_device():
    """N5 — Opening a device that doesn't exist should raise FileNotFoundError."""
    with pytest.raises(FileNotFoundError) as exc:
        Camera("/dev/video999")
    assert "/dev/video999" in str(exc.value)


def test_device_busy(camera_path):
    """N6 — If another process is holding the device, our capture should fail."""
    out_path = "/tmp/should_not_exist.jpg"
    # Spawn a background gst-launch that holds the device for a while
    holder = subprocess.Popen(
        [
            "gst-launch-1.0",
            "v4l2src", f"device={camera_path}", "num-buffers=300",
            "!", "fakesink",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        # Give gst-launch a moment to actually open the device
        time.sleep(1.0)

        # Try to use the device while it's held — should fail
        camera = Camera(camera_path)
        with pytest.raises(RuntimeError):
            # capture_still calls fswebcam, which fails when the device is busy
            camera.capture_still(out_path)
    finally:
        holder.terminate()
        try:
            holder.wait(timeout=5)
        except subprocess.TimeoutExpired:
            holder.kill()
        Path(out_path).unlink(missing_ok=True)
