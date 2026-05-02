"""
E5 — Verify camera controls actually change the captured output.

For each luminance-affecting control, capture at min and at max and confirm
the mean pixel value differs meaningfully. Catches drivers/ISPs where the
control round-trips through v4l2-ctl but doesn't reach the image pipeline.
"""

import pytest

from ate import validate


# Controls where min → max should produce a measurable mean-pixel difference.
LUMINANCE_CONTROLS = ["brightness", "gamma", "backlight_compensation"]
MIN_DELTA = 10   # min absolute mean-pixel change between extremes


@pytest.mark.parametrize("control", LUMINANCE_CONTROLS)
def test_control_changes_output(camera, logger, log_dir, control, smoke_capture_works):
    """Capture at control=min and control=max; assert the output differs."""
    if control not in camera.controls():
        pytest.skip(f"control {control!r} not exposed by this device")

    formats = camera.formats()
    if not formats:
        pytest.skip("no supported formats")
    fmt, w, h, fps = formats[0]
    camera.set_format(fmt, w, h, fps)

    out_dir = log_dir / "artifacts" / "control_effects"
    out_dir.mkdir(parents=True, exist_ok=True)

    means = {}
    for extreme in ("min", "max"):
        camera.set_control(control, extreme)
        actual = camera.get_control(control)
        out_path = out_dir / f"{control}_{extreme}.jpg"
        camera.capture_still(str(out_path), skip_frames=5)
        assert validate.is_valid_jpeg(str(out_path)), (
            f"{control}={extreme}: invalid JPEG"
        )
        means[extreme] = validate.get_mean_pixel(str(out_path))
        logger.event("control_capture", control=control, extreme=extreme,
                     value=actual, mean_pixel=means[extreme])

    delta = abs(means["max"] - means["min"])
    logger.event("control_effect", control=control,
                 mean_min=means["min"], mean_max=means["max"], delta=delta)

    assert delta >= MIN_DELTA, (
        f"{control}: mean pixel barely changed between min ({means['min']:.1f}) "
        f"and max ({means['max']:.1f}); delta={delta:.1f} < {MIN_DELTA} — "
        f"control may not actually reach the image pipeline"
    )
