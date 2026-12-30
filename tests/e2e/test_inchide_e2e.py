"""The Închide aplicația button, in a real browser against the real run.py."""

import json

import pytest
from playwright.sync_api import expect

RUN_WITH_PROBLEMS = {
    "ok": True,
    "mesaj": "2 PDF-uri: 1 adăugată, 1 eroare",
    "total": 2,
    "adaugate": ["alfa.pdf"],
    "erori": [{"fisier": "stricat.pdf", "motiv": "PDF deteriorat"}],
    "mutate": [],
    "note": ["alfa.pdf: salvată, dar nu am putut-o muta"],
}


def test_close_button_stops_the_app(page, running_app):
    process, url = running_app
    page.goto(url)

    page.get_by_role("button", name="Închide aplicația").click()

    expect(page.get_by_role("dialog")).to_contain_text("Aplicația este închisă")
    assert process.wait(timeout=10) == 0
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    expect(page.get_by_role("dialog")).to_be_visible()  # the page behind it is dead


def test_failed_close_keeps_the_page_working(page, live_url):
    page.goto(live_url)

    page.get_by_role("button", name="Închide aplicația").click()

    expect(page.locator("#rezultat")).to_contain_text("fereastra neagră")
    expect(page.get_by_role("button", name="Închide aplicația")).to_be_enabled()


@pytest.mark.parametrize("first", ["ruleaza", "inchide"])
def test_closed_window_shows_what_the_run_could_not_do(page, live_url, first):
    """Closed during a run: the window covers the page, so the problems must be in it.

    The two answers leave the server at almost the same time, so either can come first.
    """
    held = {}
    page.route("**/ruleaza", lambda route: held.update(ruleaza=route))
    page.route("**/inchide", lambda route: held.update(inchide=route))
    page.goto(live_url)
    page.get_by_role("button", name="Rulează automatizarea").click()
    page.get_by_role("button", name="Închide aplicația").click()
    for _ in range(100):  # up to 5 s for both requests to arrive
        if len(held) == 2:
            break
        page.wait_for_timeout(50)

    answers = {"ruleaza": RUN_WITH_PROBLEMS, "inchide": {"ok": True}}
    for name in sorted(answers, key=lambda name: name != first):
        held[name].fulfill(content_type="application/json", body=json.dumps(answers[name]))
        page.wait_for_timeout(200)

    window = page.get_by_role("dialog")
    expect(window).to_contain_text("Aplicația este închisă")
    expect(window).to_contain_text("2 PDF-uri: 1 adăugată, 1 eroare")
    expect(window).to_contain_text("stricat.pdf: PDF deteriorat")
    expect(window).to_contain_text("alfa.pdf: salvată, dar nu am putut-o muta")


def test_closed_window_without_a_run_shows_no_run(page, running_app):
    page.goto(running_app[1])

    page.get_by_role("button", name="Închide aplicația").click()

    expect(page.get_by_role("dialog")).to_contain_text("Aplicația este închisă")
    expect(page.locator("#inchis-rulare")).to_be_hidden()
