"""Warehouse workspaces for receiving, suppliers, and copy status."""

from collections import Counter
from datetime import date
import tkinter as tk
from tkinter import messagebox, ttk


from .i18n import tr
from .commerce import UserError
from .editors import EditForm, as_date, as_price, bounded_text, suggested_number
from .warehouse import ON_HAND, RESERVED, SOLD, WAREHOUSE_PAGES, ReceiptDraft, SupplierDraft


def supplier_editor(app, record, options, done):
    form = EditForm(app, tr('Изменить поставщика') if record else tr('Добавить поставщика'),
                    creating=record is None)
    name = form.field(tr('Название'), record.name if record else "")
    kind = form.field(tr('Правовая форма'), record.kind if record else "ООО")
    city = form.field(tr('Город'), record.city_id if record else None, options["cities"])
    street = form.field(tr('Улица'), record.street_id if record else None, options["streets"])
    building = form.field(tr('Дом'), record.building if record else "")
    bank = form.field(tr('Банк'), record.bank_id if record else None, options["banks"])
    account = form.field(tr('Расчётный счёт'), record.account if record else "", example=tr("20 цифр"))

    def draft():
        bank_account = account().strip()
        legal_form = kind().strip()
        if len(legal_form) > 20:
            raise UserError(tr('Правовая форма должна содержать не более 20 символов.'))
        if len(bank_account) != 20 or not bank_account.isascii() or not bank_account.isdigit():
            raise UserError(tr('Расчётный счёт должен состоять из 20 цифр.'))
        return SupplierDraft(
            bounded_text(name(), 255, tr('Название')), legal_form,
            bounded_text(building(), 20, tr('Дом')), bank_account, city(), street(), bank()
        )

    form.show(lambda data: app.store.save_supplier(data, record.id if record else None), draft, done,
              event="Изменение поставщика" if record else "Добавление поставщика")


def receipt_editor(app, record, options, done):
    form = EditForm(app, tr('Реквизиты поставки') if record else tr('Принять поставку'),
                    creating=record is None)
    invoice = form.field(tr('Номер накладной'), record.invoice if record else suggested_number("НК"))
    supplier = form.field(tr('Поставщик'), record.supplier_id if record else None, options["suppliers"])
    if record:
        form.field(tr('Книга'), record.title, readonly=True)
        form.field(tr('Количество, экз.'), record.quantity, readonly=True)
    else:
        book = form.field(tr('Книга'), None, options["books"])
        qty = form.field(tr('Количество, экз.'), 1)
    incoming = form.field(tr('Дата приёмки'), (record.arrived if record else date.today()).strftime("%d.%m.%Y"))
    price = form.field(tr('Закупочная цена, ₽'), record.unit_cost if record else "0,00")

    def draft():
        try:
            quantity = record.quantity if record else int(qty())
            if not 1 <= quantity <= 2_147_483_647:
                raise ValueError
        except ValueError:
            raise UserError(tr('Укажите положительное целое количество экземпляров.')) from None
        return ReceiptDraft(
            bounded_text(invoice(), 50, tr('Номер накладной')),
            supplier(), record.book_id if record else book(), as_date(incoming()), quantity, as_price(price())
        )

    form.show(lambda data: app.store.save_receipt(data, record.id if record else None), draft, done,
              action=tr('Сохранить') if record else tr('Принять на склад'),
              event="Изменение поставки" if record else "Приёмка поставки")


RECEIPT_COLUMNS = (
    ("invoice", "Накладная", 129, False, "w"),
    ("arrived", "Дата приёмки", 124, False, "center"),
    ("supplier", "Поставщик", 184, True, "w"),
    ("title", "Книга", 225, True, "w"),
    ("quantity", "Экз.", 76, False, "e"),
    ("total", "Закупка, ₽", 133, False, "e"),
)
SUPPLIER_COLUMNS = (
    ("name", "Поставщик", 217, True, "w"),
    ("kind", "Форма", 90, False, "w"),
    ("city", "Город", 160, True, "w"),
    ("address", "Адрес", 225, True, "w"),
    ("bank", "Банк", 199, True, "w"),
)
COPY_COLUMNS = (
    ("id", "Экземпляр №", 140, False, "e"),
    ("title", "Книга", 320, True, "w"),
    ("status", "Статус", 178, True, "w"),
    ("invoice", "Накладная", 176, True, "w"),
)


