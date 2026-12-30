"""start.bat can't run on the Mac, so these tests read its text. M11 tries it on Windows."""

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

    assert lines()[venv + 1] == "if %errorlevel% neq 0 goto fara_instalare"
    assert lines()[install + 1] == "if %errorlevel% neq 0 goto fara_instalare"
    assert venv < install < mark
    # The install is skipped only when the mark is there and matches requirements.txt.
    skip = position(r"fc /b requirements.txt .venv\instalat.txt")
    assert lines()[skip + 1] == "if %errorlevel% equ 0 goto porneste"
    assert skip < venv


def test_start_bat_keeps_window_open_on_error():
    run = position(r".venv\Scripts\python.exe run.py")

    assert lines()[run + 1] == "if %errorlevel% neq 0 goto oprit"
    for label in (":fara_python", ":fara_instalare", ":oprit"):
        assert block(label)[-2:] == ["pause", "exit /b 1"]
