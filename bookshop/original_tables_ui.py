"""Browse the source schema and jump to the screens that manage its records."""

import tkinter as tk
from tkinter import ttk

from .i18n import tr
from .original_tables import LINKS, PAGE_SIZE
from .reports import format_cell


WORKSPACES = {
    "Автор": "authors", "Автор - Книга": "catalog", "Банк": "banks", "Город": "cities",
    "Должность": "positions", "Жанр": "genres", "Заказ": "orders", "Заказ - Экземпляр": "orders",
    "Заказчик": "clients", "Запись в трудовой книжке": "work_records", "Издательство": "publishers",
    "Квалификация": "qualifications", "Книга": "catalog", "Поставка": "receipts",
    "Поставщик": "suppliers", "Профессия": "professions", "Сотрудник": "employees",
    "Специальность": "specialties", "Структура подразделения": "departments",
    "Улица": "streets", "Физическое лицо": "clients", "Экземпляр книги": "copies",
    "Юридическое лицо": "clients",
}


class OriginalTables:
    def __init__(self, app, item):
        self.app, self.section = app, item.handler
        self.table = tk.StringVar(value=LINKS.get(self.section, ("",))[0])
        self.offset, self.sort, self.reverse = 0, None, False
        self.search = tk.StringVar()
        self.rows, self.columns = {}, ()
        self.note = tk.StringVar()
        page = app.page
        ttk.Label(page, text=tr(item.label), style="Title.TLabel").pack(anchor="w", pady=(0, 10))
        bar = ttk.Frame(page)
        bar.pack(fill="x", pady=(0, 8))
        if self.section == "original_tables":
            self.picker = ttk.Combobox(bar, textvariable=self.table, state="readonly", width=31)
            self.picker.pack(side="left", padx=(0, 6))
            self.picker.bind("<<ComboboxSelected>>", self.change_table)
        find = ttk.Entry(bar, textvariable=self.search, width=28)
        find.pack(side="left", padx=(0, 6))
        app.search_field = find
        find.bind("<Return>", self.search_rows)
        ttk.Button(bar, text=tr("Найти"), command=self.search_rows).pack(side="left", padx=(0, 6))
        self.work = ttk.Button(bar, text=tr("Открыть рабочий раздел"), command=self.open_workspace)
        self.work.pack(side="right")
        ttk.Label(page, textvariable=self.note, style="Quiet.TLabel").pack(anchor="w", pady=(0, 6))
        footer = ttk.Frame(page)
        footer.pack(side="bottom", fill="x", pady=(6, 0))
        self.prev = ttk.Button(footer, text=tr("Назад"), command=lambda: self.turn_page(-PAGE_SIZE))
        self.next = ttk.Button(footer, text=tr("Далее"), command=lambda: self.turn_page(PAGE_SIZE))
        self.prev.pack(side="left", padx=(0, 6))
        self.next.pack(side="left")
        self.prev.state(["disabled"])
        self.next.state(["disabled"])
        box = ttk.Frame(page)
        box.pack(fill="both", expand=True)
        box.columnconfigure(0, weight=1)
        box.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(box, show="headings")
        self.tree.grid(row=0, column=0, sticky="nsew")
        for orient, placement, axis in (("vertical", (0, 1, "ns"), "y"),
                                        ("horizontal", (1, 0, "ew"), "x")):
            view = self.tree.yview if axis == "y" else self.tree.xview
            scroll = ttk.Scrollbar(box, orient=orient, command=view)
            row, col, sticky = placement
            scroll.grid(row=row, column=col, sticky=sticky)
            self.tree.configure(**{axis + "scrollcommand": scroll.set})
        if self.section == "original_tables":
            app.run(app.store.original_table_names, self.show_tables, self.note.set)
        else:
            self.change_table()

    def show_tables(self, names):
        self.picker.configure(values=names)
        if names:
            self.picker.current(0)
            self.change_table()
        else:
            self.note.set(tr("Нет таблиц, доступных для просмотра."))

    def workspace(self):
        key = WORKSPACES.get(self.table.get())
        return next((item for item in self.app.menu if item.code == key), None)

    def open_workspace(self):
        item = self.workspace()
        if item:
            selected = self.tree.selection()
            row = self.rows.get(selected[0]) if selected else None
            column = {"catalog": "Книга_ID", "orders": "Заказ_ID"}.get(item.code)
            record_id = row[self.columns.index(column)] if row and column in self.columns else None
            self.app.open_page(item, record_id)

    def change_table(self, _event=None):
        self.sort, self.reverse = None, False
        self.work.state(["!disabled" if self.workspace() else "disabled"])
        self.search_rows()

    def search_rows(self, _event=None):
        if not self.app.future:
            self.offset = 0
            self.load()

    def turn_page(self, step):
        if not self.app.future:
            self.offset += step
            self.load()

    def order_by(self, column):
        if not self.app.future:
            self.reverse = not self.reverse if self.sort == column else False
            self.sort = column
            self.search_rows()

    def load(self):
        args = (self.section, self.table.get(), self.search.get().strip(), self.offset, self.sort, self.reverse)
        self.app.run(lambda: self.app.store.original_table(*args), self.render, self.note.set)

    def render(self, result):
        columns, rows = result
        self.columns, self.rows = columns, {}
        self.tree.delete(*self.tree.get_children())
        keys = list(range(len(columns)))
        self.tree.configure(columns=keys)
        for i, title in enumerate(columns):
            mark = (" ▼" if self.reverse else " ▲") if self.sort == title else ""
            self.tree.heading(i, text=title + mark, command=lambda name=title: self.order_by(name))
            self.tree.column(i, width=max(105, min(275, len(title) * 9 + 32)), stretch=False, anchor="w")
        for row in rows[:PAGE_SIZE]:
            key = self.tree.insert("", "end", values=[format_cell(value) for value in row])
            self.rows[key] = row
        self.prev.state(["!disabled" if self.offset else "disabled"])
        self.next.state(["!disabled" if len(rows) > PAGE_SIZE else "disabled"])
        self.note.set(tr("{0} · страница {1}").format(self.table.get(), self.offset // PAGE_SIZE + 1))
