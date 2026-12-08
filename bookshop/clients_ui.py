"""Customer register and forms for the two types of buyer."""

from datetime import date
import tkinter as tk
from tkinter import messagebox, ttk

from .i18n import tr
from .clients import COMPANY, PERSON, ClientDraft
from .commerce import UserError
from .editors import EditForm, as_date, bounded_text, edit_order, optional_text


def digits(value, length, label):
    value = value.strip()
    if len(value) != length or not value.isascii() or not value.isdigit():
        raise UserError(tr('«{0}» должно содержать {1} цифр.').format(label, length))
    return value


def telephone(value):
    value = bounded_text(value, 20, tr('Телефон'))
    if (not all(char in "+()- " or char.isascii() and char.isdigit() for char in value)
            or not 7 <= sum(char.isdigit() for char in value) <= 15):
        raise UserError(tr('Телефон должен содержать от 7 до 15 цифр. Допустимы пробелы, плюс, скобки и дефис.'))
    return value


def editor(app, kind, original, options, draft, done):
    company = kind == COMPANY
    title = (tr('Изменить организацию') if original else tr('Новая организация')) if company else (
        tr('Изменить частного клиента') if original else tr('Новый частный клиент')
    )
    form = EditForm(app, title, creating=original is None)
    columns = ttk.Frame(form.body, style="Panel.TFrame")
    columns.grid(row=1, column=0, columnspan=2, sticky="ew")
    groups = [ttk.Frame(columns, style="Panel.TFrame") for _ in range(2)]
    for i, group in enumerate(groups):
        group.grid(row=0, column=i, sticky="nsew", padx=(0, 22 if i == 0 else 0))
    ttk.Label(groups[0], text=tr('Организация и руководитель') if company else tr('Личные данные'),
              style="PanelBold.TLabel").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 9))
    ttk.Label(groups[1], text=tr('Контакты и реквизиты'), style="PanelBold.TLabel").grid(
        row=0, column=0, columnspan=2, sticky="w", pady=(0, 9))
    counters = [1, 1]

    def add(group, label, field, choices=None, default="", example=None):
        value = getattr(draft, field) if draft else default
        if isinstance(value, date):
            value = value.strftime("%d.%m.%Y")
        line = counters[group]
        counters[group] += 1
        return form.field(label, value if value is not None else "", choices,
                          container=groups[group], row=line, width=25, example=example)

    if company:
        name = add(0, tr('Название'), "company", example=tr("Название организации"))
        legal = add(0, tr('Правовая форма'), "legal_form", default="ООО")
    surname = add(0, tr('Фамилия'), "surname", example=tr("Фамилия по документу"))
    given = add(0, tr('Имя'), "given", example=tr("Имя по документу"))
    middle = add(0, tr('Отчество'), "middle", example=tr("Если есть"))
    if not company:
        passport_series = add(0, tr('Серия паспорта'), "passport_series", example=tr("4 цифры"))
        passport_number = add(0, tr('Номер паспорта'), "passport_number", example=tr("6 цифр"))
        passport_date = add(0, tr('Дата выдачи'), "passport_date", example="ДД.ММ.ГГГГ")
        passport_issuer = add(0, tr('Кем выдан'), "passport_issuer")
    phone = add(1, tr('Телефон'), "phone", default="+7 ")
    city = add(1, tr('Город'), "city_id", options["cities"])
    street = add(1, tr('Улица'), "street_id", options["streets"])
    if company:
        building = add(1, tr('Дом'), "building")
        office = add(1, tr('Офис'), "office")
    bank = add(1, tr('Банк'), "bank_id", options["banks"])
    account = add(1, tr('Расчётный счёт'), "account", example=tr("20 цифр"))

    def payload():
        if company:
            fields = dict(company=bounded_text(name(), 255, tr('Название')),
                          legal_form=optional_text(legal(), 20, tr('Правовая форма')),
                          building=bounded_text(building(), 20, tr('Дом')),
                          office=optional_text(office(), 20, tr('Офис')))
        else:
            issued = as_date(passport_date())
            if issued > date.today():
                raise UserError(tr('Дата выдачи паспорта не может быть в будущем.'))
            fields = dict(passport_series=digits(passport_series(), 4, tr('Серия паспорта')),
                          passport_number=digits(passport_number(), 6, tr('Номер паспорта')),
                          passport_date=issued,
                          passport_issuer=bounded_text(passport_issuer(), 255, tr('Кем выдан')))
        return ClientDraft(kind, bounded_text(surname(), 100, tr('Фамилия')), bounded_text(given(), 100, tr('Имя')),
                           optional_text(middle(), 100, tr('Отчество')), telephone(phone()),
                           digits(account(), 20, tr('Расчётный счёт')), city(), street(), bank(), **fields)

    form.row = 2
    form.show(lambda entry: app.store.save_client(entry, original.id if original else None), payload, done,
              event="Изменение клиента" if original else "Добавление клиента")


