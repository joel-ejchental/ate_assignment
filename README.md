# Camera ATE Test Harness

A pytest-based test harness that exercises a UVC camera on Linux. Drives
the camera through `v4l2-ctl`, `fswebcam`, and `gst-launch-1.0`, validates
the output, and writes machine- and human-readable audit logs.

See [docs/DESIGN.md](docs/DESIGN.md) for what each test does and how the
harness is organised.

## Setup

### System dependencies (Ubuntu)

```bash
sudo apt install -y v4l-utils fswebcam ffmpeg \
    gstreamer1.0-tools gstreamer1.0-plugins-base \
    gstreamer1.0-plugins-good gstreamer1.0-plugins-bad
```

Add yourself to the `video` group so you can read `/dev/video*` without sudo:

```bash
sudo usermod -aG video $USER     # log out and back in afterwards
```

### Python environment

```bash
python3 -m venv .venv
.venv/bin/pip install -e .
```

`pip install -e .` installs the project along with all Python deps (pytest, PyYAML, numpy, Pillow).

## Three ways to run

### 1. Bare metal — pytest in your venv

```bash
.venv/bin/pytest --label=test -vs
```

`--label` is required and becomes part of the log directory name so two runs are easy to tell apart. `-v` shows each test name; `-s` shows captured output (operator prompts, log lines) live.

Useful flags:

```bash
.venv/bin/pytest --label=ci --no-interactive       # skip operator-assisted tests
.venv/bin/pytest --label=quick -k "not thermal"    # skip the long thermal tests
.venv/bin/pytest --label=focus tests/functional/   # only one folder
.venv/bin/pytest --label=focus -k discovery        # only matching test names
.venv/bin/pytest --label=debug -x                  # stop at first failure
```

### 2. Docker — full Ubuntu 20.04 container

**One-shot run** (build the image if needed, run the suite, exit):

```bash
docker compose run --build --rm ate-camera pytest -v --label=docker_run --no-interactive
```

**Interactive shell** (drop into the container, poke around, run pytest manually):

```bash
docker compose run --build --rm ate-camera bash
# now inside the container:
pytest --label=docker_run -v
```

`--build` rebuilds the image if anything copied into it has changed — no-op when nothing has. The compose file already passes `/dev/video*` nodes through and mounts `logs/` so artifacts survive container exit. Operator-assisted tests skip automatically inside Docker (no keyboard).

### 3. Interactive debug shell — explore the hardware live

```bash
.venv/bin/python -m ate.debug
```

Drops you into IPython with `camera_rgb`, `camera_ir`, `validate`, `Thermal`, `read_max_temp`, plus the helpers `inspect()` and `capture_with_thermal()` already in scope. Use it to:

```python
camera_rgb.formats()                        # list every supported profile
camera_rgb.set_format("MJPG", 1280, 720, 30)
camera_rgb.capture_still("/tmp/x.jpg")
inspect("/tmp/x.jpg")                       # quick validation summary
capture_with_thermal(camera_rgb, 30, "/tmp/v.avi")        # video + thermal
capture_with_thermal(camera_rgb, 30, "/tmp/burst", "burst")  # burst stills + thermal
```

## Reading the results

Each run writes to `logs/run_<timestamp>_<label>/`:

```
logs/run_2026-05-02_14-30-00_test/
├── audit.jsonl       # machine-readable: one JSON event per line
├── audit.log         # human-readable: same events, grouped by test
├── artifacts/        # captured stills and videos
└── reports/
    └── summary.md    # one-page pass/fail summary
```

Start with `summary.md` for the verdict. If anything failed, drop into `audit.log`:

```bash
less logs/run_<dir>/audit.log
grep -i "fail\|anomaly\|rejected" logs/run_<dir>/audit.log
```

For machine querying:

```bash
jq 'select(.event_type == "capture_end")' logs/run_<dir>/audit.jsonl
jq 'select(.event_type == "control_rejected")' logs/run_<dir>/audit.jsonl
```

## Operator-assisted tests

Two tests need physical setup. When run interactively, they pause with `[OPERATOR]` prompts and wait for ENTER:

| Test | What you'll be asked to do |
|---|---|
| `test_low_light_capture` | Dim the room or partially cover the lens |
| `test_lens_covered_anomaly` | Fully cover the lens |

After each test, a second prompt asks you to undo the setup (uncover, restore lighting). This runs even if the test fails.

Pass `--no-interactive` to skip both — useful for CI or unattended runs.
