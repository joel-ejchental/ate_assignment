"""
Sample SOM / host CPU temperature in a background thread. CLI:

    python -m ate.thermal                  # print current max temp
    python -m ate.thermal --watch 60       # sample for 60 seconds, print peak
"""

import argparse
import logging
import threading
import time
from pathlib import Path


log = logging.getLogger(__name__)


def read_max_temp():
    """Return highest temp (°C) across thermal zones, or None."""
    zone_paths = sorted(Path("/sys/class/thermal").glob("thermal_zone*/temp"))
    temps = []
    for zone in zone_paths:
        try:
            temps.append(int(zone.read_text().strip()) / 1000.0)
        except Exception:
            continue
    return max(temps) if temps else None


class Thermal:
    """Background sampler. Use as a context manager."""

    def __init__(self, interval_s=1.0):
        self.interval_s = interval_s
        self.samples = []   # (epoch, temp_celsius)
        self._stop = threading.Event()
        self._thread = None

    def __enter__(self):
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2.0)

    def _loop(self):
        start = time.time()
        while not self._stop.is_set():
            temp = read_max_temp()
            self.samples.append((time.time(), temp))
            # log every 10th sample so the user sees progress during long tests
            if temp is not None and len(self.samples) % 10 == 0:
                elapsed = int(time.time() - start)
                log.info(f"  thermal sample {len(self.samples)}: {temp:.1f}°C (elapsed {elapsed}s)")
            self._stop.wait(self.interval_s)

    def max_observed(self):
        valid_temps = [temp for _, temp in self.samples if temp is not None]
        return max(valid_temps) if valid_temps else None


def main():
    parser = argparse.ArgumentParser(description="Thermal sampler")
    parser.add_argument("--watch", type=int, default=None,
                        help="sample for N seconds, then print peak")
    parser.add_argument("--debug", action="store_true",
                        help="drop into an IPython shell after running (requires ipython)")
    args = parser.parse_args()

    if args.watch:
        with Thermal() as sampler:
            time.sleep(args.watch)
        peak = sampler.max_observed()
        print(f"max observed: {peak:.1f}°C ({len(sampler.samples)} samples)" if peak is not None
              else "no thermal zones readable")
    else:
        temp = read_max_temp()
        print(f"current max: {temp:.1f}°C" if temp is not None
              else "no thermal zones readable")

    if args.debug:
        from IPython import embed
        embed()


if __name__ == "__main__":
    main()
