"""Start the dashboard: start.bat runs this file.

It starts the web server on this computer only, then opens the dashboard in the browser. If the
dashboard already runs, it only opens the browser.
"""

import _thread
import http.client
import json
import logging
import signal
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

from waitress.server import create_server

from petrom_dashboard import APP_ID, create_app
from petrom_dashboard.automation import AlreadyRunning, RunLock

HOST = "127.0.0.1"  # this computer only: nobody else on the Wi-Fi can open the dashboard
PORT = 8765

# Held in the data folder for as long as the app runs, so only one copy can start. The port alone
# is not enough: two quick starts can both find it free, and Windows can let both use it.
START_LOCK_NAME = "pornire.lock"
START_WAIT = 20  # seconds: how long a start waits for another copy to open or to end

logger = logging.getLogger(__name__)

PORT_TAKEN_MESSAGE = (
    "Dashboard-ul nu a putut porni: portul %s este ocupat de alt program. "
    "Repornește laptopul și încearcă din nou."
)
OTHER_COPY_MESSAGE = (
    "Dashboard-ul nu a putut porni: altă copie a lui tocmai pornește sau se închide. "
    "Așteaptă un minut și încearcă din nou. Dacă nu merge, repornește laptopul."
)


def port_is_busy(host, port):
    """Knock on the port: True if something already answers there.

    Needed because on Windows the server can quietly share a busy port instead of failing.
    """
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:  # refused or timed out: nothing is listening
        return False


def our_app_answers(url, timeout=3):
    """True if the program on our port is this dashboard, not another program."""
    # No proxy: a proxy set in Windows must not get between the app and itself.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(url + "viu", timeout=timeout) as answer:
            body = json.loads(answer.read(1000))
    except (OSError, ValueError, http.client.HTTPException) as err:
        logger.info("Port in use, but not by this dashboard: %r", err)
        return False
    return isinstance(body, dict) and body.get("app") == APP_ID


def stop_server_soon():
    """Stop the server half a second from now, so the page still gets its answer.

    interrupt_main does what Ctrl+C does: the server ends normally and main() returns 0.
    """
    threading.Timer(0.5, _thread.interrupt_main).start()


def open_browser_later(url):
    """Open the browser one second from now, once the server is ready to answer."""
    threading.Timer(1.0, webbrowser.open, args=[url]).start()


def claim_start(lock_file, url):
    """Make this the only running copy. Returns the held lock, or None if a copy already answers.

    Another copy that is still starting or ending is waited for. Raises AlreadyRunning if it
    neither answers nor ends within START_WAIT seconds.
    """
    deadline = time.monotonic() + START_WAIT
    while True:
        if port_is_busy(HOST, PORT) and our_app_answers(url):
            return None
        try:
            return RunLock(lock_file, wait_seconds=1).acquire()
        except AlreadyRunning:
            if time.monotonic() >= deadline:
                raise


def main():
    """Start the server. Returns 0 when it stops normally or already runs, 1 on failure."""
    app = create_app({"STOP_APP": stop_server_soon})
    url = f"http://{HOST}:{PORT}/"
    try:
        start_lock = claim_start(Path(app.config["DATA_DIR"]) / START_LOCK_NAME, url)
    except AlreadyRunning:
        logger.error("Could not start: another copy holds %s", START_LOCK_NAME)
        logger.error(OTHER_COPY_MESSAGE)
        return 1
    if start_lock is None:
        logger.info("Already running: opening the browser only")
        open_browser_later(url)
        return 0
    try:
        return serve(app, url)
    finally:
        start_lock.release()


def serve(app, url):
    """Open the port, then the browser, and answer the page until the app is closed."""
    if port_is_busy(HOST, PORT):
        logger.error("Could not start: something already listens on port %s", PORT)
        logger.error(PORT_TAKEN_MESSAGE, PORT)
        return 1
    try:
        # Backup check: create_server claims the port now, so a busy port fails here on Mac.
        server = create_server(app, host=HOST, port=PORT)
    except OSError:
        logger.exception("Could not start the server on port %s (already in use?)", PORT)
        logger.error(PORT_TAKEN_MESSAGE, PORT)
        return 1
    logger.info("Dashboard running at %s", url)
    open_browser_later(url)
    # Ctrl+C can be switched off by whoever started us; stop_server_soon needs it on.
    signal.signal(signal.SIGINT, signal.default_int_handler)
    server.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
