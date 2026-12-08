"""Order list and a separate pane for individual reserved or sold copies."""

import tkinter as tk
from tkinter import messagebox, ttk


from .i18n import tr
from .commerce import CLOSED
from .editors import edit_order, reserve_book


class Orders:
    def __init__(self, app, permission, grid_type, fmt_money, contains, selected_id=None):
        self.app = app
        self.money = fmt_money
        self.contains = contains
        self.permission = permission
        self.all_orders = []
        self.all_lines = {}
        self.keep_id = selected_id
        self.query = tk.StringVar()
        self.statuses = {tr(status): status for status in ("Новый", "В обработке", "Готов", *CLOSED)}
        self.state = tk.StringVar(value=tr('Все статусы'))
        page = app.page
        ttk.Label(page, text=tr(permission.label), style="Title.TLabel").pack(anchor="w")
        toolbar = ttk.Frame(page, padding=(0, 12, 0, 11))
        toolbar.pack(fill="x")
        search = ttk.Entry(toolbar, textvariable=self.query, width=30)
        search.pack(side="left")
        app.search_field = search
        ttk.Label(toolbar, text=tr('Поиск по заказам'), style="Quiet.TLabel").pack(side="left", padx=9)
        ttk.Combobox(toolbar, textvariable=self.state, state="readonly",
                     values=(tr("Все статусы"), *self.statuses),
                     width=15).pack(side="left", padx=12)
        ttk.Button(toolbar, text=tr('Обновить'), command=self.load).pack(side="right")
        if permission.can_create:
            ttk.Button(toolbar, text=tr('Новый заказ'), style="Primary.TButton",
                       command=lambda: self.form(None)).pack(side="right", padx=(0, 8))
        body = ttk.Panedwindow(page, orient="vertical")
        body.pack(fill="both", expand=True)
        entries = ttk.Frame(body, style="Panel.TFrame")
        details = ttk.Frame(body, style="Panel.TFrame", padding=(14, 8, 14, 6))
        body.add(entries, weight=3)
        body.add(details, weight=2)
        self.grid = grid_type(entries, (
            ("number", tr('Заказ'), 128, False, "w"),
            ("customer", tr('Заказчик'), 265, True, "w"),
            ("created", tr('Создан'), 110, False, "center"),
            ("due", tr('Плановая дата'), 140, False, "center"),
            ("status", tr('Статус'), 148, True, "w"),
            ("amount", tr('К оплате'), 120, False, "e"),
        ), height=4, fit_columns=True)
        self.footer = tk.StringVar(value=tr('Состав заказа'))
        self.action_hint = tk.StringVar()
        head = ttk.Frame(details, style="Panel.TFrame")
        head.pack(fill="x", pady=(0, 6))
        ttk.Label(head, textvariable=self.footer, style="DetailTitle.TLabel").pack(side="left")
        ttk.Separator(details).pack(fill="x")
        actions = ttk.Frame(details, style="Panel.TFrame")
        actions.pack(side="bottom", fill="x", pady=(7, 0))
        hint = ttk.Label(details, textvariable=self.action_hint, style="PanelQuiet.TLabel",
                         justify="left")
        hint.pack(side="bottom", fill="x", pady=(7, 0))
        hint.bind("<Configure>", lambda event: hint.configure(wraplength=event.width))
        self.line_grid = grid_type(details, (
            ("title", tr('Книга'), 260, True, "w"),
            ("copy_id", tr('Экземпляр №'), 136, False, "e"),
            ("price", tr('Цена позиции'), 140, False, "e"),
        ), height=4, fit_columns=True)
        self.buttons = {}
        options = []
        if permission.can_update:
            options += [
                ("reserve", tr('Добавить из наличия'), self.reserve),
                ("release", tr('Снять резерв'), self.release),
                ("edit", tr('Изменить'), lambda: self.form(self.grid.selected())),
                ("ready", tr('Готов к выдаче'), lambda: self.update("ready")),
                ("complete", tr('Выполнить'), lambda: self.confirm("complete", tr('Отметить заказ выполненным?'))),
                ("cancel", tr('Отменить'), lambda: self.confirm("cancel", tr('Отменить заказ и вернуть экземпляры на склад?'))),
            ]
        if permission.can_delete:
            options.append(("delete", tr('Удалить'), lambda: self.confirm("delete", tr('Удалить пустой заказ?'))))
        for code, text, action in options:
            self.buttons[code] = ttk.Button(actions, text=text, command=action, width=0, style="Compact.TButton")
        actions.bind("<Configure>", lambda event: self.layout_actions(event.width))
        self.grid.on_pick = self.select
        self.line_grid.on_pick = lambda _: self.set_actions()
        self.query.trace_add("write", self.filter)
        self.state.trace_add("write", self.filter)
        self.set_actions()
        search.focus_set()
        self.load()

    def load(self, keep_id=None):
        if keep_id is not None:
            self.keep_id = keep_id
        self.app.run(self.app.store.order_snapshot, self.receive)

    def receive(self, snapshot):
        self.all_orders, self.all_lines = snapshot
        self.filter()
        if self.keep_id is not None and self.grid.tree.exists(str(self.keep_id)):
            self.grid.tree.selection_set(str(self.keep_id))
            self.grid.tree.see(str(self.keep_id))
        self.keep_id = None

    def filter(self, *_):
        status, query = self.statuses.get(self.state.get()), self.query.get()
        rows = [order for order in self.all_orders
                if (status is None or order.status == status)
                and self.contains((*self.cells(order), order.created, order.due, order.status), query)]
        self.grid.set_rows(rows, self.cells)
        self.app.status.set(tr('Показано: {0} из {1}').format(len(rows), len(self.all_orders)))

    def cells(self, order):
        return (order.number, order.customer, order.created.strftime("%d.%m.%Y"),
                order.due.strftime("%d.%m.%Y"), tr(order.status), self.money(order.amount))

    def select(self, order):
        lines = self.all_lines.get(order.id, []) if order else []
        self.footer.set(tr('Состав {0} · {1} экз.').format(order.number, len(lines)) if order else tr('Состав заказа'))
        self.line_grid.set_rows(lines, lambda line: (line.title, line.copy_id, self.money(line.price)))
        self.set_actions()

    def layout_actions(self, width):
        row = column = used = 0
        for button in self.buttons.values():
            needed = button.winfo_reqwidth() + 5
            if used and used + needed > width:
                row, column, used = row + 1, 0, 0
            button.grid(row=row, column=column, sticky="w", padx=(0, 5), pady=(0 if row == 0 else 4, 0))
            column += 1
            used += needed

    def set_actions(self):
        order, line = self.grid.selected(), self.line_grid.selected()
        open_order = order is not None and order.status not in CLOSED
        has_lines = order is not None and bool(self.all_lines.get(order.id))
        enabled = {
            "reserve": open_order,
            "release": open_order and line is not None,
            "edit": open_order,
            "ready": open_order and order.status != "Готов" and has_lines,
            "complete": open_order and has_lines,
            "cancel": open_order,
            "delete": open_order and order.status == "Новый" and not has_lines,
        }
        for code, button in self.buttons.items():
            button.state(["!disabled" if enabled[code] else "disabled"])
        if order is None:
            hint = tr('Выберите заказ в таблице.')
        elif order.status == "Выполнен":
            hint = tr('Заказ выполнен. Доступен только просмотр.')
        elif order.status == "Отменен":
            hint = tr('Заказ отменён. Доступен только просмотр.')
        elif not self.buttons:
            hint = tr('Для вашей роли доступен только просмотр заказов.')
        elif not has_lines:
            hint = tr('В заказе нет позиций. Добавьте книгу из наличия, чтобы подготовить его к выдаче.')
        elif order.status == "Готов":
            hint = tr('Заказ готов к выдаче. Нажмите «Выполнить» после передачи книг заказчику.')
        else:
            hint = ""
        self.action_hint.set(hint)

    def form(self, order):
        self.app.run(lambda: self.app.store.order_fields(order is not None),
                     lambda options: edit_order(self.app, order, options, self.load))

    def reserve(self):
        order = self.grid.selected()
        if not order:
            return

        def show(books):
            if any(book.available for book in books):
                reserve_book(self.app, order, books, lambda _: self.load(order.id))
            else:
                messagebox.showinfo(tr('Резерв'), tr('Нет доступных экземпляров.'), parent=self.app.root)

        self.app.run(self.app.store.books, show)

    def release(self):
        line = self.line_grid.selected()
        if line:
            self.update("release", line.id)

    def confirm(self, action, message):
        if self.grid.selected() and messagebox.askyesno(tr('Заказ'), message, parent=self.app.root, default="no"):
            self.update(action)

    def update(self, action, target=None):
        order = self.grid.selected()
        if order:
            event = {
                "release": tr('Снятие резерва'), "ready": tr('Подготовка к выдаче'),
                "complete": tr('Выдача заказа'), "cancel": tr('Отмена заказа'), "delete": tr('Удаление заказа'),
            }[action]
            self.app.run(lambda: self.app.store.change_order(order.id, action, target),
                         lambda _: self.load(order.id), event=event)
