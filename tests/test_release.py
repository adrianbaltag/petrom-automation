"""The release zip: what goes in, what stays out, and where it lands when extracted."""

import importlib.util
import zipfile
from pathlib import Path

import pytest

import make_release
import petrom_dashboard
from petrom_dashboard import setari

APP_FILES = {
    "start.bat": "@echo off\r\n",
    "run.py": "",
    "requirements.txt": "flask==3.1.3\n",
    "petrom_dashboard/__init__.py": "",
    "petrom_dashboard/static/style.css": "",
    "petrom_dashboard/static/common.js": "",
    "petrom_dashboard/templates/index.html": "",
}
STRAY_FILES = [
    "petrom.db",
    "Factura_12.pdf",
    ".env",
    "CLAUDE.md",
    "make_release.py",
    "samples/factura.pdf",
    "data/petrom.db",
    "data/logs/petrom.log",
    "tests/test_app.py",
    ".venv/lib/flask.py",
    "petrom_dashboard/petrom.db",
    "petrom_dashboard/Factura_13.pdf",
    "petrom_dashboard/petrom.log",
    "petrom_dashboard/__pycache__/db.cpython-313.pyc",
    "petrom_dashboard/samples/exemplu.py",
    "petrom_dashboard/data/exemplu.py",
]


def fake_guide(pdf_file):
    """Stands in for the browser that prints the guide."""
    pdf_file.write_bytes(b"%PDF-fake guide")


def make_project(root):
    for name, text in {**APP_FILES, **dict.fromkeys(STRAY_FILES, "x")}.items():
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
    return root


@pytest.fixture()
def real_zip(tmp_path):
    """The zip of the real project, with only the guide's PDF faked."""
    return make_release.build_zip(tmp_path / "dist", print_guide=fake_guide)


def names_in(zip_file):
    with zipfile.ZipFile(zip_file) as archive:
        return archive.namelist()


def test_zip_has_only_app_files(tmp_path):
    project = make_project(tmp_path / "project")

    zip_file = make_release.build_zip(tmp_path / "dist", root=project, print_guide=fake_guide)

    expected = {f"PetromDashboard/{name}" for name in APP_FILES}
    assert set(names_in(zip_file)) == expected | {"PetromDashboard/CUM-SA-PORNESTI.pdf"}


def test_zip_has_one_top_folder(real_zip):
    names = names_in(real_zip)

    assert {name.split("/")[0] for name in names} == {"PetromDashboard"}
    assert "PetromDashboard/start.bat" in names
    assert "PetromDashboard/petrom_dashboard/templates/setari.html" in names


def test_zip_name_has_version(real_zip):
    assert real_zip.name == "PetromDashboard-1.0.0.zip"


def test_version_is_1_0_0(client):
    assert petrom_dashboard.__version__ == "1.0.0"
    assert "Versiunea 1.0.0" in client.get("/setari").get_data(as_text=True)


def test_app_folder_guard_covers_whole_zip_folder(real_zip, tmp_path):
    """An update deletes the extracted folder, so no invoice folder may sit anywhere in it."""
    with zipfile.ZipFile(real_zip) as archive:
        archive.extractall(tmp_path / "C")
    extracted = tmp_path / "C" / "PetromDashboard"
    app_dir = project_root_of(extracted)
    boxes = {
        "noi": str(extracted / "Facturi-noi"),
        "procesate": str(extracted),
        "erori": str(extracted / "petrom_dashboard" / "Facturi-erori"),
    }

    results = setari.check_folders(boxes, app_dir)

    assert [r.mesaj for r in results] == [setari.IN_APP_FOLDER] * 3


def project_root_of(extracted: Path):
    """PROJECT_ROOT as the extracted copy of the app works it out."""
    spec = importlib.util.spec_from_file_location(
        "extracted_paths", extracted / "petrom_dashboard" / "paths.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.PROJECT_ROOT
