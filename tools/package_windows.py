"""Package the Windows bootstrap executable; first-party DLLs remain next to it."""

import argparse
from importlib.util import find_spec
from pathlib import Path
import sys

import PyInstaller.__main__


PROJECT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--work", required=True, type=Path)
    options = parser.parse_args()
    if sys.platform != "win32":
        parser.error("Build the Windows executable on Windows.")
    sys.path.insert(0, str(PROJECT))
    from bookshop.native_modules import NATIVE_NAMES

    output = options.output.resolve()
    work = options.work.resolve()
    missing = sorted(name for name in NATIVE_NAMES if not (output / "modules" / f"{name}.dll").is_file())
    if missing:
        parser.error("Build the module DLLs first. Missing: " + ", ".join(missing))

    driver = find_spec("psycopg_binary")
    if driver is None or driver.origin is None:
        parser.error("Install psycopg[binary] from requirements.txt.")
    packages = Path(driver.origin).resolve().parents[1]
    flags = [
        "--noconfirm", "--onefile", "--windowed", "--name", "BookShop",
        "--distpath", str(output), "--workpath", str(work), "--specpath", str(work),
        "--paths", str(PROJECT), "--paths", str(packages),
        "--collect-all", "psycopg", "--collect-all", "psycopg_binary",
        "--add-data", f"{PROJECT / 'bookshop/user-guide.html'};bookshop",
    ]
    driver_libraries = packages / "psycopg_binary.libs"
    if driver_libraries.is_dir():
        flags.extend(["--add-data", f"{driver_libraries};psycopg_binary.libs"])
    for name in sorted(NATIVE_NAMES):
        flags.extend(["--exclude-module", f"bookshop.{name}"])
    # PyInstaller cannot discover imports inside external binary modules.
    for name in (
        "html", "sqlite3", "webbrowser", "tkinter.filedialog", "tkinter.font",
        "openpyxl", "PIL.ImageDraw", "PIL.ImageFont", "PIL.ImageTk",
        "PIL.PdfImagePlugin", "PIL.JpegImagePlugin", "PIL.PngImagePlugin",
    ):
        flags.extend(["--hidden-import", name])
    PyInstaller.__main__.run([*flags, str(PROJECT / "tools/windows_launcher.py")])


if __name__ == "__main__":
    main()
