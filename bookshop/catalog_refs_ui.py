"""Common reference tables and the book-author picker."""

from collections import Counter
import tkinter as tk
from tkinter import messagebox, ttk

from .i18n import tr
from . import styles
from .catalog_refs import REFERENCES
from .editors import EditForm, bounded_text, optional_text


AUTHOR_COLUMNS = (
    ("family", "Фамилия", 237, True, "w"),
    ("given", "Имя", 185, True, "w"),
    ("middle", "Отчество", 209, True, "w"),
)
NAME_COLUMNS = (("name", "Наименование", 420, True, "w"),)


class ReferencePage:
    def __init__(self, app, item, grid_type, contains):
        self.app, self.item, self.contains = app, item, contains
        self.is_author = item.handler == "authors"
        self.rows = []
        self.query = tk.StringVar()
        page = app.page
        ttk.Label(page, text=tr(item.label), style="Title.TLabel").pack(anchor="w")
        bar = ttk.Frame(page, padding=(0, 13, 0, 12))
        bar.pack(fill="x")
        search = ttk.Entry(bar, width=29, textvariable=self.query)
        search.pack(side="left")
        app.search_field = search
        ttk.Label(bar, text=tr('Поиск по справочнику'), style="Quiet.TLabel").pack(side="left", padx=(8, 12))
        ttk.Button(bar, text=tr('Обновить'), command=self.load).pack(side="right")
        ttk.Button(bar, text=tr('Печать'), width=0,
                   command=lambda: app.print_reference(item, self.grid)).pack(side="right", padx=(0, 7))
        actions = ttk.Frame(bar)
        actions.pack(side="right", padx=(0, 8))
        self.actions = []
        if item.can_create:
            ttk.Button(actions, text=tr('Добавить автора') if self.is_author else tr('Добавить'),
                       command=lambda: self.edit(None), style="Primary.TButton").pack(side="left")
        for allowed, title, callback in (
            (item.can_update, tr('Изменить'), lambda: self.edit(self.grid.selected())),
            (item.can_delete, tr('Удалить'), self.remove),
        ):
            if allowed:
                button = ttk.Button(actions, text=title, command=callback)
                button.pack(side="left", padx=(7, 0))
                self.actions.append(button)
        self.grid = grid_type(page, AUTHOR_COLUMNS if self.is_author else NAME_COLUMNS)
        self.grid.on_pick = self.select
        self.query.trace_add("write", self.filter)
        self.select(None)
        search.focus_set()
        self.load()

    def select(self, row):
        for button in self.actions:
            button.state(["!disabled" if row else "disabled"])

    def load(self, selected=None):
        store = self.app.store
        action = store.authors if self.is_author else lambda: store.references(self.item.handler)

        def done(rows):
            self.rows = rows
            self.filter()
            if selected is not None and self.grid.tree.exists(str(selected)):
                self.grid.tree.selection_set(str(selected))
                self.grid.tree.see(str(selected))

        self.app.run(action, done)

    def cells(self, row):
        if self.is_author:
            return row.family, row.given, row.middle or ""
        return (row.name,)

    def filter(self, *_):
        values = [row for row in self.rows if self.contains(self.cells(row), self.query.get())]
        self.grid.set_rows(values, self.cells)
        self.app.status.set(tr('Показано: {0} из {1}').format(len(values), len(self.rows)))

    def edit(self, row):
        if self.app.future:
            return
        row_id = row.id if row else None
        if self.is_author:
            form = EditForm(self.app, tr('Изменить автора') if row else tr('Добавить автора'),
                            creating=row is None)
            family = form.field(tr('Фамилия'), row.family if row else "")
            given = form.field(tr('Имя'), row.given if row else "")
            middle = form.field(tr('Отчество'), (row.middle or "") if row else "", example=tr("Если есть"))

            def values():
                return (bounded_text(family(), 100, tr('Фамилия')),
                        bounded_text(given(), 100, tr('Имя')), optional_text(middle(), 100, tr('Отчество')))

            save = lambda data: self.app.store.save_author(data, row_id)
        else:
            _, label, limit = REFERENCES[self.item.handler]
            form = EditForm(self.app, tr('{0} · изменить').format(tr(self.item.label)) if row else tr('{0} · добавить').format(tr(self.item.label)),
                            creating=row is None)
            name = form.field(label, row.name if row else tr("Новая запись"))
            values = lambda: bounded_text(name(), limit, label)
            save = lambda data: self.app.store.save_reference(self.item.handler, data, row_id)
        form.show(save, values, self.load, event="Изменение записи" if row else "Добавление записи")

    def remove(self):
        row = self.grid.selected()
        if not row or not messagebox.askyesno(
            tr('Справочники'), tr('Удалить запись «{0}»?').format(row.name), parent=self.app.root, default="no"
        ):
            return
        store = self.app.store
        action = (lambda: store.delete_author(row.id)) if self.is_author else (
            lambda: store.delete_reference(self.item.handler, row.id))
        self.app.run(action, lambda _: self.load(), event="Удаление записи")


