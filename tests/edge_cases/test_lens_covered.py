"""
E4 — Lens covered → black-frame detection.

Operator-assisted: cover the lens completely. Capture a frame at default
settings. The test passes if the validator correctly detects the
all-black anomaly (mean pixel below threshold) — we're testing the
*detection logic*, not the camera.
"""

import pytest

from ate import operator
from ate import validate


# Threshold for "frame is all-black" — mean pixel below this counts as anomaly
BLACK_FRAME_MEAN_PIXEL = 5


def test_lens_covered_anomaly(camera, logger, log_dir, smoke_capture_works):
    """Cover the lens, capture, verify the validator flags it as all-black."""
    with operator.physical_setup(
        "Fully cover the camera lens with your hand or a piece of tape. "
        "Do not partially cover — fully block it.",
        "Uncover the lens — return the camera to normal.",
    ):
        # Use a small profile (fast capture)
        formats = camera.formats()
        if not formats:
            pytest.skip("no supported formats")
        fmt, w, h, fps = formats[0]   # any supported profile
        camera.set_format(fmt, w, h, fps)

        out_path = log_dir / "artifacts" / "lens_covered.jpg"
        out_path.parent.mkdir(parents=True, exist_ok=True)

        logger.event("capture_start", profile={"format": fmt, "width": w, "height": h})
        camera.capture_still(str(out_path), skip_frames=5)
        logger.event("capture_end", file=str(out_path))

        assert validate.is_valid_jpeg(str(out_path)), "capture failed"

        mean = validate.get_mean_pixel(str(out_path))
        logger.event("validation_run", mean_pixel=mean, threshold=BLACK_FRAME_MEAN_PIXEL)

        if mean is None:
            pytest.fail("could not compute mean pixel")

        if mean >= BLACK_FRAME_MEAN_PIXEL:
            logger.event("anomaly_detected", kind="lens_not_actually_covered",
                         mean_pixel=mean)
            pytest.fail(
                f"Mean pixel {mean:.1f} >= {BLACK_FRAME_MEAN_PIXEL} — lens may not "
                f"have been fully covered. Re-run with the lens fully blocked."
            )

        # Successful detection — the anomaly was correctly identified
        logger.event("anomaly_detected", kind="all_black_frame", mean_pixel=mean,
                     result="pass")
