"""
Row 5 — IR / biometric.

Skipped on cameras that don't expose a separate IR sensor. On hardware
that has one (e.g. Windows Hello laptops), captures a grayscale frame
at every supported IR profile.
"""

from ate import validate


def test_ir_capture(ir_camera, logger, log_dir, ir_profile, smoke_capture_works):
    """Capture a grayscale frame at every supported IR profile."""
    fmt, w, h, fps = ir_profile
    ir_camera.set_format(fmt, w, h, fps)

    out_path = log_dir / "artifacts" / f"ir_{fmt}_{w}x{h}.jpg"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    logger.event("capture_start", format=fmt, width=w, height=h, fps=fps)
    ir_camera.capture_still(str(out_path), skip_frames=5)
    logger.event("capture_end", file=str(out_path))

    assert validate.is_valid_jpeg(str(out_path)), "IR capture is not a valid JPEG"
    dimensions = validate.get_dimensions(str(out_path))
    assert dimensions == (w, h), f"expected {(w, h)}, got {dimensions}"

    assert validate.is_grayscale(str(out_path)), (
        "IR capture should be grayscale (single channel or R=G=B)"
    )

    mean = validate.get_mean_pixel(str(out_path))
    assert mean is not None and mean > 10, f"IR frame is blank (mean pixel {mean})"
