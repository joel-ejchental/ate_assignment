"""
Row 1 (continuous video) and Row 2 (still image) capture tests.
"""

import pytest

from ate import validate


def _pick_video_profile(camera, candidates):
    """Return the first (format, width, height, fps) profile from `candidates`
    that the camera actually supports, or None."""
    supported = set(camera.capabilities()["formats"])
    for profile in candidates:
        target = (profile["format"], profile["width"], profile["height"], float(profile["fps"]))
        if target in supported:
            return profile
    return None


def _pick_still_profile(camera, candidates):
    """Return the first still profile (format, w, h, fps_to_use) that the
    camera supports, or None."""
    supported = camera.capabilities()["formats"]
    for profile in candidates:
        for f, w, h, fps in supported:
            if (f, w, h) == (profile["format"], profile["width"], profile["height"]):
                return {"format": f, "width": w, "height": h, "fps": fps}
    return None


def test_continuous_video(camera, logger, log_dir, test_profiles):
    """Row 1 — Record video, validate dimensions and frame count."""
    config = test_profiles["continuous_video"]
    profile = _pick_video_profile(camera, config["profiles"])
    if profile is None:
        pytest.skip("no profile from test_profiles.yaml is supported by this device")

    duration = config["duration_seconds"]
    out_path = log_dir / "artifacts" / f"video_{profile['width']}x{profile['height']}.avi"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    camera.set_format(profile["format"], profile["width"], profile["height"], profile["fps"])
    logger.event("capture_start", profile=profile, duration_seconds=duration)
    camera.capture_video(duration, str(out_path))
    logger.event("capture_end", file=str(out_path))

    video_info = validate.extract_video_metadata(str(out_path))
    if not video_info.get("valid"):
        pytest.skip(f"ffprobe unavailable or video unreadable: {video_info.get('reason')}")

    assert video_info["width"] == profile["width"], (
        f"expected width {profile['width']}, got {video_info['width']}"
    )
    assert video_info["height"] == profile["height"], (
        f"expected height {profile['height']}, got {video_info['height']}"
    )

    expected_frames = profile["fps"] * duration
    if "nb_frames" in video_info:
        actual = video_info["nb_frames"]
        tolerance = 10
        assert abs(actual - expected_frames) <= tolerance, (
            f"frame count {actual} outside ±{tolerance} of expected {expected_frames}"
        )


@pytest.mark.parametrize("profile_index", [0, 1])
def test_still_capture(camera, logger, log_dir, test_profiles, profile_index):
    """Row 2 — Capture a still at multiple resolutions; validate dimensions."""
    candidates = test_profiles["still_image"]["profiles"]
    if profile_index >= len(candidates):
        pytest.skip(f"only {len(candidates)} still profiles defined")

    profile = _pick_still_profile(camera, [candidates[profile_index]])
    if profile is None:
        pytest.skip(f"profile {candidates[profile_index]} not supported by device")

    out_path = log_dir / "artifacts" / f"still_{profile['width']}x{profile['height']}.jpg"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    camera.set_format(profile["format"], profile["width"], profile["height"], profile["fps"])
    skip_frames = test_profiles["still_image"]["skip_frames"]
    logger.event("capture_start", profile=profile)
    camera.capture_still(str(out_path), skip_frames=skip_frames)
    logger.event("capture_end", file=str(out_path))

    assert validate.is_valid_jpeg(str(out_path)), "captured file is not a valid JPEG"
    dimensions = validate.get_dimensions(str(out_path))
    assert dimensions == (profile["width"], profile["height"]), (
        f"expected {(profile['width'], profile['height'])}, got {dimensions}"
    )
    mean = validate.get_mean_pixel(str(out_path))
    assert mean is not None and mean > 5, f"image looks blank (mean pixel {mean})"
