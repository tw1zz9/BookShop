"""Book catalog and genre screens."""

import tkinter as tk
from tkinter import messagebox, ttk

from . import styles as design
from .catalog_refs_ui import edit_book_authors
from .commerce import UserError
from .editors import edit_book
from .i18n import tr
from .storage import genre_name
from .widgets import Grid, contains, money


class Catalog:
    def __init__(self, app, item, selected_id=None):
        self.app = app
        self.initial_selection = selected_id
        self.all_books = []
        self.synced = False
        self.query = tk.StringVar()
        self.genre = tk.StringVar(value=tr('Все жанры'))
        self.available_only = tk.BooleanVar()
        page = app.page
        ttk.Label(page, text=tr(item.label), style="Title.TLabel").pack(anchor="w")
        bar = ttk.Frame(page, padding=(0, 14, 0, 12))
        bar.pack(fill="x")
        filters = ttk.Frame(bar)
        commands = ttk.Frame(bar)
        filters.grid(row=0, column=0, sticky="w")
        commands.grid(row=0, column=1, sticky="e")
        bar.columnconfigure(0, weight=1)
        search = ttk.Entry(filters, textvariable=self.query, width=24)
        search.pack(side="left")
        app.search_field = search
        ttk.Label(filters, text=tr('Поиск по каталогу'), style="Quiet.TLabel").pack(side="left", padx=(9, 14))
        self.genre_list = ttk.Combobox(filters, textvariable=self.genre, state="readonly",
                                      values=(tr('Все жанры'),), width=18)
        self.genre_list.pack(side="left", padx=(0, 13))
        ttk.Checkbutton(filters, text=tr('Есть в наличии'), variable=self.available_only,
                        command=self.filter).pack(side="left")
        self.refresh = ttk.Button(commands, text=tr('Обновить'), command=self.load)
        self.refresh.pack(side="right")
        if item.can_create:
            ttk.Button(commands, text=tr('Добавить книгу'), style="Primary.TButton",
                       command=lambda: self.edit(None)).pack(side="right", padx=(0, 8))

        def arrange_toolbar(event):
            stacked = filters.winfo_reqwidth() + commands.winfo_reqwidth() + 12 > event.width
            commands.grid_configure(row=int(stacked), column=int(not stacked),
                                    sticky="w" if stacked else "e", pady=(7, 0) if stacked else 0)

        bar.bind("<Configure>", arrange_toolbar)
        body = ttk.Frame(page)
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, minsize=280)
        body.grid_rowconfigure(0, weight=1)
        left = ttk.Frame(body, style="Panel.TFrame")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 18))
        detail_panel = ttk.Frame(body, style="Panel.TFrame", width=280)
        detail_panel.grid(row=0, column=1, sticky="nsew")
        detail_panel.pack_propagate(False)
        self.detail_view = tk.Canvas(detail_panel, background=design.WHITE, highlightthickness=0)
        scrollbar = ttk.Scrollbar(detail_panel, orient="vertical", command=self.detail_view.yview)
        scrollbar.pack(side="right", fill="y")
        self.detail_view.configure(yscrollcommand=scrollbar.set)
        self.detail_view.pack(side="left", fill="both", expand=True)
        self.detail = ttk.Frame(self.detail_view, style="Panel.TFrame", padding=(18, 15))
        self.detail.grid_columnconfigure(0, weight=1)
        self.detail_window = self.detail_view.create_window(0, 0, anchor="nw", window=self.detail)
        self.detail_view.bind("<Configure>", self.fit_detail)
        self.detail.bind("<Configure>",
                         lambda _: self.detail_view.configure(scrollregion=self.detail_view.bbox("all")))
        self.permissions = item
        self.grid = Grid(left, (
            ("title", tr('Книга'), 218, True, "w"),
            ("authors", tr('Автор'), 156, True, "w"),
            ("genre", tr('Жанр'), 132, True, "w"),
            ("price", tr('Цена'), 89, False, "e"),
            ("available", tr('Доступно'), 94, False, "e"),
        ), fit_columns=True)
        self.grid.on_pick = self.show_book
        self.query.trace_add("write", self.filter)
        self.genre.trace_add("write", self.filter)
        search.focus_set()
        self.load()

    def load(self):
        self.app.status.set(tr('Загрузка каталога…'))
        self.app.run(self.app.store.books, self.receive, self.app.status.set, self.refresh)

    def receive(self, books):
        self.all_books = books
        self.synced = True
        genres = (tr('Все жанры'), *sorted({book.genre for book in books}, key=str.casefold))
        self.genre_list.configure(values=genres)
        if self.genre.get() not in genres:
            self.genre.set(genres[0])
        self.filter()
        key = str(self.initial_selection)
        if self.initial_selection is not None and self.grid.tree.exists(key):
            self.grid.tree.selection_set(key)
            self.grid.tree.focus(key)
            self.grid.tree.see(key)
            self.show_book(self.grid.selected())
        self.initial_selection = None

    def filter(self, *_):
        if not self.synced:
            return
        genre, fragment, available_only = self.genre.get(), self.query.get(), self.available_only.get()
        rows = [
            book for book in self.all_books
            if (genre == tr('Все жанры') or book.genre == genre)
            and (not available_only or book.available > 0)
            and contains((book.title, book.authors, book.genre, book.publisher, book.year,
                          book.price, money(book.price), book.available), fragment)
        ]
        self.grid.set_rows(rows, lambda book: (
            book.title, book.authors, book.genre, money(book.price), book.available
        ))
        self.app.status.set(tr('Показано: {0} из {1}').format(len(rows), len(self.all_books)))

    def show_book(self, book):
        self.detail_view.yview_moveto(0)
        for widget in self.detail.winfo_children():
            widget.destroy()
        wrap = max(180, self.detail_view.winfo_width() - 36)
        if not book:
            ttk.Label(self.detail, text=tr('Книги не найдены'), style="PanelTitle.TLabel",
                      wraplength=wrap).grid(row=0, column=0, sticky="nw")
            ttk.Label(self.detail, text=tr('Проверьте запрос или сбросьте фильтры.'),
                      style="PanelQuiet.TLabel", wraplength=wrap).grid(
                row=1, column=0, sticky="nw", pady=10)
            return
        ttk.Label(self.detail, text=book.genre, style="PanelQuiet.TLabel", wraplength=wrap).grid(
            row=0, column=0, sticky="w")
        title = ttk.Label(self.detail, text=book.title, style="DetailTitle.TLabel", wraplength=wrap)
        title.grid(row=1, column=0, sticky="w", pady=(8, 6))
        ttk.Label(self.detail, text=book.authors, style="Panel.TLabel", wraplength=wrap).grid(
            row=2, column=0, sticky="w")
        actions = ttk.Frame(self.detail, style="Panel.TFrame")
        actions.grid(row=3, column=0, sticky="w", pady=(3, 0))
        if self.permissions.can_update:
            ttk.Button(actions, text=tr('Изменить'), width=0, style="Compact.TButton",
                       command=lambda: self.edit(book.id)).grid(row=0, column=0, sticky="w")
            ttk.Button(actions, text=tr('Авторы'), width=0, style="Compact.TButton",
                       command=lambda: self.choose_authors(book)).grid(row=0, column=1, sticky="w", padx=(4, 0))
        if self.permissions.can_delete:
            ttk.Button(actions, text=tr('Удалить'), width=0, style="Compact.TButton",
                       command=lambda: self.delete(book)).grid(
                           row=1 if self.permissions.can_update else 0, column=0,
                           sticky="w", pady=(4 if self.permissions.can_update else 0, 0))

    def fit_detail(self, event):
        self.detail_view.itemconfigure(self.detail_window, width=event.width)
        for widget in self.detail.winfo_children():
            if isinstance(widget, ttk.Label):
                widget.configure(wraplength=max(1, event.width - 36))

    def choose_authors(self, book):
        self.app.run(lambda: self.app.store.book_author_options(book.id),
                     lambda data: edit_book_authors(self.app, book, data, lambda _: self.load()))

    def edit(self, book_id):
        def show(fields):
            options, draft = fields
            edit_book(self.app, book_id, options, draft, lambda _: self.load())

        self.app.run(lambda: self.app.store.book_fields(book_id), show)

    def delete(self, book):
        if messagebox.askyesno(tr('Удалить книгу'), tr('Удалить «{0}»?').format(book.title),
                               parent=self.app.root, default="no"):
            self.app.run(lambda: self.app.store.delete_book(book.id), lambda _: self.load(),
                         event="Удаление книги")