class Clients:
    def __init__(self, app, item, grid_type, contains):
        self.app, self.permission, self.contains = app, item, contains
        self.clients = []
        self.query = tk.StringVar()
        self.kind = tk.StringVar(value=tr('Все клиенты'))
        self.orders = next((entry for entry in app.menu if entry.handler == "orders" and entry.can_create), None)
        page = app.page
        ttk.Label(page, text=tr(item.label), style="Title.TLabel").pack(anchor="w")
        toolbar = ttk.Frame(page, padding=(0, 13, 0, 11))
        toolbar.pack(fill="x")
        search = ttk.Entry(toolbar, width=28, textvariable=self.query)
        search.pack(side="left")
        app.search_field = search
        ttk.Label(toolbar, text=tr('Поиск по клиентам'), style="Quiet.TLabel").pack(side="left", padx=(8, 14))
        ttk.Combobox(toolbar, state="readonly", textvariable=self.kind,
                     values=(tr('Все клиенты'), tr('Частные лица'), tr('Организации')), width=17).pack(side="left")
        ttk.Button(toolbar, text=tr('Обновить'), command=self.load).pack(side="right")
        if item.can_create:
            create = ttk.Menubutton(toolbar, text=tr('Добавить клиента'), style="ActiveNav.TMenubutton")
            options = tk.Menu(create, tearoff=False)
            options.add_command(label=tr('Частное лицо'), command=lambda: self.open_editor(PERSON))
            options.add_command(label=tr('Организация'), command=lambda: self.open_editor(COMPANY))
            create.configure(menu=options)
            create.pack(side="right", padx=(0, 7))
        body = ttk.Frame(page)
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, minsize=268)
        body.grid_rowconfigure(0, weight=1)
        surface = ttk.Frame(body, style="Panel.TFrame")
        surface.grid(row=0, column=0, sticky="nsew", padx=(0, 18))
        self.card = ttk.Frame(body, style="Panel.TFrame", padding=(18, 16), width=268)
        self.card.grid(row=0, column=1, sticky="nsew")
        self.card.pack_propagate(False)
        self.grid = grid_type(surface, (
            ("label", tr('Имя / организация'), 220, True, "w"),
            ("kind", tr('Тип'), 126, True, "w"),
            ("city", tr('Город'), 120, True, "w"),
            ("phone", tr('Телефон'), 138, False, "w"),
            ("order_count", tr('Заказов'), 82, False, "e"),
        ))
        self.grid.on_pick = self.show
        self.query.trace_add("write", self.filter)
        self.kind.trace_add("write", self.filter)
        self.show(None)
        search.focus_set()
        self.load()

    def load(self, target=None):
        def receive(items):
            self.clients = items
            self.filter()
            if target is not None and self.grid.tree.exists(str(target)):
                self.grid.tree.selection_set(str(target))
                self.grid.tree.see(str(target))

        self.app.run(self.app.store.clients, receive)

    @staticmethod
    def cells(item):
        return (item.label, tr('Частное лицо') if item.kind == PERSON else tr('Организация'),
                item.city, item.phone or "—", item.order_count)

    def filter(self, *_):
        kind = {tr('Частные лица'): PERSON, tr('Организации'): COMPANY}.get(self.kind.get())
        matches = [item for item in self.clients
                   if (not kind or kind == item.kind) and self.contains(self.cells(item), self.query.get())]
        self.grid.set_rows(matches, self.cells)
        self.app.status.set(tr('Показано: {0} из {1}').format(len(matches), len(self.clients)))

    def show(self, record):
        for child in self.card.winfo_children():
            child.destroy()
        if record is None:
            ttk.Label(self.card, text=tr('Нет выбранного клиента'), wraplength=225,
                      style="PanelQuiet.TLabel").pack(anchor="w")
            return
        _, kind, city, phone, order_count = self.cells(record)
        ttk.Label(self.card, text=kind, style="PanelQuiet.TLabel").pack(anchor="w", pady=(0, 6))
        ttk.Label(self.card, text=record.label, wraplength=222,
                  style="DetailTitle.TLabel").pack(anchor="w", pady=(0, 10))
        for label, value in ((tr('Город'), city), (tr('Телефон'), phone), (tr('Заказы'), order_count)):
            ttk.Label(self.card, text=label, style="PanelQuiet.TLabel").pack(anchor="w")
            ttk.Label(self.card, text=value, style="PanelBold.TLabel").pack(anchor="w", pady=(0, 9))
        if self.orders:
            ttk.Button(self.card, text=tr('Новый заказ'), style="Primary.TButton",
                       command=lambda: self.new_order(record)).pack(anchor="w", pady=(1, 8))
        actions = ttk.Frame(self.card, style="Panel.TFrame")
        actions.pack(anchor="w")
        if self.permission.can_update:
            ttk.Button(actions, text=tr('Изменить'), width=0,
                       command=lambda: self.open_editor(record.kind, record)).pack(side="left")
        if self.permission.can_delete:
            remove = ttk.Button(actions, text=tr('Удалить'), width=0, command=lambda: self.delete(record))
            remove.pack(side="left", padx=(6, 0))
            if record.order_count:
                remove.state(["disabled"])

    def open_editor(self, kind, record=None):
        def show(payload):
            options, draft = payload
            editor(self.app, kind, record, options, draft, self.load)

        self.app.run(lambda: self.app.store.client_fields(kind, record.id if record else None), show)

    def new_order(self, record):
        self.app.run(self.app.store.order_fields,
                     lambda options: edit_order(
                         self.app, None, options,
                         lambda order_id: self.app.open_page(self.orders, order_id), customer_id=record.id
                     ))

    def delete(self, record):
        confirmed = messagebox.askyesno(tr('Клиенты'), tr('Удалить карточку «{0}»?').format(record.label),
                                        default="no", parent=self.app.root)
        if confirmed:
            self.app.run(lambda: self.app.store.delete_client(record.id), lambda _: self.load(),
                         event="Удаление клиента")
