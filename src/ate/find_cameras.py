"""
List /dev/video* nodes and classify each as RGB / IR / unknown. CLI:

    python -m ate.find_cameras
    python -m ate.find_cameras --type rgb
"""

import argparse
from pathlib import Path

from ate.v4l2 import V4l2


# A node supporting any of these is RGB.
RGB_FORMATS = {"MJPG", "YUYV", "NV12", "RGB3", "BGR3"}

# A node supporting only these is IR.
IR_FORMATS = {"GREY", "Y8", "Y16"}


class CameraFinder:
    def list_all(self):
        """Return [{device, type, formats}, ...] for every /dev/video* node."""
        cameras = []
        for path in sorted(Path("/dev").glob("video*")):
            device = str(path)
            try:
                formats = V4l2(device).list_formats()
            except Exception:
                formats = []
            cameras.append({
                "device": device,
                "type": self._classify(formats),
                "formats": formats,
            })
        return cameras

    def find_first(self, camera_type):
        """Return device path of first 'rgb' or 'ir' camera, or None."""
        for cam in self.list_all():
            if cam["type"] == camera_type:
                return cam["device"]
        return None

    @staticmethod
    def _classify(formats):
        names = {fmt for fmt, _, _, _ in formats}
        if names & RGB_FORMATS:
            return "rgb"
        if names & IR_FORMATS:
            return "ir"
        return "unknown"


def main():
    parser = argparse.ArgumentParser(description="List /dev/video* nodes with classification")
    parser.add_argument("--type", default=None, choices=["rgb", "ir", "unknown"])
    parser.add_argument("--debug", action="store_true",
                        help="drop into an IPython shell after running (requires ipython)")
    args = parser.parse_args()

    cameras = CameraFinder().list_all()
    for cam in cameras:
        if args.type and cam["type"] != args.type:
            continue
        print(f"{cam['device']:18s} {cam['type']:8s} ({len(cam['formats'])} formats)")

    if args.debug:
        from IPython import embed
        embed()


if __name__ == "__main__":
    main()
