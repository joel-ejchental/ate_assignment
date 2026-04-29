"""
gst-launch-1.0 wrapper for video capture (MJPG only). CLI:

    python -m ate.gstreamer --device /dev/video0 -r 1280x720 --fps 30 \\
        --duration 5 -o out.avi
"""

import argparse
import logging
import subprocess
from pathlib import Path


log = logging.getLogger(__name__)


class Gstreamer:
    def __init__(self, device):
        self.device = device

    def record(self, width, height, fps, duration_seconds, output_path):
        output_path = str(output_path)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        num_buffers = int(fps * duration_seconds)
        cmd = [
            "gst-launch-1.0", "-e",
            "v4l2src", f"device={self.device}", f"num-buffers={num_buffers}",
            "!",
            f"image/jpeg,width={width},height={height},framerate={int(fps)}/1",
            "!", "jpegparse",
            "!", "avimux",
            "!", "filesink", f"location={output_path}",
        ]
        # Generous timeout — cameras delivering below their reported fps still
        # need to fill num_buffers.
        timeout = int(duration_seconds) * 2 + 30
        log.info(
            f"recording: {self.device} MJPG {width}x{height}@{int(fps)}fps "
            f"for {duration_seconds}s"
        )
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"gst-launch timed out after {timeout}s")
        if result.returncode != 0:
            raise RuntimeError(f"gst-launch failed: {result.stderr.strip()}")
        if not Path(output_path).exists():
            raise RuntimeError(f"gst-launch succeeded but {output_path} not created")
        log.info(f"recording complete: {output_path}")


def main():
    parser = argparse.ArgumentParser(description="gst-launch wrapper")
    parser.add_argument("-d", "--device", default="/dev/video0")
    parser.add_argument("-r", "--resolution", default="1280x720")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--duration", type=int, default=5)
    parser.add_argument("-o", "--output", default="/tmp/gstreamer_out.avi")
    parser.add_argument("--debug", action="store_true",
                        help="drop into an IPython shell after running (requires ipython)")
    args = parser.parse_args()

    w, h = map(int, args.resolution.split("x"))
    gstreamer = Gstreamer(device=args.device)
    gstreamer.record(w, h, args.fps, args.duration, args.output)
    print(args.output)

    if args.debug:
        from IPython import embed
        embed()


if __name__ == "__main__":
    main()
