"""Compile BookShop's Windows modules and their named exports."""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import platform
import subprocess
import sys
import sysconfig


PROJECT = Path(__file__).resolve().parents[1]


def build_module(name, entries, compiler, generated, output):
    source = PROJECT / "bookshop" / f"{name}.py"
    compiled_source = generated / f"{name}.c"
    subprocess.run([
        sys.executable, "-m", "cython", "-3", "-X", "annotation_typing=False",
        "--module-name", f"bookshop.{name}", "-o", str(compiled_source), str(source),
    ], check=True, cwd=PROJECT)
    sources = [compiled_source]
    if entries:
        exports = generated / f"{name}_exports.c"
        rows = ['#include "dll_entry.h"']
        rows.extend(f'BOOKSHOP_ENTRY({symbol}, "{entry}")' for symbol, entry in entries)
        exports.write_text("\n".join(rows) + "\n", encoding="ascii")
        sources.append(exports)

    include = Path(sysconfig.get_path("include"))
    python_library = Path(sys.base_prefix) / "libs" / f"python{sys.version_info.major}{sys.version_info.minor}.lib"
    if not python_library.is_file():
        raise FileNotFoundError(python_library)
    target = output / f"{name}.dll"
    subprocess.run([
        compiler, "-shared", "-O1", "-g0",
        "-I", include, "-I", PROJECT / "tools", *sources, python_library, "-o", target,
    ], check=True, cwd=PROJECT)
    return target.name


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--clang", required=True, type=Path)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    options = parser.parse_args()
    if sys.platform != "win32" or platform.machine().lower() not in ("amd64", "x86_64"):
        parser.error("Use 64-bit CPython on Windows.")
    sys.path.insert(0, str(PROJECT))
    from bookshop.native_modules import NATIVE_NAMES
    from bookshop.screens import SCREENS

    exports = defaultdict(set)
    for screen in SCREENS.values():
        exports[screen.module_name.rsplit(".", 1)[1]].add((screen.export_name, screen.entry_point))
    work = options.work.resolve()
    output = options.output.resolve()
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    compiler = options.clang.resolve()
    # Check the compiler and Python import library before compiling the other modules.
    print(build_module("activity_ui", sorted(exports["activity_ui"]), compiler, work, output), flush=True)
    pending = sorted(NATIVE_NAMES - {"activity_ui"})
    with ThreadPoolExecutor(max_workers=4) as workers:
        builds = [workers.submit(build_module, name, sorted(exports[name]), compiler, work, output)
                  for name in pending]
        for result in builds:
            print(result.result(), flush=True)


if __name__ == "__main__":
    main()
