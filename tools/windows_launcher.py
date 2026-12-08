"""Bootstrap the Windows executable from sibling DLLs."""

from pathlib import Path
import sys
import tkinter as tk
from tkinter import messagebox

from bookshop.native_modules import install_windows_modules


def main():
    try:
        install_windows_modules(Path(sys.executable).resolve().parent / "modules")
        from bookshop.ui import main as run_bookshop
    except (ImportError, OSError, RuntimeError) as error:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("BookShop", str(error), parent=root)
        root.destroy()
        raise SystemExit(1) from None
    run_bookshop()


if __name__ == "__main__":
    main()
