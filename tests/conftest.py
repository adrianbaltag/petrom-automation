"""Shared test setup: every test gets its own empty data folder, never the real one."""

import logging
import os
import subprocess
import sys
from pathlib import Path

import pytest
from run_helpers import free_port, wait_until

import run
from petrom_dashboard import create_app


@pytest.fixture(autouse=True)
def restore_root_logger():
    """create_app() sets up logging; put the root logger back after each test."""
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    yield
    for handler in root.handlers:
        if handler not in handlers:
            handler.close()
    root.handlers[:] = handlers
    root.setLevel(level)


@pytest.fixture()
def data_dir(tmp_path):
    return tmp_path / "PetromDashboard"


@pytest.fixture()
def app(data_dir):
    return create_app({"TESTING": True, "DATA_DIR": data_dir})


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def start_app(tmp_path):
    """Starts the real run.py in its own process: start_app(port) gives the process.

    All starts in one test share one data folder. Only the browser is fake: each address it
    is asked to open becomes one line in tmp_path/browser.txt. slow=True is a slow laptop: one
    second passes between finding the port free and opening it.
    """
    processes = []

    def start(port, slow=False):
        code = (
            "import signal, sys, time, webbrowser, run\n"
            # Started in the background, a program gets Ctrl+C switched off. Closing must
            # still work.
            "signal.signal(signal.SIGINT, signal.SIG_IGN)\n"
            "def fake_browser(url):\n"
            f"    with open({str(tmp_path / 'browser.txt')!r}, 'a') as fh:\n"
            "        fh.write(url + '\\n')\n"
            "webbrowser.open = fake_browser\n"
            f"run.PORT = {port}\n"
            "open_port = run.create_server\n"
            "def open_port_slowly(*args, **kwargs):\n"
            f"    time.sleep({1 if slow else 0})\n"
            "    return open_port(*args, **kwargs)\n"
            "run.create_server = open_port_slowly\n"
            "sys.exit(run.main())\n"
        )
        process = subprocess.Popen(
            [sys.executable, "-c", code],
            cwd=Path(run.__file__).parent,
            env={**os.environ, "PETROM_DATA_DIR": str(tmp_path / "date")},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        processes.append(process)
        return process

    yield start
    for process in processes:
        if process.poll() is None:
            process.kill()
        process.wait()


@pytest.fixture()
def running_app(start_app):
    """The real run.py, already answering on a free port. Gives (process, address)."""
    port = free_port()
    process = start_app(port)
    wait_until(lambda: process.poll() is not None or run.port_is_busy("127.0.0.1", port))
    assert process.poll() is None, "the app did not start"
    return process, f"http://127.0.0.1:{port}/"