class Warehouse:
    def __init__(self, app, item, grid_type, money, contains):
        self.app, self.item = app, item
        self.money, self.contains = money, contains
        self.items = []
        self.query = tk.StringVar()
        self.statuses = {tr(status): status for status in (ON_HAND, RESERVED, SOLD)}
        self.status_filter = tk.StringVar(value=tr('Все статусы'))
        self.detail = tk.StringVar()
        page = app.page
        ttk.Label(page, text=tr(item.label), style="Title.TLabel").pack(anchor="w")
        navigation = ttk.Frame(page, padding=(0, 8, 0, 6))
        navigation.pack(fill="x")
        for entry in app.menu:
            if entry.parent_code != item.parent_code or entry.handler not in WAREHOUSE_PAGES:
                continue
            ttk.Button(navigation, text=tr(entry.label), command=lambda node=entry: app.open_page(node),
                       style="ActiveNav.TButton" if entry.code == item.code else "TButton").pack(
                side="left", padx=(0, 7))
        toolbar = ttk.Frame(page, padding=(0, 9, 0, 10))
        toolbar.pack(fill="x")
        search = ttk.Entry(toolbar, textvariable=self.query, width=26)
        search.pack(side="left")
        app.search_field = search
        ttk.Label(toolbar, text={
            "receipts": tr('Поиск по поставкам'), "suppliers": tr('Поиск по поставщикам'), "copies": tr('Поиск по экземплярам')
        }[item.handler], style="Quiet.TLabel").pack(side="left", padx=(8, 14))
        if item.handler == "copies":
            field = ttk.Combobox(toolbar, state="readonly", textvariable=self.status_filter,
                                 values=(tr("Все статусы"), *self.statuses), width=17)
            field.pack(side="left")
        ttk.Button(toolbar, text=tr('Обновить'), command=self.load).pack(side="right")
        if item.can_create:
            title = tr('Принять поставку') if item.handler == "receipts" else tr('Добавить поставщика')
            ttk.Button(toolbar, text=title, style="Primary.TButton",
                       command=lambda: self.edit(None)).pack(side="right", padx=(0, 7))
        footer = ttk.Frame(page, style="Panel.TFrame", padding=(12, 9))
        footer.pack(side="bottom", fill="x")
        ttk.Label(footer, textvariable=self.detail, style="PanelQuiet.TLabel").pack(side="left")
        self.buttons = {}
        if item.can_delete:
            self.buttons["delete"] = ttk.Button(footer, text=tr('Удалить'), command=self.delete)
            self.buttons["delete"].pack(side="right")
        if item.can_update:
            self.buttons["edit"] = ttk.Button(footer, text=tr('Изменить'),
                                              command=lambda: self.edit(self.grid.selected()))
            self.buttons["edit"].pack(side="right", padx=(0, 7))
        self.grid = grid_type(page, {
            "suppliers": SUPPLIER_COLUMNS, "receipts": RECEIPT_COLUMNS, "copies": COPY_COLUMNS
        }[item.handler])
        self.grid.on_pick = self.selected
        self.query.trace_add("write", self.filter)
        self.status_filter.trace_add("write", self.filter)
        self.selected(None)
        search.focus_set()
        self.load()

    def load(self, selected_id=None):
        reader = getattr(self.app.store, self.item.handler)

        def loaded(rows):
            self.items = rows
            self.filter()
            if selected_id is not None and self.grid.tree.exists(str(selected_id)):
                self.grid.tree.selection_set(str(selected_id))
                self.grid.tree.see(str(selected_id))

        self.app.run(reader, loaded)

    def cells(self, row):
        if self.item.handler == "suppliers":
            return row.name, row.kind or "—", row.city, row.address, row.bank
        if self.item.handler == "receipts":
            return (row.invoice, row.arrived.strftime("%d.%m.%Y"), row.supplier, row.title,
                    row.quantity, self.money(row.total))
        return row.id, row.title, tr(row.status), row.invoice or "—"

    def filter(self, *_):
        rows = [row for row in self.items if self.contains(self.cells(row), self.query.get())]
        status = self.statuses.get(self.status_filter.get())
        if self.item.handler == "copies" and status is not None:
            rows = [row for row in rows if row.status == status]
        self.grid.set_rows(rows, self.cells)
        self.app.status.set(tr('Показано: {0} из {1}').format(len(rows), len(self.items)))

    def selected(self, row):
        delete_allowed = row is not None
        if self.item.handler == "copies":
            counts = Counter(item.status for item in self.items)
            self.detail.set(tr('На складе: {0}    Резерв: {1}    Продано: {2}').format(counts[ON_HAND], counts[RESERVED], counts[SOLD]))
        elif self.item.handler == "receipts" and row:
            if row.linked == row.quantity:
                self.detail.set(tr('Партия: {0} экз. · На складе: {1}').format(row.linked, row.available))
            else:
                self.detail.set(tr('Архивная поставка · экземпляры партии не привязаны'))
            delete_allowed = row.linked == row.quantity == row.available
        elif self.item.handler == "suppliers" and row:
            self.detail.set(f"{row.city}, {row.address} · {row.bank}")
        else:
            self.detail.set("")
        for key, button in self.buttons.items():
            enabled = row is not None if key == "edit" else delete_allowed
            button.state(["!disabled" if enabled else "disabled"])

    def edit(self, row):
        if self.item.handler == "receipts":
            reader, editor = self.app.store.receipt_fields, receipt_editor
        else:
            reader, editor = self.app.store.supplier_fields, supplier_editor
        self.app.run(lambda: reader(row is not None),
                     lambda options: editor(self.app, row, options, self.load))

    def delete(self):
        row = self.grid.selected()
        if row is None:
            return
        if self.item.handler == "receipts":
            label, action = tr('Удалить накладную «{0}» и снять её партию со склада?').format(row.invoice), self.app.store.delete_receipt
        else:
            label, action = tr('Удалить поставщика «{0}»?').format(row.name), self.app.store.delete_supplier
        if messagebox.askyesno(tr('Склад'), label, default="no", parent=self.app.root):
            self.app.run(lambda: action(row.id), lambda _: self.load(),
                         event="Удаление поставки" if self.item.handler == "receipts" else "Удаление поставщика")
