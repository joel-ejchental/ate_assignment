"""
N8 — Requesting a color format on the IR sensor.

Conditional: only runs if an IR sensor is detected.
"""

import pytest


def test_color_format_on_ir(ir_camera):
    """N8 — Asking the IR sensor for an RGB format should fail.

    The IR sensor only reports grayscale formats; requesting MJPG or YUYV
    must be rejected by the Camera class (pre-flight validation).
    """
    with pytest.raises(RuntimeError) as exc:
        # 640x480 MJPG @ 30fps — would be valid for RGB camera, not for IR
        ir_camera.set_format("MJPG", 640, 480, 30)
    assert "unsupported" in str(exc.value).lower() or "mjpg" in str(exc.value).lower()
