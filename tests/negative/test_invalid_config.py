"""
N1–N4 — Invalid configuration (resolution, fps, pixel format, control range).

Each test asks the Camera to do something the device can't, and verifies
the call raises a clear RuntimeError.
"""

import pytest


def test_unsupported_resolution(camera):
    """N1 — set_format with an absurd resolution should raise."""
    with pytest.raises(RuntimeError) as exc:
        camera.set_format("MJPG", 9999, 9999, 30)
    assert "unsupported" in str(exc.value).lower() or "9999" in str(exc.value)


def test_unsupported_fps(camera):
    """N2 — supported (w, h, fmt) but at an absurd fps should raise."""
    # Pick any supported format/resolution
    fmt, w, h, _ = camera.capabilities()["formats"][0]
    with pytest.raises(RuntimeError) as exc:
        camera.set_format(fmt, w, h, 9999)   # 9999 fps — definitely not supported
    assert "unsupported" in str(exc.value).lower() or "9999" in str(exc.value)


def test_unsupported_pixel_format(camera):
    """N3 — a made-up pixel format should raise."""
    _, w, h, fps = camera.capabilities()["formats"][0]
    with pytest.raises(RuntimeError) as exc:
        camera.set_format("ZZZZ", w, h, fps)
    assert "unsupported" in str(exc.value).lower() or "ZZZZ" in str(exc.value)


def test_control_value_out_of_range(camera):
    """N4 — set_control with a value above max should raise."""
    capabilities = camera.capabilities()
    if "brightness" not in capabilities["controls"]:
        pytest.skip("brightness control not available")
    control_info = capabilities["controls"]["brightness"]
    if "max" not in control_info:
        pytest.skip("brightness has no reported max")

    bad_value = control_info["max"] + 1000
    with pytest.raises(RuntimeError) as exc:
        camera.set_control("brightness", bad_value)
    assert "range" in str(exc.value).lower() or str(bad_value) in str(exc.value)
