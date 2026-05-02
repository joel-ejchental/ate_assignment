"""
E7 — Capture-latency consistency under burst load at max resolution.

Burst N stills back-to-back at the largest supported resolution and check
two things:
  1. No single capture took more than 2× the median (catches gross spikes).
  2. The second-half median isn't significantly slower than the first-half
     median (catches gradual degradation — throttling, leaks, thermal drift).
"""

import time

import pytest


SAMPLES = 20
WARMUP_CAPTURES = 2
SPIKE_RATIO = 2.0    # any capture > 2× median fails
DRIFT_RATIO = 1.5    # second-half median > 1.5× first-half median fails


def _median(values):
    s = sorted(values)
    return s[len(s) // 2]


def test_capture_latency_consistency(camera, logger, log_dir, smoke_capture_works):
    """Burst stills at max resolution; flag spikes and gradual degradation."""
    formats = camera.formats()
    if not formats:
        pytest.skip("no supported formats")

    fmt, w, h, fps = max(formats, key=lambda c: c[1] * c[2])    # largest
    camera.set_format(fmt, w, h, fps)

    out_dir = log_dir / "artifacts" / "latency"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Warmup — first capture is always slower (process spawn, sensor init)
    for i in range(WARMUP_CAPTURES):
        camera.capture_still(str(out_dir / f"warmup_{i}.jpg"), skip_frames=2)

    times = []
    for i in range(SAMPLES):
        start = time.monotonic()
        camera.capture_still(str(out_dir / f"sample_{i}.jpg"), skip_frames=2)
        times.append(time.monotonic() - start)

    median = _median(times)
    max_t = max(times)
    half = len(times) // 2
    first_half_median = _median(times[:half])
    second_half_median = _median(times[half:])
    drift = second_half_median / first_half_median if first_half_median > 0 else 1.0
    spike = max_t / median if median > 0 else 1.0

    logger.event("latency_summary",
                 resolution=f"{w}x{h}",
                 samples=len(times),
                 median=round(median, 3),
                 max=round(max_t, 3),
                 first_half_median=round(first_half_median, 3),
                 second_half_median=round(second_half_median, 3),
                 spike_ratio=round(spike, 2),
                 drift_ratio=round(drift, 2))

    failures = []
    if spike > SPIKE_RATIO:
        failures.append(
            f"single-capture spike: max={max_t:.2f}s is {spike:.1f}× median {median:.2f}s "
            f"(threshold {SPIKE_RATIO}×)"
        )
    if drift > DRIFT_RATIO:
        failures.append(
            f"latency drift: second-half median {second_half_median:.2f}s is "
            f"{drift:.1f}× first-half median {first_half_median:.2f}s "
            f"(threshold {DRIFT_RATIO}×) — capture latency is degrading over time"
        )

    assert not failures, "; ".join(failures)
