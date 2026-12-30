"""Build the release zip for Windows: `python make_release.py` writes it to dist/.

The guide is written as HTML and printed to PDF here, because PDFs stay out of the public repo.
The PDF also lands in dist/ on its own: she needs it before she has the zip.
Printing uses Playwright, which is installed on the development Mac only.
"""

import logging
import sys
import zipfile
from pathlib import Path

from petrom_dashboard import __version__

PROJECT_ROOT = Path(__file__).resolve().parent
TOP_FOLDER = "PetromDashboard"
GUIDE_HTML = PROJECT_ROOT / "guide" / "cum-sa-pornesti.html"
GUIDE_PDF_NAME = "CUM-SA-PORNESTI.pdf"

# Only what is named here goes in, so a stray database or invoice can never slip out.
TOP_FILES = ("start.bat", "run.py", "requirements.txt")
PACKAGE_PATTERNS = ("*.py", "static/*.css", "static/*.js", "templates/*.html")

logger = logging.getLogger(__name__)


def print_guide_to_pdf(pdf_file):
    """Print the guide with a hidden browser."""
    from playwright.sync_api import sync_playwright  # development only, not in requirements.txt

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.goto(GUIDE_HTML.as_uri())
        page.pdf(path=str(pdf_file), prefer_css_page_size=True, print_background=True)
        browser.close()


def build_zip(out_dir, root=PROJECT_ROOT, print_guide=print_guide_to_pdf):
    """Write the guide's PDF and the zip to out_dir. Returns the zip's path."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    guide_pdf = out_dir / GUIDE_PDF_NAME
    print_guide(guide_pdf)

    package = root / "petrom_dashboard"
    files = [root / name for name in TOP_FILES]
    for pattern in PACKAGE_PATTERNS:
        files.extend(sorted(package.glob(pattern)))

    zip_file = out_dir / f"{TOP_FOLDER}-{__version__}.zip"
    with zipfile.ZipFile(zip_file, "w", zipfile.ZIP_DEFLATED) as archive:
        for file in files:
            archive.write(file, f"{TOP_FOLDER}/{file.relative_to(root).as_posix()}")
        archive.write(guide_pdf, f"{TOP_FOLDER}/{GUIDE_PDF_NAME}")
    logger.info("Wrote %s (%d files)", zip_file, len(files) + 1)
    return zip_file


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        build_zip(PROJECT_ROOT / "dist")
    except Exception:
        logger.exception("Could not build the release zip")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
