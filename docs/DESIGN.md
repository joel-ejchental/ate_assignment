# Camera ATE Test Harness — Design

A pytest-based test harness for a UVC camera on Linux. It drives the
camera via `v4l2-ctl`, captures stills with `fswebcam`, records video
with `gst-launch-1.0`, validates the output, and logs every event.

## What it tests

Tests are grouped into three folders by intent:

**`tests/functional/`** — does the camera work?
- `test_discovery` — camera is present, capabilities readable, controls and formats round-trip, every advertised control is readable
- `test_capture` — stills at every supported format, video at every supported MJPG profile
- `test_ir` — grayscale capture at every supported IR profile (skips on RGB-only laptops)
- `test_low_light` — brightness=min, gain=max, verify frame still has signal *(operator-assisted)*

**`tests/edge_cases/`** — what about extremes?
- `test_alternation` — rapidly switch RGB↔IR; rapidly switch formats on one device
- `test_capture_latency` — burst at max resolution, flag spikes (max > 2× median) and drift (second-half median > 1.5× first-half)
- `test_control_extremes` — for each luminance control, capture at min and max, verify the output mean pixel actually differs
- `test_lens_covered` — operator covers lens; verify validator detects all-black *(operator-assisted)*
- `test_thermal` — sustained video and sustained burst stills at max resolution, monitor SOM temperature

**`tests/negative/`** — does it fail cleanly on bad input?
- `test_invalid_config` — unsupported resolution, fps, pixel format, control out of range, color format on IR sensor
- `test_device_access` — non-existent device, device busy

## Repo layout

```
ate-camera/
├── docs/DESIGN.md
├── README.md
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── config/test_profiles.yaml      # tunable test parameters
├── src/ate/
│   ├── camera.py                  # Camera class — the only thing tests use
│   ├── v4l2.py                    # wraps v4l2-ctl
│   ├── fswebcam.py                # still capture
│   ├── gstreamer.py               # video recording
│   ├── find_cameras.py            # list/classify /dev/video* nodes
│   ├── log.py                     # writes audit.jsonl + audit.log
│   ├── validate.py                # JPEG/video validators
│   ├── operator.py                # interactive prompts + skip in non-interactive
│   ├── thermal.py                 # background SOM temp sampler
│   ├── reporting.py               # writes summary.md
│   ├── resource_lock.py           # file-based device lock
│   └── debug.py                   # interactive IPython shell
└── tests/
    ├── conftest.py                # fixtures + custom CLI flags
    ├── functional/
    ├── negative/
    └── edge_cases/
```

The `Camera` class is the one abstraction tests talk to:

```python
camera = Camera("/dev/video0")
camera.formats()                              # list supported (fmt, w, h, fps) tuples
camera.controls()                             # dict of control name → metadata
camera.set_format("MJPG", 1280, 720, 30)
camera.get_format()                           # read live from device
camera.set_control("brightness", 128)
camera.get_control("brightness")
camera.reset_controls()                       # restore every writable control to default
camera.capture_still("out.jpg")               # uses fswebcam internally
camera.capture_video(30, "out.avi")           # uses gst-launch internally
```

Tests never see `v4l2-ctl`, `fswebcam`, or `gst-launch` directly.

## Three ways to run

### 1. Bare metal — pytest in your venv

```bash
.venv/bin/pytest --label=test -vs
```

`--label` is required and becomes part of the log directory name. `-v` shows each test; `-s` shows captured output live.

Useful flags: `--no-interactive`, `-k <pattern>`, `-x`, or pass a path/folder.

### 2. Docker — Ubuntu 20.04 container

One-shot:

```bash
docker compose run --build --rm ate-camera pytest -v --label=docker_run --no-interactive
```

Or interactive shell inside the container:

```bash
docker compose run --build --rm ate-camera bash
# inside:
pytest --label=docker_run -v
```

`--build` rebuilds when source changes; `docker-compose.yml` handles `/dev/video*` passthrough and `logs/` mounting.

### 3. Interactive debug shell

```bash
.venv/bin/python -m ate.debug
```

IPython shell with `camera_rgb`, `camera_ir`, `validate`, `Thermal`, `read_max_temp`, `inspect()`, and `capture_with_thermal()` already in scope. For ad-hoc hardware exploration without writing a test.

## What a run produces

Each invocation writes to `logs/run_<timestamp>_<label>/`:

```
logs/run_2026-05-02_14-30-00_test/
├── audit.jsonl       # one JSON event per line — for grep/jq
├── audit.log         # same events, grouped by test, formatted for humans
├── artifacts/        # every captured still and video
└── reports/
    └── summary.md    # one-page pass/fail summary
```

Every event records: timestamp, run_id, test_id, event_type, and a metadata dict.

Notable event types:

| event_type | When |
|---|---|
| `capture_start` / `capture_end` | Around each capture |
| `control_round_trip` | Successful set→get verification |
| `control_rejected` | Driver explicitly refused a write (logged, not failed) |
| `control_skipped` | Control filtered out (read-only, inactive, unsupported type) |
| `controls_summary` | Counts per test: total, checked, rejected, skipped, failures |
| `format_round_trip` | Successful format set→get verification |
| `thermal_summary` / `burst_thermal_summary` | Peak temp during sustained workload |
| `latency_summary` | Median, max, drift ratio for the latency test |
| `anomaly_detected` | Validator flagged an expected anomaly (e.g., black frame on covered lens) |

## Failure handling

- **No camera detected** → `camera_path` fixture skips with `BLOCKED_BY_CAMERA:`; every camera-using test inherits the skip; suite still completes.
- **Smoke capture fails** → `smoke_capture_works` fixture skips with `BLOCKED_BY_SMOKE:`; every capture-dependent test (still, video, IR, thermal, etc.) inherits the skip. Discovery and negative tests still run so you see *which* part of the foundation broke.
- **A test fails** → other tests continue (no fail-fast); failure appears in `summary.md`.
- **Missing `--label`** → suite refuses to start.
- **Device held by another process** → `DeviceLock` (file-based, 60s timeout) blocks until released, then proceeds.
- **Operator-assisted test in non-interactive mode** → skipped (not failed).
- **Driver explicitly rejects a control set** → logged as `control_rejected`, test continues. Only *silent* failures (set succeeded, get returned wrong value) fail the test.

## Test isolation

Three layers prevent one test polluting the next:

1. **`DeviceLock`** — only one test touches the camera at a time.
2. **`reset_controls()`** in the `camera` fixture — every writable control is restored to default before each test fires.
3. **`try/finally` in tests** — cleanup runs on failure too. `physical_setup` prompts to undo physical changes (uncover lens, restore lighting); `test_device_busy` always kills its background gst-launch holder; etc.

## Multi-camera detection

`/dev/video*` may include multiple nodes per physical camera. We classify each by its reported pixel formats:

- Has `MJPG/YUYV/NV12/RGB3/BGR3` → **RGB**
- Has only `GREY/Y8/Y16` → **IR**
- No video formats → metadata stream, ignored

First match wins. Configurable in `src/ate/find_cameras.py`.

## Tunable parameters

User-facing knobs live in `config/test_profiles.yaml` (durations, thermal threshold, FPS tolerance, low-light brightness/gain symbols). Internal sanity floors (latency ratios, mean-pixel thresholds, fd-leak tolerance) live as Python constants in the relevant module.

Symbolic values like `brightness: "min"` are resolved at runtime to whatever the device reports as its supported range, so the same config works on any UVC camera.
