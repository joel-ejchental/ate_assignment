"""
v4l2-ctl wrapper.

Class V4l2 wraps `v4l2-ctl` for one /dev/video* device. Run as a CLI tool:

    python -m ate.v4l2 --device /dev/video0 --list-formats
    python -m ate.v4l2 --device /dev/video0 --get-ctrl brightness
    python -m ate.v4l2 --device /dev/video0 --set-ctrl brightness=128
"""

import argparse
import logging
import subprocess
from pathlib import Path


log = logging.getLogger(__name__)


class V4l2:
    def __init__(self, device):
        if not Path(device).exists():
            raise FileNotFoundError(f"Device not found: {device}")
        self.device = device

    def list_formats(self):
        """Return [(format, width, height, fps), ...]."""
        output = self._run(["--list-formats-ext"])
        combos = []
        current_format = None
        current_size = None
        for line in output.splitlines():
            stripped = line.strip()

            if stripped.startswith("[") and "]:" in stripped and "'" in stripped:
                parts = stripped.split("'")
                if len(parts) >= 2:
                    current_format = parts[1]
                    continue

            if stripped.startswith("Size:") and "Discrete" in stripped:
                tokens = stripped.split()
                if "x" in tokens[-1]:
                    w, _, h = tokens[-1].partition("x")
                    try:
                        current_size = (int(w), int(h))
                    except ValueError:
                        pass
                continue

            if "fps)" in stripped and "(" in stripped:
                fps_str = stripped.rsplit("(", 1)[1].split(" fps")[0]
                try:
                    fps = float(fps_str)
                    if current_format and current_size:
                        combos.append((current_format, current_size[0], current_size[1], fps))
                except ValueError:
                    pass
        return combos

    def list_controls(self):
        """Return {name: {type, min, max, default, value, ...}}."""
        output = self._run(["--list-ctrls"])
        controls = {}
        for line in output.splitlines():
            stripped = line.strip()
            if not stripped or ":" not in stripped:
                continue
            header, _, params = stripped.partition(":")
            tokens = header.split()
            if len(tokens) < 3 or not tokens[1].startswith("0x"):
                continue
            type_token = tokens[-1]
            if not (type_token.startswith("(") and type_token.endswith(")")):
                continue
            control_info = {"type": type_token[1:-1]}
            for kv in params.split():
                if "=" not in kv:
                    continue
                k, v = kv.split("=", 1)
                try:
                    v = int(v)
                except ValueError:
                    pass
                control_info[k] = v
            controls[tokens[0]] = control_info
        return controls

    def set_format(self, pixel_format, width, height, fps):
        """Set resolution + pixel format + fps in one v4l2-ctl call."""
        fmt_arg = f"width={width},height={height},pixelformat={pixel_format}"
        self._run([f"--set-fmt-video={fmt_arg}", f"--set-parm={int(fps)}"])

    def set_control(self, name, value):
        self._run([f"--set-ctrl={name}={value}"])

    def get_control(self, name):
        output = self._run([f"--get-ctrl={name}"])
        try:
            return int(output.split(":", 1)[1].split()[0])
        except (IndexError, ValueError):
            raise RuntimeError(
                f"Couldn't parse --get-ctrl output for {name!r}: {output!r}"
            )

    def _run(self, args):
        cmd = ["v4l2-ctl", "-d", self.device] + args
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"v4l2-ctl timed out: {' '.join(cmd)}")
        if result.returncode != 0:
            raise RuntimeError(
                f"v4l2-ctl failed (exit {result.returncode}): {result.stderr.strip()}"
            )
        return result.stdout


def main():
    parser = argparse.ArgumentParser(description="v4l2-ctl wrapper")
    parser.add_argument("-d", "--device", default="/dev/video0")
    parser.add_argument("--list-formats", action="store_true")
    parser.add_argument("--list-controls", action="store_true")
    parser.add_argument("--get-ctrl", type=str, default=None)
    parser.add_argument("--set-ctrl", type=str, default=None,
                        help="format: name=value")
    parser.add_argument("--debug", action="store_true",
                        help="drop into an IPython shell after running (requires ipython)")
    args = parser.parse_args()

    v4l2 = V4l2(device=args.device)
    if args.list_formats:
        for combo in v4l2.list_formats():
            print(combo)
    if args.list_controls:
        for name, control_info in v4l2.list_controls().items():
            print(f"{name}: {control_info}")
    if args.get_ctrl:
        print(v4l2.get_control(args.get_ctrl))
    if args.set_ctrl:
        name, _, value = args.set_ctrl.partition("=")
        v4l2.set_control(name, int(value))
        print(f"set {name}={value}")

    if args.debug:
        from IPython import embed
        embed()


if __name__ == "__main__":
    main()
