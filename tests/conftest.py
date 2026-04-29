"""
Pytest fixtures and session setup for the ATE camera test suite.

Every test gets a Camera (with the device lock acquired), a Log that knows
the test ID, and parsed test_profiles.yaml. A Markdown summary is written
to logs/run_<timestamp>_<label>/reports/summary.md at session end.
"""

import os
from datetime import datetime
from pathlib import Path

import pytest
import yaml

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
def run_id():
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    label = os.environ["ATE_RUN_LABEL"]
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


@pytest.fixture
def logger(request, log_dir, run_id):
    return Log(log_dir=log_dir, run_id=run_id, test_id=request.node.nodeid)


@pytest.fixture
def camera(camera_path):
    with DeviceLock(camera_path):
        yield Camera(camera_path)


@pytest.fixture
def ir_camera(ir_camera_path):
    if ir_camera_path is None:
        pytest.skip("no IR sensor detected")
    with DeviceLock(ir_camera_path):
        yield Camera(ir_camera_path)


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


def pytest_sessionstart(session):
    if not os.environ.get("ATE_RUN_LABEL"):
        pytest.exit("ATE_RUN_LABEL is required. Example: ATE_RUN_LABEL=baseline pytest -v")
    if os.environ.get("ATE_NON_INTERACTIVE", "0") == "1":
        return
    print("\n=== ATE Camera Test Suite ===")
    print("Some tests need physical setup; you'll see [OPERATOR] prompts.")
    print("Set ATE_NON_INTERACTIVE=1 to skip those tests.\n")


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
