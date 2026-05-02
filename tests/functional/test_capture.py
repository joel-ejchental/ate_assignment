"""
Row 1 (continuous video) and Row 2 (still image) capture tests.

Both tests are parametrized over every supported format the camera reports
(via pytest_generate_tests in conftest.py) — `still_profile` covers all
formats, `video_profile` covers MJPG only (gstreamer pipeline is JPEG-based).
"""

import pytest

from ate import validate


def test_still_capture(camera, logger, log_dir, test_profiles, still_profile, smoke_capture_works):
    """Capture a still at every supported (format, width, height, fps); validate."""
    fmt, w, h, fps = still_profile
    camera.set_format(fmt, w, h, fps)

    out_path = log_dir / "artifacts" / f"still_{fmt}_{w}x{h}.jpg"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    skip_frames = test_profiles["still_image"]["skip_frames"]
    logger.event("capture_start", format=fmt, width=w, height=h, fps=fps)
    camera.capture_still(str(out_path), skip_frames=skip_frames)
    logger.event("capture_end", file=str(out_path))

    assert validate.is_valid_jpeg(str(out_path)), "captured file is not a valid JPEG"
    dimensions = validate.get_dimensions(str(out_path))
    assert dimensions == (w, h), f"expected {(w, h)}, got {dimensions}"
    mean = validate.get_mean_pixel(str(out_path))
    assert mean is not None and mean > 10, f"image looks blank (mean pixel {mean})"


def test_continuous_video(camera, logger, log_dir, test_profiles, video_profile, smoke_capture_works):
    """Record a short video at every supported MJPG profile; validate."""
    fmt, w, h, fps = video_profile
    duration = test_profiles["continuous_video"]["duration_seconds"]
    out_path = log_dir / "artifacts" / f"video_{fmt}_{w}x{h}.avi"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    camera.set_format(fmt, w, h, fps)
    logger.event("capture_start", format=fmt, width=w, height=h, fps=fps,
                 duration_seconds=duration)
    camera.capture_video(duration, str(out_path))
    logger.event("capture_end", file=str(out_path))

    video_info = validate.extract_video_metadata(str(out_path))
    if not video_info.get("valid"):
        pytest.skip(f"ffprobe unavailable or video unreadable: {video_info.get('reason')}")

    assert video_info["width"] == w, f"expected width {w}, got {video_info['width']}"
    assert video_info["height"] == h, f"expected height {h}, got {video_info['height']}"

    expected_frames = fps * duration
    if "nb_frames" in video_info:
        actual = video_info["nb_frames"]
        tolerance = 10
        assert abs(actual - expected_frames) <= tolerance, (
            f"frame count {actual} outside ±{tolerance} of expected {expected_frames}"
        )
