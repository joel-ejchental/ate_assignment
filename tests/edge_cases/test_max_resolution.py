"""
E3 — Capture a still at the device's largest supported resolution.

Big resolutions exercise different code paths in the driver and v4l2
buffers — exposes bugs that don't appear at 640x480.
"""

import pytest

from ate import validate


def test_capture_at_max_resolution(camera, logger, log_dir):
    """Capture at the largest supported (format, width, height) combo."""
    formats = camera.capabilities()["formats"]
    if not formats:
        pytest.skip("no supported formats")

    # Largest = highest pixel count (width * height)
    fmt, w, h, fps = max(formats, key=lambda c: c[1] * c[2])
    logger.event("format_set", format=fmt, width=w, height=h, fps=fps)
    camera.set_format(fmt, w, h, fps)

    out_path = log_dir / "artifacts" / f"max_res_{w}x{h}.jpg"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    camera.capture_still(str(out_path), skip_frames=5)
    logger.event("capture_end", file=str(out_path))

    assert validate.is_valid_jpeg(str(out_path)), "max-res capture is not a valid JPEG"
    dimensions = validate.get_dimensions(str(out_path))
    assert dimensions == (w, h), f"expected {(w, h)}, got {dimensions}"
