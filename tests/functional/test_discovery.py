"""
Row 0 — Device discovery & control.

These are the foundational tests. If any of them fail, the rest of the
suite is on shaky ground (controls can't be trusted, capabilities can't
be queried, etc.).
"""

import pytest

from ate.find_cameras import CameraFinder


def test_camera_present():
    """Row 0a — At least one RGB camera is detected on the system."""
    cameras = CameraFinder().list_all()
    rgb = [cam for cam in cameras if cam["type"] == "rgb"]
    assert len(rgb) >= 1, f"no RGB cameras detected. all nodes: {cameras}"


def test_capabilities_valid(camera, logger):
    """Row 0b — Camera reports at least one supported format and one control."""
    formats = camera.formats()
    controls = camera.controls()
    logger.event("capability_query", num_formats=len(formats),
                 num_controls=len(controls))
    assert len(formats) >= 1, f"no supported formats reported"
    assert len(controls) >= 1, f"no controls reported"


def _pick_target(info, original):
    """Pick a value different from `original` for round-tripping. None if can't."""
    ctrl_type = info.get("type")

    if ctrl_type == "int":
        if "min" not in info or "max" not in info:
            return None
        target = original + 1 if original < info["max"] else original - 1
        target = max(info["min"], min(info["max"], target))
        return target if target != original else None

    if ctrl_type == "menu":
        # Use real menu options (handles gaps); fall back to min..max
        for opt in info.get("options", []):
            if opt != original:
                return opt
        if "min" not in info or "max" not in info:
            return None
        target = original + 1 if original < info["max"] else original - 1
        target = max(info["min"], min(info["max"], target))
        return target if target != original else None

    if ctrl_type == "bool":
        return 1 - original   # 0 ↔ 1

    if ctrl_type == "bitmask":
        mask_max = info.get("max")
        if not mask_max:
            return None
        lowest_bit = mask_max & -mask_max   # flip the lowest writable bit
        return original ^ lowest_bit

    return None


def test_driver_applies_controls(camera, logger):
    """Row 0c — Setting each writable control and reading it back returns the same value.

    Covers int, bool, menu, and bitmask. Catches drivers that silently clamp
    or fail to apply control changes.
    """
    failures = []
    checked = 0
    rejected = 0
    skipped = 0
    total = 0
    for name, info in camera.controls().items():
        total += 1
        ctrl_type = info.get("type")
        if ctrl_type not in {"int", "bool", "menu", "bitmask"}:
            logger.event("control_skipped", control=name, reason=f"unsupported_type:{ctrl_type}")
            skipped += 1
            continue
        flags = str(info.get("flags", ""))
        if "read-only" in flags:
            logger.event("control_skipped", control=name, reason="read-only")
            skipped += 1
            continue
        if "inactive" in flags:
            logger.event("control_skipped", control=name, reason="inactive")
            skipped += 1
            continue

        original = camera.get_control(name)
        target = _pick_target(info, original)
        if target is None:
            logger.event("control_skipped", control=name, reason="range_too_narrow")
            skipped += 1
            continue

        try:
            camera.set_control(name, target)
            read_back = camera.get_control(name)
            camera.set_control(name, original)
        except RuntimeError as e:
            logger.event("control_rejected", control=name, type=ctrl_type,
                         set=target, error=str(e))
            rejected += 1
            continue

        checked += 1
        logger.event("control_round_trip", control=name, type=ctrl_type,
                     set=target, got=read_back)
        if read_back != target:
            failures.append(f"{name} ({ctrl_type}): set {target}, read back {read_back}")

    logger.event("controls_summary", total=total, checked=checked,
                 rejected=rejected, skipped=skipped, failures=len(failures))
    assert not failures, "controls failed round-trip:\n  " + "\n  ".join(failures)


def test_all_controls_readable(camera, logger):
    """Row 0e — Every reported control should be readable.

    Catches drivers that advertise a control but error when you try to read it.
    """
    failures = []
    for name, info in camera.controls().items():
        if info.get("type") not in {"int", "bool", "menu", "bitmask"}:
            continue
        try:
            camera.get_control(name)
        except RuntimeError as e:
            failures.append(f"{name}: {e}")
    logger.event("controls_readable_summary", failures=len(failures))
    assert not failures, "controls failed read:\n  " + "\n  ".join(failures)


def test_driver_applies_format(camera, logger, still_profile):
    """Row 0d — For every supported format, set it and read it back.

    Catches drivers that silently substitute a different format/resolution/fps.
    Restores the original format on the way out so each parametrized iteration
    starts from a known state.
    """
    target = still_profile
    original = camera.get_format()
    try:
        camera.set_format(*target)
        read_back = camera.get_format()
        logger.event("format_round_trip", set=list(target), got=list(read_back))
        assert read_back == target, (
            f"set {target}, read back {read_back} (driver may be silently substituting)"
        )
    finally:
        if all(v is not None for v in original):
            camera.set_format(*original)
