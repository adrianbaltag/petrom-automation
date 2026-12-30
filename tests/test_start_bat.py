"""start.bat can't run on the Mac, so these tests read its text. M11 tries it on Windows."""

import re
from pathlib import Path

START_BAT = Path(__file__).resolve().parent.parent / "start.bat"


def lines():
    text = START_BAT.read_bytes().decode("ascii")  # cmd shows other letters wrongly
    return [line.strip() for line in text.splitlines()]


def position(start):
    """The number of the only line that starts with this text."""
    found = [i for i, line in enumerate(lines()) if line.startswith(start)]
    assert len(found) == 1, f"{start!r} is on lines {found}"
    return found[0]


def block(label):
    """The lines from a label up to its `exit /b`."""
    start = position(label)
    rest = lines()[start:]
    return rest[: next(i for i, line in enumerate(rest) if line.startswith("exit /b")) + 1]


def test_start_bat_has_windows_line_endings():
    content = START_BAT.read_bytes()

    assert content.count(b"\r\n") > 10
    assert content.count(b"\n") == content.count(b"\r\n")


def test_start_bat_quotes_its_folder():
    assert lines()[position("cd ")] == 'cd /d "%~dp0"'
    assert sum("%~dp0" in line for line in lines()) == 1


def test_start_bat_checks_python_first():
    """It must run Python: on a new laptop the name `python` exists but only opens the Store."""
    check = position("python -c ")

    assert lines()[check + 1] == "if %errorlevel% neq 0 goto fara_python"
    assert check < position("python -m venv")
    message = " ".join(block(":fara_python"))
    assert "python.org/downloads" in message
    assert "Add python.exe to PATH" in message


def test_start_bat_marks_install_only_after_success():
    venv = position("python -m venv --clear .venv")
    install = position(r".venv\Scripts\python.exe -m pip install")
    mark = position(r"copy /y requirements.txt .venv\instalat.txt")
    done = position('set "STARE=gata"')

    # Any failed step leaves with STARE still "eroare", which shows the install error.
    assert lines()[venv - 1] == 'set "STARE=eroare"'
    assert lines()[venv + 1] == "if %errorlevel% neq 0 exit /b 1"
    assert lines()[install + 1] == "if %errorlevel% neq 0 exit /b 1"
    assert venv < install < mark < done
    after = lines()[position('9>"instalare.lock"') + 1 :]
    assert after[:3] == [
        'if "%STARE%"=="gata" goto porneste',
        'if "%STARE%"=="ocupat" goto ocupat',
        "goto fara_instalare",
    ]
    # The install is skipped only when the mark is there and matches requirements.txt.
    assert block(":e_instalat")[1].startswith(r"fc /b requirements.txt .venv\instalat.txt")
    first_check = lines().index("call :e_instalat")
    assert lines()[first_check + 1] == "if %errorlevel% equ 0 goto porneste"


def test_start_bat_second_install_waits_its_turn():
    """Two installs at once wiped each other's files on Windows (2026-12-30).

    The lock is a file Windows keeps open for the first window. The second window can't open
    it, so `:instaleaza` never runs there and STARE stays "ocupat". Windows lets go of the
    file when a window closes, so a cut install never blocks the next one.
    """
    lock = position('9>"instalare.lock"')
    assert lines()[lock] == '9>"instalare.lock" call :instaleaza'
    assert lines()[lock - 1] == 'set "STARE=ocupat"'
    assert position("python -m venv") > position(":instaleaza")  # only ever under the lock
    # Checked again under the lock: the other window may have just finished.
    start = position(":instaleaza")
    assert lines()[start + 1 : start + 3] == [
        "call :e_instalat",
        'if %errorlevel% equ 0 set "STARE=gata" & exit /b 0',
    ]
    message = " ".join(block(":ocupat"))
    assert "deja" in message and "internet" not in message


def test_start_bat_label_exists_for_every_goto():
    labels = [line[1:] for line in lines() if line.startswith(":")]
    targets = {
        match
        for line in lines()
        if not line.startswith(("rem", "echo"))
        for match in re.findall(r"(?:goto |call :)(\w+)", line)
    }

    assert len(labels) == len(set(labels))
    assert targets == set(labels)


def test_start_bat_keeps_window_open_on_error():
    run = position(r".venv\Scripts\python.exe run.py")

    assert lines()[run + 1] == "if %errorlevel% neq 0 goto oprit"
    for label in (":fara_python", ":fara_instalare", ":ocupat", ":oprit"):
        assert block(label)[-2:] == ["pause", "exit /b 1"]
