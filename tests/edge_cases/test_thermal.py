"""
E2 — Max fps sustained vs SOM temperature.

Run a sustained high-framerate capture while sampling the host's thermal
zones. Verify the SOM doesn't exceed the configured threshold.
"""

import pytest

from ate.thermal import Thermal
from ate import validate


def test_sustained_capture_thermal(camera, logger, log_dir, test_profiles):
    """Capture at max fps for `duration_minutes`, sample SOM temp, verify
    it stays below the threshold."""
    config = test_profiles["sustained_stress"]
    duration_seconds = config["duration_seconds"]
    threshold = config["thermal_threshold_celsius"]

    # Pick the largest profile that has the highest fps
    formats = camera.capabilities()["formats"]
    if not formats:
        pytest.skip("no supported formats")
    # Sort by fps desc, then by pixel count desc
    formats_sorted = sorted(formats, key=lambda c: (-c[3], -(c[1] * c[2])))
    fmt, w, h, fps = formats_sorted[0]
    camera.set_format(fmt, w, h, fps)

    out_path = log_dir / "artifacts" / f"sustained_{w}x{h}_{int(fps)}fps.avi"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    logger.event("capture_start", profile={"format": fmt, "width": w, "height": h,
                 "fps": fps}, duration_seconds=duration_seconds)

    with Thermal(interval_s=1.0) as sampler:
        camera.capture_video(duration_seconds, str(out_path))

    peak_temp = sampler.max_observed()
    logger.event("thermal_summary", samples=len(sampler.samples), peak=peak_temp,
                 threshold=threshold)

    if peak_temp is None:
        pytest.skip("no thermal zones readable on this host")

    # Validate the video came out OK (basic sanity)
    video_info = validate.extract_video_metadata(str(out_path))
    if video_info.get("valid"):
        expected_frames = int(fps * duration_seconds)
        # Looser tolerance since long captures drift more
        if "nb_frames" in video_info:
            assert abs(video_info["nb_frames"] - expected_frames) <= 100, (
                f"frame count {video_info['nb_frames']} far from expected {expected_frames}"
            )

    assert peak_temp < threshold, (
        f"SOM temperature peaked at {peak_temp:.1f}°C, exceeding threshold "
        f"{threshold}°C — host is overheating under sustained capture"
    )
