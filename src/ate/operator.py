"""
Operator service for tests that need physical setup.

In interactive mode `prompt(...)` blocks until the operator presses ENTER.
In non-interactive mode (set via --no-interactive pytest flag) it skips the test.
"""

from contextlib import contextmanager

import pytest


# Set to True by conftest.py when --no-interactive is passed.
NON_INTERACTIVE = False


def is_interactive():
    return not NON_INTERACTIVE


def prompt(message):
    """Show `message` and block until ENTER. In non-interactive mode, skip.
    Writes to /dev/tty so the prompt is visible even under pytest's stdout capture."""
    if not is_interactive():
        pytest.skip(f"operator-assisted (skipped in non-interactive mode): {message}")
    try:
        with open("/dev/tty", "w") as tty_w, open("/dev/tty", "r") as tty_r:
            tty_w.write(f"\n[OPERATOR] {message}\n")
            tty_w.write("[OPERATOR] Press ENTER when ready...")
            tty_w.flush()
            tty_r.readline()
    except OSError:
        print(f"\n[OPERATOR] {message}")
        input("[OPERATOR] Press ENTER when ready...")


@contextmanager
def physical_setup(setup_msg, teardown_msg):
    """Prompt for setup, yield, then prompt to undo it — even on failure."""
    prompt(setup_msg)
    try:
        yield
    finally:
        prompt(teardown_msg)
