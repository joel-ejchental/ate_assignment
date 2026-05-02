"""
Interactive debug shell. Imports the moving parts and drops into IPython
with a ready-to-use Camera. Run:

    python -m ate.debug
"""

import time
from pathlib import Path

from ate.camera import Camera
from ate.find_cameras import CameraFinder
from ate.thermal import Thermal, read_max_temp
from ate import validate


def inspect(path):
    """Run all validators against a captured file and print the results."""
    print(f"valid:  {validate.is_valid_jpeg(path)}")
    print(f"dims:   {validate.get_dimensions(path)}")
    print(f"mean:   {validate.get_mean_pixel(path):.1f}")
    print(f"gray:   {validate.is_grayscale(path)}")


def capture_with_thermal(camera, duration_seconds, output, mode="video"):
    """Capture with thermal monitoring. Prints a summary."""
    if mode == "video":
        with Thermal() as t:
            camera.capture_video(duration_seconds, output)
        count = None
    elif mode == "burst":
        start = time.time()
        count = 0
        with Thermal() as t:
            while time.time() - start < duration_seconds:
                camera.capture_still(f"{output}/burst_{count}.jpg", skip_frames=2)
                count += 1
    else:
        raise ValueError(f"mode must be 'video' or 'burst', got {mode!r}")

    peak = t.max_observed()
    temps = [temp for _, temp in t.samples if temp is not None]
    avg = sum(temps) / len(temps) if temps else None
    lo = min(temps) if temps else None

    print(f"mode:       {mode}")
    print(f"duration:   {duration_seconds}s")
    print(f"output:     {output}")
    if count is not None:
        print(f"captures:   {count} stills")
    print(f"samples:    {len(t.samples)} thermal readings")
    print(f"peak:       {peak:.1f}°C")
    print(f"min:        {lo:.1f}°C")
    print(f"avg:        {avg:.1f}°C")


def main():
    rgb_path = CameraFinder().find_first("rgb")
    ir_path = CameraFinder().find_first("ir")

    if rgb_path is None:
        print("No RGB camera found.")
    if ir_path is None:
        print("No IR camera found.")

    camera_rgb = Camera(rgb_path) if rgb_path else None
    camera_ir = Camera(ir_path) if ir_path else None

    from IPython import embed
    embed()


if __name__ == "__main__":
    main()
