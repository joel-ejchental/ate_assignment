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

`pip install -e .` installs the project in editable mode along with all Python deps (pytest, PyYAML, numpy, Pillow).

## Running the suite

`ATE_RUN_LABEL` is required — it becomes part of the log directory name so two runs are easy to tell apart.

### Bare metal

```bash
ATE_RUN_LABEL=baseline .venv/bin/pytest -v                    # full suite, with operator prompts
ATE_NON_INTERACTIVE=1 ATE_RUN_LABEL=ci .venv/bin/pytest -v    # skip operator-assisted tests
```

### Docker

```bash
docker compose run --build --rm -e ATE_RUN_LABEL=docker_run ate-camera
```

`--build` rebuilds the image if anything copied into it (Dockerfile, `src/`, `config/`, `tests/`) has changed since the last build — without it you risk running stale code or stale config. It's a no-op when nothing has changed.

`docker-compose.yml` already passes `/dev/video*` nodes through and mounts `logs/` so audit logs survive container removal. `ATE_NON_INTERACTIVE=1` is set inside the container by default — override with `-e ATE_NON_INTERACTIVE=0` if you want operator prompts (rarely useful in containers since there's no keyboard inside).

### Useful pytest flags

```bash
.venv/bin/pytest -k discovery                  # only tests with "discovery" in the name
.venv/bin/pytest tests/functional/             # only the functional suite
.venv/bin/pytest -k "not thermal"              # skip the long thermal test
.venv/bin/pytest -x                            # stop at first failure (debugging only)
```

## Reading the results

Each run writes to `logs/run_<timestamp>_<label>/`:

```
logs/run_2026-04-29_14-30-00_baseline/
├── audit.jsonl       # machine-readable: one JSON event per line
├── audit.log         # human-readable: same events, formatted for reading
├── artifacts/        # captured stills and videos
└── reports/
    └── summary.md    # one-page pass/fail summary
```

Start with `summary.md` for the verdict. If anything failed, drop into `audit.log`:

```bash
less logs/run_<dir>/audit.log
grep -i "fail\|anomaly" logs/run_<dir>/audit.log
```

For machine querying:

```bash
# All capture events
jq 'select(.event_type == "capture_end")' logs/run_<dir>/audit.jsonl

# All anomalies
jq 'select(.event_type == "anomaly_detected")' logs/run_<dir>/audit.jsonl
```

## Operator-assisted tests

Two tests need physical setup. When run interactively, they pause with `[OPERATOR]` prompts and wait for ENTER:

| Test | What you'll be asked to do |
|---|---|
| `test_low_light_capture` | Dim the room or partially cover the lens |
| `test_lens_covered_anomaly` | Fully cover the lens |

After each test, you'll get a second prompt to undo the setup (uncover, restore lighting). This runs even if the test fails.

Set `ATE_NON_INTERACTIVE=1` to skip both — useful for CI or unattended runs.
