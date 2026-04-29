"""
Row 0 — Device discovery & control.

These are the foundational tests. If any of them fail, the rest of the
suite is on shaky ground (controls can't be trusted, capabilities can't
be queried, etc.).
"""

import pytest

from ate.find_cameras import CameraFinder


# Controls that should round-trip cleanly on any UVC camera that exposes them.
# Pure pixel-shaping controls — no behavioral side effects.
CURATED_CONTROLS = ["brightness", "contrast", "saturation", "hue", "sharpness", "gamma"]


def test_camera_present():
    """Row 0a — At least one RGB camera is detected on the system."""
    cameras = CameraFinder().list_all()
    rgb = [cam for cam in cameras if cam["type"] == "rgb"]
    assert len(rgb) >= 1, f"no RGB cameras detected. all nodes: {cameras}"


def test_capabilities_valid(camera, logger):
    """Row 0b — Camera reports at least one supported format and one control."""
    capabilities = camera.capabilities()
    logger.event("capability_query", num_formats=len(capabilities["formats"]),
                 num_controls=len(capabilities["controls"]))
    assert len(capabilities["formats"]) >= 1, f"no supported formats reported"
    assert len(capabilities["controls"]) >= 1, f"no controls reported"


@pytest.mark.parametrize("control_name", CURATED_CONTROLS)
def test_driver_applies_controls(camera, logger, control_name):
    """Row 0c — Setting a control then reading it back returns the same value.

    Catches drivers that silently clamp or fail to apply control changes.
    """
    capabilities = camera.capabilities()
    if control_name not in capabilities["controls"]:
        pytest.skip(f"{control_name!r} not exposed by this device")

    control_info = capabilities["controls"][control_name]
    if control_info.get("type") != "int" or "min" not in control_info or "max" not in control_info:
        pytest.skip(f"{control_name!r} doesn't have an int range")

    original_value = camera.get_control(control_name)

    # Pick a target value different from the current one, but within range
    target = original_value + 1 if original_value < control_info["max"] else original_value - 1
    target = max(control_info["min"], min(control_info["max"], target))
    if target == original_value:
        pytest.skip(f"{control_name!r} range too narrow to nudge from {original_value}")

    logger.event("control_set", control=control_name, value=target)
    camera.set_control(control_name, target)
    read_back = camera.get_control(control_name)
    logger.event("control_get", control=control_name, value=read_back)

    # Restore original_value before asserting (so test failures don't taint other tests)
    camera.set_control(control_name, original_value)

    assert read_back == target, (
        f"{control_name!r}: set {target}, read back {read_back} (driver may be "
        f"silently clamping or no-oping)"
    )
