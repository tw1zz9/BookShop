"""User guide and application information."""

from pathlib import Path
from tkinter import messagebox, ttk
import webbrowser

from . import __file__ as package_file
from .i18n import tr


GUIDE_FILE = Path(package_file).with_name("user-guide.html")


def open_local_html(path):
    try:
        return webbrowser.open(path.resolve().as_uri())
    except (OSError, webbrowser.Error):
        return False


def open_guide(parent):
    if not GUIDE_FILE.is_file():
        messagebox.showerror(
            tr('Руководство пользователя'),
            tr('Файл руководства отсутствует. Восстановите файл user-guide.html из комплекта BookShop.'),
            parent=parent,
        )
        return
    if open_local_html(GUIDE_FILE):
        return
    messagebox.showwarning(
        tr('Руководство пользователя'),
        tr('Откройте файл в браузере вручную:\n{0}').format(GUIDE_FILE),
        parent=parent,
    )


def about_page(app, item):
    page = app.page
    ttk.Label(page, text=tr(item.label), style="Title.TLabel").pack(anchor="w")
    card = ttk.Frame(page, style="Panel.TFrame", padding=(24, 19))
    card.pack(anchor="nw", pady=(15, 0))
    ttk.Label(card, text="BookShop", style="PanelTitle.TLabel").grid(
        row=0, column=0, columnspan=2, sticky="w",
    )
    ttk.Label(card, text=tr('Мелкооптовый книжный магазин'), style="PanelQuiet.TLabel").grid(
        row=1, column=0, columnspan=2, sticky="w", pady=(4, 17),
    )
    rows = (
        (tr('Назначение'), tr('Каталог, приёмка, заказы, документы и аналитика магазина')),
        (tr('Курсовая работа'), tr('Базы данных · Волков, АВТ-412')),
        (tr('Среда выполнения'), tr('Python / Tkinter · Windows и Linux')),
        (tr('Хранение данных'), "PostgreSQL"),
        (tr('Текущий сеанс'), app.store.source),
    )
    for row, (label, value) in enumerate(rows, start=2):
        ttk.Label(card, text=label, style="PanelQuiet.TLabel").grid(
            row=row, column=0, sticky="nw", padx=(0, 24), pady=5,
        )
        ttk.Label(card, text=value, style="Panel.TLabel", wraplength=510).grid(
            row=row, column=1, sticky="w", pady=5,
        )
