"""
Validators for captured images and videos. Plain functions — pass a file
path, get back True/False or numerical metrics. CLI:

    python -m ate.validate /tmp/out.jpg
    python -m ate.validate /tmp/out.avi
"""

import argparse
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image


def is_valid_jpeg(path):
    try:
        with Image.open(path) as img:
            img.verify()
        return True
    except Exception:
        return False


def get_dimensions(path):
    try:
        with Image.open(path) as img:
            return img.size
    except Exception:
        return None


def get_mean_pixel(path):
    """Mean pixel intensity (0-255 scale). Useful for catching all-black captures."""
    try:
        with Image.open(path) as img:
            return float(np.array(img.convert("L")).mean()) #every pixel becomes a number between 0 and 255, greyscale image, just brightness
    except Exception:
        return None


def is_grayscale(path):
    """True if single-channel, or all RGB channels are equal (fswebcam may
    save grayscale as 3-channel JPEG with R=G=B)."""
    try:
        with Image.open(path) as img:
            if img.mode == "L":
                return True
            image_array = np.array(img.convert("RGB"))
            return (np.array_equal(image_array[..., 0], image_array[..., 1])
                    and np.array_equal(image_array[..., 1], image_array[..., 2])) #checking if all the red, green, and blue values are the same
    except Exception:
        return False


def extract_video_metadata(path):
    """Return {valid, width, height, nb_frames, duration} via ffprobe.
    Returns {valid: False, reason: ...} on any failure."""
    if not Path(path).exists():
        return {"valid": False, "reason": "file not found"}
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height,nb_frames,duration",
             "-of", "default=noprint_wrappers=1:nokey=0",
             str(path)],
            capture_output=True, text=True, timeout=10,
        )
    except FileNotFoundError:
        return {"valid": False, "reason": "ffprobe not installed"}
    except subprocess.TimeoutExpired:
        return {"valid": False, "reason": "ffprobe timed out"}

    if result.returncode != 0:
        return {"valid": False, "reason": result.stderr.strip()}

    video_info = {"valid": True}
    for line in result.stdout.splitlines():
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        try:
            v = float(v) if "." in v else int(v)
        except ValueError:
            pass
        video_info[k.strip()] = v
    return video_info


def main():
    parser = argparse.ArgumentParser(description="Image / video validators")
    parser.add_argument("path")
    parser.add_argument("--debug", action="store_true",
                        help="drop into an IPython shell after running (requires ipython)")
    args = parser.parse_args()

    path = args.path
    print(f"file:        {path}")
    print(f"valid_jpeg:  {is_valid_jpeg(path)}")
    print(f"dimensions:  {get_dimensions(path)}")
    print(f"mean_pixel:  {get_mean_pixel(path)}")
    print(f"grayscale:   {is_grayscale(path)}")
    if path.endswith((".mp4", ".avi", ".mkv")):
        print(f"video:       {extract_video_metadata(path)}")

    if args.debug:
        from IPython import embed
        embed()


if __name__ == "__main__":
    main()
