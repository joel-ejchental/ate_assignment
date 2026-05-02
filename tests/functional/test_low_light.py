"""
Row 3 — Low-light / surveillance.

Operator-assisted: dim the room or partially cover the lens. Then verify
the camera still produces a non-blank frame at extreme brightness/gain
settings.
"""

import pytest

from ate import operator
from ate import validate


def test_low_light_capture(camera, logger, log_dir, test_profiles, smoke_capture_works):
    """Set brightness=min, gain=max, capture, verify frame is not all-black."""
    with operator.physical_setup(
        "Dim the room lighting OR partially cover the lens with a thin cloth. "
        "Do not fully block the lens — that's a different test.",
        "Restore normal lighting and uncover the lens.",
    ):
        config = test_profiles["low_light"]
        formats = camera.formats()
        controls = camera.controls()
        if not formats:
            pytest.skip("no supported formats")

        # Pick the smallest profile (faster captures, less noise sensitivity)
        fmt, w, h, fps = min(formats, key=lambda c: c[1] * c[2])
        camera.set_format(fmt, w, h, fps)

        # Set brightness and gain to extremes
        if "brightness" in controls:
            camera.set_control("brightness", config["brightness"])
            logger.event("control_set", control="brightness",
                         value=camera.get_control("brightness"))
        if "gain" in controls:
            camera.set_control("gain", config["gain"])
            logger.event("control_set", control="gain",
                         value=camera.get_control("gain"))

        out_path = log_dir / "artifacts" / "low_light.jpg"
        out_path.parent.mkdir(parents=True, exist_ok=True)

        logger.event("capture_start", profile={"format": fmt, "width": w, "height": h})
        camera.capture_still(str(out_path), skip_frames=10) ##takes longer to stabalize the image
        logger.event("capture_end", file=str(out_path))

        assert validate.is_valid_jpeg(str(out_path)), "low-light capture is not a valid JPEG"
        dimensions = validate.get_dimensions(str(out_path))
        assert dimensions == (w, h), f"expected {(w, h)}, got {dimensions}"

        mean = validate.get_mean_pixel(str(out_path))
        logger.event("validation_run", mean_pixel=mean)
        assert mean is not None and mean > 10, (
            f"low-light capture is fully blank (mean pixel {mean}) — camera failed "
            f"to produce any signal at extreme brightness/gain"
        )
