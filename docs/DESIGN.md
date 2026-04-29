# Camera ATE Test Harness — Design

A pytest-based test harness for a UVC camera on Linux. It drives the
camera via `v4l2-ctl`, captures stills with `fswebcam`, records video
with `gst-launch-1.0`, validates the output, and logs every event.

## What it tests

Tests are grouped into three folders by intent:

**`tests/functional/`** — does the camera work?
- `test_discovery` — camera is present, capabilities readable, controls round-trip
- `test_capture` — stills at multiple resolutions, 60s of video
- `test_ir` — grayscale capture from the IR sensor (skips on RGB-only laptops)
- `test_low_light` — brightness=min, gain=max, verify frame still has signal
  *(operator-assisted)*

**`tests/negative/`** — does it fail cleanly on bad input?
- `test_invalid_config` — unsupported resolution, fps, format, control range
- `test_device_access` — non-existent device, device busy
- `test_capability_mismatch` — color format requested on the IR sensor

**`tests/edge_cases/`** — what about extremes?
- `test_max_resolution` — capture at the device's largest supported size
- `test_thermal` — sustained capture at max fps, monitor SOM temperature
- `test_lens_covered` — operator covers lens; verify validator detects all-black
  *(operator-assisted)*
- `test_alternation` — rapidly switch RGB↔IR (fd-leak guard) and rapidly
  switch between formats on one device

## Repo layout

```
ate-camera/
├── docs/DESIGN.md
├── README.md
├── Dockerfile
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
│   ├── operator.py                # interactive prompts + non-interactive skip
│   ├── thermal.py                 # background SOM temp sampler
│   ├── reporting.py               # writes summary.md
│   └── resource_lock.py           # file-based device lock
└── tests/
    ├── conftest.py                # fixtures (camera, logger, log_dir, …)
    ├── functional/
    ├── negative/
    └── edge_cases/
```

The `Camera` class is the one abstraction tests talk to:

```python
camera = Camera("/dev/video0")
camera.capabilities()
camera.set_format("MJPG", 1280, 720, 30)
camera.set_control("brightness", 128)
camera.capture_still("out.jpg")
camera.capture_video(60, "out.avi")
```

Internally it shells out to `v4l2-ctl`, `fswebcam`, `gst-launch-1.0`. Tests never see those commands.

## How to run

### Bare metal

```bash
# Required: a label for the run (becomes part of the log dir name)
ATE_RUN_LABEL=baseline .venv/bin/pytest -v

# Skip operator-assisted tests
ATE_NON_INTERACTIVE=1 ATE_RUN_LABEL=ci .venv/bin/pytest -v
```

System prerequisites: `v4l-utils`, `fswebcam`, `gstreamer1.0-tools`, `ffmpeg`.

### Docker

```bash
docker compose run --build --rm -e ATE_RUN_LABEL=docker_run ate-camera
```

Notes:
- `--build` rebuilds the image if anything copied into it (Dockerfile, `src/`, `config/`, `tests/`) has changed. No-op when nothing has changed.
- `docker-compose.yml` already passes `/dev/video*` nodes through and mounts `logs/` so audit logs survive container removal.
- The Dockerfile sets `ATE_NON_INTERACTIVE=1`, so operator-assisted tests skip automatically — there's no keyboard inside a container.
- `ATE_RUN_LABEL` must be passed via `-e`; the suite refuses to start without it.

## What it produces

Each run writes to `logs/run_<timestamp>_<label>/`:

```
logs/run_2026-04-29_14-30-00_baseline/
├── audit.jsonl       # one event per line — for grep/jq
├── audit.log         # same events, human-readable
├── artifacts/        # captured stills and videos
└── reports/
    └── summary.md    # one-page pass/fail summary
```

Every event records: timestamp, run_id, test_id, event_type, and a metadata dict (file paths, mean pixel values, control settings, frame counts, etc.).

## Failure handling

- **No camera detected** → all camera-dependent tests skip with `BLOCKED_BY_CAMERA:` prefix; suite still completes; summary still written.
- **A test fails** → other tests continue (no fail-fast); failing test's output appears in `summary.md`.
- **Missing `ATE_RUN_LABEL`** → suite refuses to start with a clear message.
- **Device held by another process** → `DeviceLock` (file-based) waits up to 60s, then raises clearly.
- **Operator-assisted test in non-interactive mode** → skipped (not failed).

## Multi-camera detection

`/dev/video*` may include multiple nodes per physical camera. We classify each by its reported pixel formats:

- Has `MJPG/YUYV/NV12/RGB3/BGR3` → **RGB**
- Has only `GREY/Y8/Y16` → **IR**
- No video formats → metadata stream, ignored

First match wins. Configurable in `src/ate/find_cameras.py`.

## Tunable parameters

User-facing knobs live in `config/test_profiles.yaml` (durations, resolutions, thermal thresholds, FPS tolerances). Internal sanity floors (minimum file size, mean-pixel threshold for blank-frame detection) live as Python constants in the relevant module.

Symbolic values like `brightness: "min"` are resolved at runtime to whatever the device reports as its supported range, so the same config works on any UVC camera.
