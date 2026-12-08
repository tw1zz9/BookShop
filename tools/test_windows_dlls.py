"""Exercise the BookShop GUI with first-party code loaded from the built DLLs."""

import argparse
from ctypes import PyDLL
from pathlib import Path
import sys
import unittest


PROJECT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("modules", type=Path)
    options = parser.parse_args()
    sys.path.insert(0, str(PROJECT))
    from bookshop import native_modules
    native_modules.install_windows_modules(options.modules.resolve())
    from bookshop.screens import SCREENS

    suite = unittest.defaultTestLoader.discover(str(PROJECT / "tests"))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        return 1
    loader = native_modules._windows_modules
    expected = {(screen.dll_name, screen.export_name) for screen in SCREENS.values()}
    for name in native_modules.NATIVE_NAMES:
        module = native_modules.import_module(f"bookshop.{name}")
        if Path(module.__file__).resolve() != loader.directory / f"{name}.dll":
            print(f"Module did not load from its DLL: {name}", file=sys.stderr)
            return 1
    for filename, export in sorted(expected):
        if not hasattr(PyDLL(str(loader.directory / filename)), export):
            print(f"Missing export: {filename}!{export}", file=sys.stderr)
            return 1
    print(f"Loaded {len(native_modules.NATIVE_NAMES)} DLLs and checked {len(expected)} exports.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
