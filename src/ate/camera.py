"""
The Camera class — what tests use. Wraps V4l2 + Fswebcam + Gstreamer for
one /dev/video* device. CLI:

    python -m ate.camera --device /dev/video0 --still out.jpg -r 1280x720
    python -m ate.camera --device /dev/video0 --video out.avi --duration 5
"""

import argparse

from ate.v4l2 import V4l2
from ate.fswebcam import Fswebcam
from ate.gstreamer import Gstreamer


class Camera:
    def __init__(self, device):
        self.device = device
        self.v4l2 = V4l2(device)
        self._fswebcam = Fswebcam(device)
        self._gstreamer = Gstreamer(device)
        self._formats = None
        self._controls = None

    def formats(self):
        if self._formats is None:
            self._formats = self.v4l2.list_formats()
        return self._formats

    def controls(self):
        if self._controls is None:
            self._controls = self.v4l2.list_controls()
        return self._controls

    def set_format(self, pixel_format, width, height, fps):
        target = (pixel_format, width, height, float(fps))
        if target not in self.formats():
            raise RuntimeError(
                f"Unsupported format on {self.device}: "
                f"{pixel_format} {width}x{height} @ {fps}fps. "
                f"Supported: {self.formats()}"
            )
        self.v4l2.set_format(pixel_format, width, height, fps)

    def get_format(self):
        return self.v4l2.get_format()

    def set_control(self, name, value):
        """Set a control. value may be int, or 'min'/'max'/'mid' resolved at runtime."""
        controls = self.controls()
        if name not in controls:
            raise RuntimeError(
                f"Control {name!r} not supported on {self.device}. "
                f"Available: {list(controls.keys())}"
            )
        control_info = controls[name]

        if isinstance(value, str):
            if value == "min" and "min" in control_info:
                value = control_info["min"]
            elif value == "max" and "max" in control_info:
                value = control_info["max"]
            elif value == "mid" and "min" in control_info and "max" in control_info:
                value = (control_info["min"] + control_info["max"]) // 2
            else:
                raise RuntimeError(
                    f"Symbolic value {value!r} not resolvable for {name!r} "
                    f"(control control_info: {control_info})"
                )

        if "min" in control_info and "max" in control_info:
            if not (control_info["min"] <= value <= control_info["max"]):
                raise RuntimeError(
                    f"Value {value} for {name!r} on {self.device} out of range "
                    f"[{control_info['min']}, {control_info['max']}]"
                )

        self.v4l2.set_control(name, value)

    def get_control(self, name):
        return self.v4l2.get_control(name)

    def reset_controls(self):
        """Restore every writable control to its default value."""
        for name, info in self.controls().items():
            if info.get("type") not in {"int", "bool", "menu", "bitmask"}:
                continue
            if "default" not in info:
                continue
            try:
                self.set_control(name, info["default"])
            except RuntimeError:
                pass

    def capture_still(self, output_path, skip_frames=5):
        _fmt, width, height, _fps = self.get_format()
        self._fswebcam.capture(width, height, output_path, skip_frames)

    def capture_video(self, duration_seconds, output_path):
        _fmt, width, height, fps = self.get_format()
        self._gstreamer.record(width, height, fps, duration_seconds, output_path)


def main():
    parser = argparse.ArgumentParser(description="Camera CLI")
    parser.add_argument("-d", "--device", default="/dev/video0")
    parser.add_argument("--still", default=None, help="capture still to this path")
    parser.add_argument("--video", default=None, help="record video to this path")
    parser.add_argument("--duration", type=int, default=5, help="video duration in seconds")
    parser.add_argument("-r", "--resolution", default="1280x720")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--format", default="MJPG")
    args = parser.parse_args()

    w, h = map(int, args.resolution.split("x"))
    camera = Camera(args.device)
    camera.set_format(args.format, w, h, args.fps)
    if args.still:
        camera.capture_still(args.still)
        print(args.still)
    if args.video:
        camera.capture_video(args.duration, args.video)
        print(args.video)


if __name__ == "__main__":
    main()
