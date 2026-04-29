"""
Row 5 — IR / biometric.

Skipped on cameras that don't expose a separate IR sensor. On hardware
that has one (e.g. Windows Hello laptops), captures a grayscale frame
from the IR node.
"""

import pytest

from ate import validate


def test_ir_capture(ir_camera, logger, log_dir, test_profiles):
    """Capture a grayscale frame from the IR sensor."""
    config = test_profiles["ir"]
    capabilities = ir_camera.capabilities()
    if not capabilities["formats"]:
        pytest.skip(f"IR node {ir_camera.device} reports no formats")

    # Pick the first profile our config wants AND the device supports
    chosen = None
    for profile in config["profiles"]:
        for f, w, h, fps in capabilities["formats"]:
            if (f, w, h) == (profile["format"], profile["width"], profile["height"]):
                chosen = (f, w, h, fps)
                break
        if chosen:
            break
    if chosen is None:
        # Fall back to whatever the IR node does support
        chosen = capabilities["formats"][0]

    fmt, w, h, fps = chosen
    ir_camera.set_format(fmt, w, h, fps)

    out_path = log_dir / "artifacts" / f"ir_{w}x{h}.jpg"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    logger.event("capture_start", profile={"format": fmt, "width": w, "height": h})
    ir_camera.capture_still(str(out_path), skip_frames=5)
    logger.event("capture_end", file=str(out_path))

    assert validate.is_valid_jpeg(str(out_path)), "IR capture is not a valid JPEG"
    dimensions = validate.get_dimensions(str(out_path))
    assert dimensions == (w, h), f"expected {(w, h)}, got {dimensions}"

    assert validate.is_grayscale(str(out_path)), (
        "IR capture should be grayscale (single channel or R=G=B)"
    )

    mean = validate.get_mean_pixel(str(out_path))
    assert mean is not None and mean > 5, f"IR frame is blank (mean pixel {mean})"
