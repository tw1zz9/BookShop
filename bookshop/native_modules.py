"""Load the Windows release's first-party modules and their exported GUI entry points."""

import ctypes
from importlib import import_module
from importlib.abc import MetaPathFinder
from importlib.machinery import ExtensionFileLoader
from importlib.util import spec_from_file_location
from pathlib import Path
import sys


NATIVE_NAMES = frozenset({
    "account", "activity", "activity_ui", "analytics_data", "analytics_ui", "catalog_refs",
    "catalog_refs_ui", "catalog_ui", "charts", "clients", "clients_ui", "commerce",
    "documents_ui", "editors", "english", "help_ui", "i18n", "orders_ui", "original_tables",
    "original_tables_ui", "personnel",
    "personnel_ui", "preferences", "printing", "reports", "settings_ui", "storage",
    "styles", "warehouse", "warehouse_ui", "widgets",
})


def library_name(module_name):
    package, _, leaf = module_name.rpartition(".")
    if package != "bookshop" or leaf not in NATIVE_NAMES:
        raise ValueError(f"Модуль не зарегистрирован: {module_name}")
    return leaf + ".dll"


class WindowsModules(MetaPathFinder):
    def __init__(self, directory):
        self.directory = directory.resolve()
        self.libraries = {}
        self.functions = {}
        self.get_proc_address = ctypes.WinDLL("kernel32", use_last_error=True).GetProcAddress
        self.get_proc_address.argtypes = (ctypes.c_void_p, ctypes.c_char_p)
        self.get_proc_address.restype = ctypes.c_void_p

    def find_spec(self, fullname, path=None, target=None):
        package, _, leaf = fullname.rpartition(".")
        if package != "bookshop" or leaf not in NATIVE_NAMES:
            return None
        file = self.directory / library_name(fullname)
        if not file.is_file():
            raise ImportError(f"Отсутствует библиотека {file.name} в папке modules.")
        loader = ExtensionFileLoader(fullname, str(file))
        return spec_from_file_location(fullname, str(file), loader=loader)

    def call(self, module, file_name, export_name, args):
        full_path = self.directory / file_name
        if Path(module.__file__).resolve() != full_path:
            raise ImportError(f"Точка входа не принадлежит библиотеке {file_name}.")
        key = (file_name, export_name)
        if key not in self.functions:
            if file_name not in self.libraries:
                # PyDLL opens the absolute DLL path without releasing the GIL for Python C API calls.
                self.libraries[file_name] = ctypes.PyDLL(str(full_path))
            address = self.get_proc_address(self.libraries[file_name]._handle, export_name.encode("ascii"))
            if not address:
                raise ImportError(f"В {file_name} отсутствует экспорт {export_name}.")
            signature = ctypes.PYFUNCTYPE(ctypes.c_int, ctypes.py_object, ctypes.py_object)
            self.functions[key] = signature(address)
        result = self.functions[key](module, args)
        if result:
            raise RuntimeError(f"Вызов {export_name} из {file_name} завершился с кодом {result}.")


_windows_modules = None


def install_windows_modules(directory):
    global _windows_modules
    if not directory.is_dir():
        raise ImportError("Распакуйте папку modules рядом с BookShop.exe.")
    preloaded = set(sys.modules).intersection(f"bookshop.{name}" for name in NATIVE_NAMES)
    if preloaded:
        raise RuntimeError("Модули BookShop загружены до подключения каталога DLL.")
    _windows_modules = WindowsModules(directory)
    sys.meta_path.insert(0, _windows_modules)


def invoke(module_name, entry_point, args):
    module = import_module(module_name)
    if _windows_modules is None:
        getattr(module, entry_point)(*args)
        return
    _windows_modules.call(module, library_name(module_name), f"BookShop_{entry_point}", args)
