"""Shared Tk helpers and checks for unauthenticated startup."""

import gc
from tempfile import TemporaryDirectory
import time
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

from bookshop.commerce import UserError
from bookshop.ui import Bookshop


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


class LoginChecks(unittest.TestCase):
    def setUp(self):
        if gc.isenabled():
            gc.disable()
            self.addCleanup(gc.enable)
        self.profile = TemporaryDirectory()
        self.addCleanup(self.profile.cleanup)
        settings = patch.dict("os.environ", BOOKSHOP_CONFIG_DIR=self.profile.name)
        settings.start()
        self.addCleanup(settings.stop)
        self.root = tk.Tk()
        self.app = Bookshop(self.root)
        self.root.update()

    def tearDown(self):
        self.settle()
        self.app.close()
        gc.collect()

    def settle(self):
        deadline = time.monotonic() + 8
        while self.app.future is not None:
            self.root.update()
            self.assertLess(time.monotonic(), deadline, self.app.status.get())
            time.sleep(.025)
        self.root.update()

    def widget(self, kind, text=None, parent=None):
        parent = self.app.page if parent is None else parent
        return next(w for w in descendants(parent) if isinstance(w, kind)
                    and (text is None or w.cget("text") == text))

    def page(self, code):
        self.app.open_page(next(item for item in self.app.menu if item.code == code))
        self.settle()
        self.assertEqual(self.app.active_code, code)

    def test_startup_offers_only_login_and_connection(self):
        controls = {widget.cget("text") for widget in descendants(self.root)
                    if isinstance(widget, ttk.Button)}
        self.assertEqual(controls, {"Войти", "Подключение PostgreSQL"})
        self.assertIsNone(self.app.store)
        self.assertFalse(self.app.menu)

    def test_empty_and_rejected_logins_keep_data_closed(self):
        enter = self.widget(ttk.Button, "Войти", self.root)
        with patch("bookshop.ui.PostgresStore", side_effect=UserError("Вход не выполнен.")) as connect:
            enter.invoke()
            connect.assert_not_called()
            fields = [widget for widget in descendants(self.root)
                      if isinstance(widget, ttk.Entry) and widget.winfo_ismapped()]
            fields[0].insert(0, "shop_owner")
            fields[1].insert(0, "incorrect-password")
            enter.invoke()
            self.settle()
            connect.assert_called_once()
        self.assertIsNone(self.app.store)
        self.assertFalse(self.app.menu)