class Genres:
    def __init__(self, app, item):
        self.app = app
        self.item = item
        self.items = []
        self.query = tk.StringVar()
        page = app.page
        ttk.Label(page, text=tr(item.label), style="Title.TLabel").pack(anchor="w")
        bar = ttk.Frame(page, padding=(0, 14, 0, 12))
        bar.pack(fill="x")
        search = ttk.Entry(bar, textvariable=self.query, width=31)
        search.pack(side="left")
        app.search_field = search
        ttk.Label(bar, text=tr('Поиск по названию'), style="Quiet.TLabel").pack(side="left", padx=10)
        self.buttons = {}
        for allowed, action, title, handler in (
            (item.can_create, "new", tr('Добавить жанр'), lambda: self.edit(None)),
            (item.can_update, "edit", tr('Изменить'), lambda: self.edit(self.grid.selected())),
            (item.can_delete, "delete", tr('Удалить'), self.delete)
        ):
            if allowed:
                button = ttk.Button(bar, text=title, command=handler,
                                    style="Primary.TButton" if action == "new" else "TButton")
                button.pack(side="left", padx=(9, 0))
                self.buttons[action] = button
        self.refresh = ttk.Button(bar, text=tr('Обновить'), command=self.load)
        self.refresh.pack(side="right")
        ttk.Button(bar, text=tr('Печать'), width=0,
                   command=lambda: app.print_reference(item, self.grid)).pack(side="right", padx=(0, 7))
        self.grid = Grid(page, (("name", tr('Название жанра'), 460, True, "w"),))
        self.grid.on_pick = self.button_state
        self.query.trace_add("write", self.filter)
        if item.can_update:
            self.grid.tree.bind("<Double-1>", self.double_click)
        self.button_state(None)
        search.focus_set()
        self.load()

    def double_click(self, event):
        if self.grid.tree.identify_row(event.y):
            self.edit(self.grid.selected())

    def button_state(self, selected):
        for action in ("edit", "delete"):
            if (button := self.buttons.get(action)):
                button.state(["!disabled" if selected else "disabled"])

    def load(self):
        self.app.run(self.app.store.genres, self.receive, self.app.status.set, self.refresh)

    def receive(self, items):
        self.items = items
        self.filter()

    def filter(self, *_):
        value = self.query.get()
        rows = [item for item in self.items if contains((item.name,), value)]
        self.grid.set_rows(rows, lambda item: (item.name,))
        self.app.status.set(tr('Показано: {0} из {1}').format(len(rows), len(self.items)))

    def edit(self, genre):
        if self.app.future:
            return
        dialog = tk.Toplevel(self.app.root)
        dialog.title(tr('Изменить жанр') if genre else tr('Добавить жанр'))
        dialog.transient(self.app.root)
        dialog.resizable(False, False)
        frame = ttk.Frame(dialog, style="Panel.TFrame", padding=22)
        frame.pack()
        name = tk.StringVar(value=genre.name if genre else tr("Новый жанр"))
        status = tk.StringVar()
        entry = self.app.field(frame, tr("Название жанра"), name)
        ttk.Label(frame, textvariable=status, style="Error.TLabel", wraplength=310).pack(
            fill="x", pady=(0, 6))
        buttons = ttk.Frame(frame, style="Panel.TFrame")
        buttons.pack(fill="x")

        def save():
            event = "Изменение жанра" if genre else "Добавление жанра"
            try:
                value = genre_name(name.get())
            except UserError as error:
                self.app.record_activity(event, "Отклонено")
                status.set(str(error))
                return

            def saved(_):
                dialog.destroy()
                self.load()

            self.app.run(lambda: self.app.store.save_genre(value, genre.id if genre else None),
                         saved, status.set, save_button, event=event)

        def cancel():
            if not self.app.future:
                dialog.destroy()

        save_button = ttk.Button(buttons, text=tr('Сохранить'), style="Primary.TButton", command=save)
        save_button.pack(side="left")
        ttk.Button(buttons, text=tr('Отмена'), command=cancel).pack(side="left", padx=8)
        dialog.protocol("WM_DELETE_WINDOW", cancel)
        dialog.bind("<Escape>", lambda event: cancel())
        entry.bind("<Return>", lambda event: save())
        dialog.grab_set()
        entry.focus_set()
        entry.select_range(0, "end")

    def delete(self):
        genre = self.grid.selected()
        if not genre or self.app.future:
            return
        ok = messagebox.askyesno(tr('Удалить жанр'), tr('Удалить «{0}»?').format(genre.name),
                                 parent=self.app.root, default="no")
        if ok:
            self.app.run(lambda: self.app.store.delete_genre(genre.id), lambda _: self.load(),
                         event="Удаление жанра")