def edit_book_authors(app, book, options, done):
    authors, original = options
    duplicates = Counter(author.name for author in authors)
    chosen = set(original)
    query = tk.StringVar()
    form = EditForm(app, tr('Авторы книги'))
    ttk.Label(form.body, text=book.title, style="PanelQuiet.TLabel", wraplength=630).grid(
        row=1, column=0, columnspan=2, sticky="w", pady=(0, 11))
    picker = ttk.Frame(form.body, style="Panel.TFrame")
    picker.grid(row=2, column=0, columnspan=2, sticky="ew")
    form.row = 3

    lists = []
    keys = ([], [])
    for index, title in enumerate((tr('Справочник авторов'), tr('Авторы этой книги'))):
        panel = ttk.Frame(picker, style="Panel.TFrame")
        panel.grid(row=0, column=index * 2, sticky="nsew")
        picker.columnconfigure(index * 2, weight=1)
        ttk.Label(panel, text=title, style="PanelBold.TLabel").pack(anchor="w")
        if index == 0:
            search = ttk.Entry(panel, textvariable=query, width=28)
            search.pack(fill="x", pady=(6, 7))
            form.first = search
        else:
            ttk.Label(panel, text=tr('Можно выбрать несколько авторов'), style="PanelQuiet.TLabel",
                      padding=(0, 12, 0, 11)).pack(anchor="w")
        region = ttk.Frame(panel, style="Panel.TFrame")
        region.pack(fill="both", expand=True)
        selection = tk.Listbox(region, width=28, height=10, selectmode="extended",
                               exportselection=False, relief="solid", bd=1,
                               background=styles.WHITE, foreground=styles.INK,
                               selectbackground=styles.SELECTION, selectforeground=styles.INK,
                               font=(app.body_font, round(11 * app.preferences.text_scale / 100)), highlightthickness=1)
        scroll = ttk.Scrollbar(region, command=selection.yview)
        selection.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        selection.pack(side="left", fill="both", expand=True)
        lists.append(selection)

    def render(*_):
        fragment = query.get().strip().casefold()
        for index, listing in enumerate(lists):
            keys[index].clear()
            listing.delete(0, "end")
            for author in authors:
                if (author.id in chosen) != (index == 1):
                    continue
                label = f"{author.name} · №{author.id}" if duplicates[author.name] > 1 else author.name
                if index == 0 and fragment not in label.casefold():
                    continue
                keys[index].append(author.id)
                listing.insert("end", label)

    def move(index):
        ids = {keys[index][i] for i in lists[index].curselection()}
        if index == 0:
            chosen.update(ids)
        else:
            chosen.difference_update(ids)
        render()

    controls = ttk.Frame(picker, style="Panel.TFrame", padding=(9, 0))
    controls.grid(row=0, column=1)
    ttk.Button(controls, text=tr('Добавить →'), width=0, command=lambda: move(0)).pack(
        fill="x", pady=(0, 7))
    ttk.Button(controls, text=tr('← Убрать'), width=0, command=lambda: move(1)).pack(fill="x")
    for i, listing in enumerate(lists):
        listing.bind("<Double-1>", lambda event, index=i: move(index))
    query.trace_add("write", render)
    render()
    form.show(lambda ids: app.store.save_book_authors(book.id, ids, original), lambda: chosen.copy(), done,
              event="Изменение авторов книги")
