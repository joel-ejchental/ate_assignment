"""
fswebcam wrapper for still capture. CLI:

    python -m ate.fswebcam --device /dev/video0 -r 1280x720 -o out.jpg
"""

import argparse
import logging
import subprocess
from pathlib import Path


log = logging.getLogger(__name__)


class Fswebcam:
    def __init__(self, device):
        self.device = device

    def capture(self, width, height, output_path, skip_frames=5):
        output_path = str(output_path)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        cmd = [
            "fswebcam",
            "-d", self.device,
            "-r", f"{width}x{height}",
            "--skip", str(skip_frames),
            "--no-banner",
            output_path,
        ]
        log.info(f"capturing still: {self.device} {width}x{height} -> {output_path}")
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"fswebcam timed out capturing from {self.device}")
        if result.returncode != 0:
            raise RuntimeError(f"fswebcam failed: {result.stderr.strip()}")
        if not Path(output_path).exists():
            raise RuntimeError(f"fswebcam succeeded but {output_path} was not created")


def main():
    parser = argparse.ArgumentParser(description="fswebcam wrapper")
    parser.add_argument("-d", "--device", default="/dev/video0")
    parser.add_argument("-r", "--resolution", default="1280x720")
    parser.add_argument("-o", "--output", default="/tmp/fswebcam_out.jpg")
    parser.add_argument("--skip", type=int, default=5)
    parser.add_argument("--debug", action="store_true",
                        help="drop into an IPython shell after running (requires ipython)")
    args = parser.parse_args()

    w, h = map(int, args.resolution.split("x"))
    fswebcam = Fswebcam(device=args.device)
    fswebcam.capture(w, h, args.output, skip_frames=args.skip)
    print(args.output)

    if args.debug:
        from IPython import embed
        embed()


if __name__ == "__main__":
    main()
