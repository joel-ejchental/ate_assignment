"""
E6 — Rapid RGB ↔ IR alternation.

Open RGB → capture → close, then open IR → capture → close, repeated N
times. Verifies no file-descriptor leaks and that both cameras stay
functional after rapid switching.
"""

import os

import pytest

from ate.camera import Camera
from ate.resource_lock import DeviceLock
from ate import validate


CYCLES = 5   # keep small so the test doesn't take forever


def _open_fd_count():
    """How many file descriptors are currently open by this process."""
    return len(os.listdir(f"/proc/{os.getpid()}/fd"))


def test_rapid_rgb_ir_alternation(camera_path, ir_camera_path, logger, log_dir):
    """Alternately open and close RGB and IR cameras a few times in a row."""
    if ir_camera_path is None:
        pytest.skip("no IR sensor — alternation needs both RGB and IR")

    fd_before = _open_fd_count()
    logger.event("fd_count", phase="before", count=fd_before)

    out_dir = log_dir / "artifacts" / "alternation"
    out_dir.mkdir(parents=True, exist_ok=True)

    for cycle in range(CYCLES):
        for label, path in [("rgb", camera_path), ("ir", ir_camera_path)]:
            with DeviceLock(path):
                camera = Camera(path)
                formats = camera.capabilities()["formats"]
                if not formats:
                    pytest.skip(f"{label} reports no formats")
                fmt, w, h, fps = formats[0]
                camera.set_format(fmt, w, h, fps)
                out_path = out_dir / f"cycle{cycle}_{label}.jpg"
                camera.capture_still(str(out_path), skip_frames=2)
                assert validate.is_valid_jpeg(str(out_path)), (
                    f"cycle {cycle} {label}: invalid JPEG produced"
                )
        logger.event("alternation_cycle", cycle=cycle)

    fd_after = _open_fd_count()
    logger.event("fd_count", phase="after", count=fd_after)

    leak = fd_after - fd_before
    assert leak <= 2, (
        f"file-descriptor leak: had {fd_before} before, {fd_after} after "
        f"({leak} leaked)"
    )


def test_rapid_format_switching(camera, log_dir, logger):
    """Switch through several supported formats on one device, capture
    a frame on each, verify all succeed."""
    formats = camera.capabilities()["formats"]
    seen = []
    for f, w, h, fps in formats:
        if (f, w, h) in {(s[0], s[1], s[2]) for s in seen}:
            continue
        seen.append((f, w, h, fps))
        if len(seen) >= 4:
            break
    if len(seen) < 2:
        pytest.skip("need at least 2 distinct (format, resolution) profiles")

    out_dir = log_dir / "artifacts" / "format_switch"
    out_dir.mkdir(parents=True, exist_ok=True)

    for i, (fmt, w, h, fps) in enumerate(seen):
        camera.set_format(fmt, w, h, fps)
        out_path = out_dir / f"switch{i}_{fmt}_{w}x{h}.jpg"
        camera.capture_still(str(out_path), skip_frames=2)
        assert validate.is_valid_jpeg(str(out_path)), (
            f"switch {i}: {fmt} {w}x{h} produced invalid JPEG"
        )
        logger.event("format_switch", index=i, format=fmt, width=w, height=h)
