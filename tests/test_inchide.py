"""Închide aplicația: the page's button stops the app, but never in the middle of a run."""

import threading

import pytest

from petrom_dashboard import automation, create_app


@pytest.fixture()
def stopped():
    return threading.Event()


@pytest.fixture()
def client(data_dir, stopped):
    app = create_app({"TESTING": True, "DATA_DIR": data_dir, "STOP_APP": stopped.set})
    return app.test_client()


def test_close_stops_the_app(client, stopped):
    answer = client.post("/inchide")

    assert answer.get_json()["ok"] is True
    assert stopped.is_set()


def test_close_waits_for_a_run(client, stopped, data_dir):
    answers = []
    closing = threading.Thread(target=lambda: answers.append(client.post("/inchide")))
    with automation.RunLock(data_dir / automation.LOCK_FILE_NAME):  # a run is going on
        closing.start()
        assert not stopped.wait(timeout=0.7)
        assert not answers

    closing.join(timeout=5)
    assert stopped.is_set()
    assert answers[0].get_json()["ok"] is True


def test_no_run_starts_once_closing(client, data_dir):
    client.post("/inchide")

    answer = client.post("/ruleaza")

    assert answer.status_code == 409


def test_other_websites_cannot_close_the_app(client, stopped):
    answer = client.post("/inchide", headers={"Origin": "https://example.com"})

    assert answer.status_code == 403
    assert not stopped.is_set()


def test_close_says_so_when_it_cannot_stop(data_dir):
    client = create_app({"TESTING": True, "DATA_DIR": data_dir}).test_client()

    answer = client.post("/inchide")

    assert answer.status_code == 500
    assert "fereastra neagră" in answer.get_json()["mesaj"]


def test_close_gives_up_when_a_run_never_ends(data_dir, stopped):
    app = create_app(
        {"TESTING": True, "DATA_DIR": data_dir, "STOP_APP": stopped.set, "CLOSE_WAIT": 0.5}
    )
    client = app.test_client()
    with automation.RunLock(data_dir / automation.LOCK_FILE_NAME):  # a run that hangs
        answers = []
        closing = threading.Thread(
            target=lambda: answers.append(client.post("/inchide")), daemon=True
        )
        closing.start()
        closing.join(timeout=5)
        assert answers, "the page was left waiting"

    assert answers[0].status_code == 409
    message = answers[0].get_json()["mesaj"]
    assert "încă rulează" in message
    assert "încearcă din nou" in message and "fereastra neagră" in message  # what she can do
    assert not stopped.is_set()
    log = (data_dir / "logs" / "petrom.log").read_text(encoding="utf-8")
    assert "Closing waits" in log
    assert "Not closed" in log

    # The app still works: the next try closes it.
    assert client.post("/inchide").get_json()["ok"] is True
    assert stopped.is_set()


def test_second_close_gets_the_same_answer_at_once(data_dir):
    stops = []
    app = create_app({"TESTING": True, "DATA_DIR": data_dir, "STOP_APP": lambda: stops.append(1)})
    answers = []

    def close():
        answers.append(app.test_client().post("/inchide").get_json())

    tabs = [threading.Thread(target=close, daemon=True) for _ in range(2)]
    with automation.RunLock(data_dir / automation.LOCK_FILE_NAME):  # both wait for this run
        for tab in tabs:
            tab.start()
    for tab in tabs:
        tab.join(timeout=2)

    assert answers == [{"ok": True}, {"ok": True}]
    assert stops == [1]  # a second Ctrl+C would cut the normal ending short
