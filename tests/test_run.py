import errno
import http.server
import socket
import threading
import urllib.request
from contextlib import contextmanager

import pytest
from run_helpers import free_port, wait_until

import run
from petrom_dashboard import automation


class FakeServer:
    def __init__(self):
        self.ran = False

    def run(self):
        self.ran = True


@pytest.fixture()
def calls(monkeypatch, tmp_path):
    """Fake server, browser and port check, so main() never touches the real port 8765."""
    monkeypatch.setenv("PETROM_DATA_DIR", str(tmp_path))
    recorded = {"server": FakeServer()}

    def fake_create_server(app, host, port):
        recorded.update(host=host, port=port)
        return recorded["server"]

    monkeypatch.setattr(run, "create_server", fake_create_server)
    monkeypatch.setattr(run, "open_browser_later", lambda url: recorded.update(url=url))
    monkeypatch.setattr(run, "port_is_busy", lambda host, port: False)
    monkeypatch.setattr(run, "our_app_answers", lambda url: False)
    return recorded


def log_text(tmp_path):
    return (tmp_path / "logs" / "petrom.log").read_text(encoding="utf-8")


def test_server_listens_only_on_this_computer(calls):
    exit_code = run.main()

    assert exit_code == 0
    assert calls["host"] == "127.0.0.1"
    assert calls["url"] == f"http://127.0.0.1:{calls['port']}/"
    assert calls["server"].ran


def test_port_in_use_is_logged_and_browser_stays_closed(monkeypatch, tmp_path, calls):
    def port_taken(app, host, port):
        raise OSError(errno.EADDRINUSE, "Address already in use")

    monkeypatch.setattr(run, "create_server", port_taken)

    exit_code = run.main()

    assert exit_code == 1
    assert "url" not in calls
    assert "8765" in log_text(tmp_path)
    assert "ERROR" in log_text(tmp_path)


def test_running_copy_detected_before_server_starts(monkeypatch, tmp_path, calls):
    """Windows lets a second server share a busy port, so main() must check first."""
    monkeypatch.setattr(run, "port_is_busy", lambda host, port: True)

    exit_code = run.main()

    assert exit_code == 1
    assert "host" not in calls  # create_server was never called
    assert "url" not in calls
    assert "ERROR" in log_text(tmp_path)


def test_port_is_busy_when_something_listens():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))  # 0 = let the system pick a free port
        listener.listen()
        port = listener.getsockname()[1]

        assert run.port_is_busy("127.0.0.1", port)


def test_port_is_free_when_nothing_listens():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    # the socket is closed now, so nothing listens on that port

    assert not run.port_is_busy("127.0.0.1", port)


def test_second_start_opens_running_dashboard(monkeypatch, tmp_path, calls):
    """She lost the window and clicks the icon again: she gets the page, not an error."""
    monkeypatch.setattr(run, "port_is_busy", lambda host, port: True)
    monkeypatch.setattr(run, "our_app_answers", lambda url: True)

    exit_code = run.main()

    assert exit_code == 0
    assert calls["url"] == "http://127.0.0.1:8765/"
    assert "host" not in calls  # no second server
    assert "ERROR" not in log_text(tmp_path)


@contextmanager
def other_program(body):
    """Another program's web server on a free port. Gives its address."""

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/"
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("body", [b"<h1>Hello</h1>", b'{"app": "altceva"}', b"[]", b"\xff"])
def test_second_start_refuses_when_port_is_another_program(monkeypatch, tmp_path, calls, body):
    our_app_answers = run_original_check()
    with other_program(body) as url:
        monkeypatch.setattr(run, "port_is_busy", lambda host, port: True)
        monkeypatch.setattr(run, "our_app_answers", lambda _: our_app_answers(url))

        exit_code = run.main()

    assert exit_code == 1
    assert "url" not in calls
    assert "alt program" in log_text(tmp_path)


def run_original_check():
    """our_app_answers as written in run.py: the calls fixture replaces it in the module."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("run_original", run.__file__)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.our_app_answers


def test_nothing_answers_is_not_our_app():
    with socket.socket() as silent:  # takes the connection and never answers
        silent.bind(("127.0.0.1", 0))
        silent.listen()

        assert not run.our_app_answers(f"http://127.0.0.1:{silent.getsockname()[1]}/", timeout=0.3)


def test_running_app_is_recognised_and_closes_with_0(running_app):
    """0 matters: start.bat keeps the black window open on anything else."""
    process, url = running_app
    assert run.our_app_answers(url)

    with urllib.request.urlopen(urllib.request.Request(url + "inchide", method="POST")) as answer:
        assert answer.status == 200

    assert process.wait(timeout=10) == 0


def ask_to_close(url):
    with urllib.request.urlopen(urllib.request.Request(url + "inchide", method="POST")) as answer:
        assert answer.status == 200


def opened_pages(tmp_path):
    record = tmp_path / "browser.txt"
    return record.read_text().splitlines() if record.exists() else []


def test_start_while_another_copy_is_starting(monkeypatch, tmp_path, calls):
    """The other copy has not opened the port yet, so the port still looks free."""
    monkeypatch.setattr(run, "START_WAIT", 0.5)
    with automation.RunLock(tmp_path / run.START_LOCK_NAME):
        exit_code = run.main()

    assert exit_code == 1
    assert "host" not in calls  # no second server
    assert "url" not in calls
    assert "încearcă din nou" in log_text(tmp_path)


def test_real_second_start_opens_the_page_and_ends(running_app, start_app, tmp_path):
    first, url = running_app
    port = int(url.rstrip("/").rsplit(":", 1)[1])

    second = start_app(port)

    assert second.wait(timeout=15) == 0
    assert first.poll() is None
    wait_until(lambda: opened_pages(tmp_path) == [url, url])
    ask_to_close(url)
    assert first.wait(timeout=10) == 0


def test_two_starts_at_once_leave_one_app(start_app, tmp_path):
    port = free_port()
    url = f"http://127.0.0.1:{port}/"

    copies = [start_app(port, slow=True), start_app(port, slow=True)]

    wait_until(lambda: any(copy.poll() is not None for copy in copies))
    ended = [copy for copy in copies if copy.poll() is not None]
    assert [copy.returncode for copy in ended] == [0]
    wait_until(lambda: opened_pages(tmp_path) == [url, url])
    ask_to_close(url)
    assert [copy.wait(timeout=10) for copy in copies] == [0, 0]


def test_start_right_after_close_waits_for_the_old_copy(monkeypatch, tmp_path, calls):
    """The old copy needs a moment to end. The new start waits for it, then runs."""
    old_copy = automation.RunLock(tmp_path / run.START_LOCK_NAME).acquire()
    threading.Timer(0.5, old_copy.release).start()

    exit_code = run.main()

    assert exit_code == 0
    assert calls["server"].ran
