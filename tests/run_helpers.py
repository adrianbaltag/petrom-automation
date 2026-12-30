"""Small helpers for tests that start the real run.py.

Not in conftest.py: tests/ and tests/e2e/ both have one, and a full run mixes the two up on import.
"""

import socket
import time


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def wait_until(check, seconds=15):
    """Wait until check() is true; fail the test if it never is."""
    deadline = time.monotonic() + seconds
    while not check():
        assert time.monotonic() < deadline, "waited too long"
        time.sleep(0.05)
