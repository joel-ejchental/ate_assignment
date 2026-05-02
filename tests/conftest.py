"""
Pytest fixtures and session setup for the ATE camera test suite.

Every test gets a Camera (with the device lock acquired), a Log that knows
the test ID, and parsed test_profiles.yaml. A Markdown summary is written
to logs/run_<timestamp>_<label>/reports/summary.md at session end.
"""

from datetime import datetime
from pathlib import Path

import pytest
import yaml

from ate import operator
from ate import validate
from ate.camera import Camera
from ate.find_cameras import CameraFinder
from ate.log import Log
from ate.reporting import write_summary
from ate.resource_lock import DeviceLock


PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOGS_DIR = PROJECT_ROOT / "logs"
CONFIG_DIR = PROJECT_ROOT / "config"

_results = []


@pytest.fixture(scope="session")
def run_id(pytestconfig):
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    label = pytestconfig.getoption("--label")
    return f"{timestamp}_{label}"


@pytest.fixture(scope="session")
def log_dir(run_id):
    run_dir = LOGS_DIR / f"run_{run_id}"
    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir


@pytest.fixture(scope="session")
def test_profiles():
    with (CONFIG_DIR / "test_profiles.yaml").open() as f:
        return yaml.safe_load(f)


@pytest.fixture(scope="session")
def camera_path():
    path = CameraFinder().find_first("rgb")
    if path is None:
        pytest.skip("BLOCKED_BY_CAMERA: no RGB camera detected")
    return path


@pytest.fixture(scope="session")
def ir_camera_path():
    return CameraFinder().find_first("ir")


@pytest.fixture(scope="session")
def smoke_capture_works(camera_path):
    """Smoke test: capture one frame at startup. If this fails, downstream
    capture tests skip with BLOCKED_BY_SMOKE so we don't churn through a
    broken pipeline."""
    smoke_path = "/tmp/ate-smoke.jpg"
    try:
        with DeviceLock(camera_path):
            cam = Camera(camera_path)
            formats = cam.formats()
            if not formats:
                pytest.skip("BLOCKED_BY_SMOKE: no formats reported")
            fmt, w, h, fps = formats[0]
            cam.set_format(fmt, w, h, fps)
            cam.capture_still(smoke_path, skip_frames=2)
    except Exception as e:
        pytest.skip(f"BLOCKED_BY_SMOKE: capture failed: {e}")
    if not validate.is_valid_jpeg(smoke_path):
        pytest.skip("BLOCKED_BY_SMOKE: smoke capture produced invalid JPEG")
    Path(smoke_path).unlink(missing_ok=True)


@pytest.fixture
def logger(request, log_dir, run_id):
    return Log(log_dir=log_dir, run_id=run_id, test_id=request.node.nodeid)


@pytest.fixture
def camera(camera_path):
    with DeviceLock(camera_path):
        cam = Camera(camera_path)
        cam.reset_controls()
        yield cam


@pytest.fixture
def ir_camera(ir_camera_path):
    if ir_camera_path is None:
        pytest.skip("no IR sensor detected")
    with DeviceLock(ir_camera_path):
        cam = Camera(ir_camera_path)
        cam.reset_controls()
        yield cam


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Capture each test's outcome for the markdown summary."""
    outcome = yield
    report = outcome.get_result()

    if report.when == "call" or (report.when == "setup" and report.outcome == "skipped"):
        message = ""
        if report.longrepr:
            message = str(report.longrepr).splitlines()[-1]
        _results.append({
            "test_id": item.nodeid,
            "outcome": report.outcome,
            "message": message,
        })


TEST_ORDER = [
    # Functional (foundation → complex)
    "tests/functional/test_discovery.py",
    "tests/functional/test_capture.py",
    "tests/functional/test_ir.py",
    "tests/functional/test_low_light.py",
    # Edge cases (simple → stress)
    "tests/edge_cases/test_alternation.py",
    "tests/edge_cases/test_capture_latency.py",
    "tests/edge_cases/test_control_extremes.py",
    "tests/edge_cases/test_lens_covered.py",
    "tests/edge_cases/test_thermal.py",
    # Negative (input validation → device-level)
    "tests/negative/test_invalid_config.py",
    "tests/negative/test_device_access.py",
]


def pytest_collection_modifyitems(items):
    def rank(item):
        path = str(item.fspath)
        for i, name in enumerate(TEST_ORDER):
            if name in path:
                return i
        return 999
    items.sort(key=rank)


def pytest_generate_tests(metafunc):
    """Dynamically parametrize tests over the camera's reported formats."""
    needs_still = "still_profile" in metafunc.fixturenames
    needs_video = "video_profile" in metafunc.fixturenames
    needs_ir = "ir_profile" in metafunc.fixturenames

    if needs_still or needs_video:
        path = CameraFinder().find_first("rgb")
        formats = Camera(path).formats() if path else []
        if needs_still:
            metafunc.parametrize(
                "still_profile",
                formats,
                ids=[f"{f[0]}_{f[1]}x{f[2]}" for f in formats],
            )
        if needs_video:
            mjpg = [f for f in formats if f[0] == "MJPG"]
            metafunc.parametrize(
                "video_profile",
                mjpg,
                ids=[f"{f[0]}_{f[1]}x{f[2]}@{int(f[3])}" for f in mjpg],
            )

    if needs_ir:
        ir_path = CameraFinder().find_first("ir")
        ir_formats = Camera(ir_path).formats() if ir_path else []
        metafunc.parametrize(
            "ir_profile",
            ir_formats,
            ids=[f"{f[0]}_{f[1]}x{f[2]}" for f in ir_formats],
        )


def pytest_addoption(parser):
    parser.addoption("--label", action="store", default=None,
                     help="Label this run (used in log directory name)")
    parser.addoption("--no-interactive", action="store_true",
                     help="Skip operator-assisted tests")


def pytest_sessionstart(session):
    if not session.config.getoption("--label"):
        pytest.exit("--label is required. Example: pytest --label=baseline")
    if session.config.getoption("--no-interactive"):
        operator.NON_INTERACTIVE = True
        return
    print("\n=== ATE Camera Test Suite ===")
    print("Some tests need physical setup; you'll see [OPERATOR] prompts.")
    print("Pass --no-interactive to skip those tests.\n")


def pytest_sessionfinish(session, exitstatus):
    """Write the markdown summary at the end of the run."""
    run_dirs = sorted(LOGS_DIR.glob("run_*"), key=lambda p: p.stat().st_ctime)
    if not run_dirs:
        return
    latest = run_dirs[-1]

    device_info = None
    for cam in CameraFinder().list_all():
        if cam["type"] == "rgb":
            device_info = f"{cam['device']} ({len(cam['formats'])} formats)"
            break

    write_summary(
        latest / "reports" / "summary.md",
        run_id=latest.name.replace("run_", ""),
        results=_results,
        device_info=device_info,
    )
