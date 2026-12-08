"""Editor windows for the catalog and sales workspace."""

from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
import tkinter as tk
from tkinter import ttk

from .i18n import tr
from .commerce import BookDraft, LITERATURE, OrderDraft, UserError


def as_date(value):
    try:
        return datetime.strptime(value.strip(), "%d.%m.%Y").date()
    except ValueError:
        raise UserError(tr('Введите дату в формате ДД.ММ.ГГГГ.')) from None


def as_price(value):
    try:
        result = Decimal(value.strip().replace(",", "."))
        if not result.is_finite() or not 0 <= result < 10_000_000_000:
            raise ValueError
        if result != result.quantize(Decimal(".01")):
            raise ValueError
        return result
    except (InvalidOperation, ValueError):
        raise UserError(tr('Укажите неотрицательную цену с точностью до копеек.')) from None


def bounded_text(value, maximum, label):
    value = value.strip()
    if not value or len(value) > maximum:
        raise UserError(tr('Заполните поле «{0}» (до {1} символов).').format(label, maximum))
    return value


def optional_text(value, limit, label):
    text = value.strip()
    if len(text) > limit:
        raise UserError(tr('Поле «{0}» должно содержать не более {1} символов.').format(label, limit))
    return text or None


class EditForm:
    def __init__(self, app, title, *, creating=False):
        self.app = app
        self.creating = creating
        self.dialog = tk.Toplevel(app.root)
        self.dialog.title(title)
        self.dialog.transient(app.root)
        self.dialog.resizable(False, False)
        self.dialog.protocol("WM_DELETE_WINDOW", self.close)
        self.dialog.bind("<Escape>", lambda event: self.close())
        self.body = ttk.Frame(self.dialog, style="Panel.TFrame", padding=(26, 20))
        self.body.pack(fill="both", expand=True)
        ttk.Label(self.body, text=title, style="PanelTitle.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 17))
        self.body.columnconfigure(1, weight=1)
        self.row = 1
        self.first = None

    def field(self, label, initial, choices=None, readonly=False, *, container=None, row=None,
              width=34, example=None):
        parent = self.body if container is None else container
        line = self.row if row is None else row
        ttk.Label(parent, text=label, style="PanelQuiet.TLabel").grid(
            row=line, column=0, padx=(0, 20), pady=(0, 8), sticky="w")
        if choices is None:
            value = tk.StringVar(value=str(initial))
            field = ttk.Entry(parent, width=width, textvariable=value)
            if readonly:
                field.state(["readonly"])
            read = value.get
            if self.creating and not readonly and not initial:
                read = self.suggest(field, value, example or tr("Укажите значение"))
        else:
            options = list(choices)
            names = [name for _, name in options]
            labels = [f"{name} · №{code}" if names.count(name) > 1 else name
                      for code, name in options]
            field = ttk.Combobox(parent, state="readonly", values=labels, width=width - 2)
            index = next((index for index, (code, _) in enumerate(options) if code == initial), None)
            if index is None and options and self.creating:
                index = 0
            if index is not None:
                field.current(index)

            def read():
                index = field.current()
                if index < 0:
                    raise UserError(tr('Выберите значение в поле «{0}».').format(label))
                return options[index][0]
        field.grid(row=line, column=1, sticky="ew", pady=(0, 8))
        if row is None:
            self.row += 1
        if self.first is None:
            self.first = field
        return read

    @staticmethod
    def suggest(field, value, example):
        active = False

        def changed(*_):
            nonlocal active
            active = False
            field.configure(style="TEntry")

        def show(*_):
            nonlocal active
            if not value.get():
                value.set(example)
                active = True
                field.configure(style="Suggestion.TEntry")

        def clear(*_):
            if active:
                value.set("")

        value.trace_add("write", changed)
        field.bind("<FocusIn>", clear)
        field.bind("<FocusOut>", show)
        show()
        return lambda: "" if active else value.get()

    def close(self):
        if not self.app.future:
            self.dialog.destroy()

    def show(self, command, payload, done, action="Сохранить", *, event):
        status = tk.StringVar()
        ttk.Label(self.body, textvariable=status, style="Error.TLabel", wraplength=440).grid(
            row=self.row, column=0, columnspan=2, sticky="ew", pady=(3, 8))
        buttons = ttk.Frame(self.body, style="Panel.TFrame")
        buttons.grid(row=self.row + 1, column=0, columnspan=2, sticky="e")

        def submit(_=None):
            if self.app.future:
                return
            try:
                value = payload()
            except UserError as error:
                self.app.record_activity(event, "Отклонено")
                status.set(str(error))
                return

            def finished(result):
                self.dialog.destroy()
                done(result)

            self.app.run(lambda: command(value), finished, status.set, save_button, event=event)

        ttk.Button(buttons, text=tr('Отмена'), command=self.close).pack(side="left", padx=(0, 8))
        save_button = ttk.Button(buttons, text=tr(action), style="Primary.TButton", command=submit)
        save_button.pack(side="left")
        self.dialog.bind("<Return>", submit)
        self.dialog.grab_set()
        if self.creating:
            self.dialog.focus_set()
        else:
            self.first.focus_set()


def suggested_number(prefix):
    return datetime.now().strftime(prefix + "-%Y%m%d-%H%M%S-%f")


def edit_book(app, book_id, options, draft, done):
    form = EditForm(app, tr('Изменить книгу') if book_id is not None else tr('Добавить книгу'),
                    creating=book_id is None)
    title = form.field(tr('Название'), draft.title if draft else tr("Новая книга"))
    year = form.field(tr('Год издания'), draft.year if draft else date.today().year)
    genre = form.field(tr('Жанр'), draft.genre_id if draft else None, options["genres"])
    publisher = form.field(tr('Издательство'), draft.publisher_id if draft else None, options["publishers"])
    city = form.field(tr('Город издания'), draft.city_id if draft else None, options["cities"])
    kind = form.field(tr('Вид литературы'), draft.kind if draft else LITERATURE[2],
                      [(value, tr(value)) for value in LITERATURE])
    cost = form.field(tr('Закупочная цена, ₽'), draft.cost if draft else "0,00")
    price = form.field(tr('Цена продажи, ₽'), draft.price if draft else "0,00")

    def payload():
        name = bounded_text(title(), 255, tr('Название'))
        try:
            year_number = int(year())
            if not 1450 <= year_number <= 2100:
                raise ValueError
        except ValueError:
            raise UserError(tr('Год издания должен быть от 1450 до 2100.')) from None
        return BookDraft(name, year_number, genre(), publisher(), city(), kind(),
                         as_price(cost()), as_price(price()))

    form.show(lambda draft: app.store.save_book(draft, book_id), payload, done,
              event="Изменение книги" if book_id is not None else "Добавление книги")


def edit_order(app, order, options, done, customer_id=None):
    form = EditForm(app, tr('Изменить заказ') if order else tr('Новый заказ'), creating=order is None)
    number = form.field(tr('Номер заказа'), order.number if order else suggested_number("ЗК"))
    buyer = form.field(tr('Заказчик'), order.customer_id if order else customer_id, options["customers"])
    staff = form.field(tr('Ответственный'), order.employee_id if order else None, options["staff"])
    today = date.today()
    created = form.field(tr('Дата заказа'), (order.created if order else today).strftime("%d.%m.%Y"))
    due = form.field(tr('Плановая дата'), (order.due if order else today + timedelta(days=2)).strftime("%d.%m.%Y"))

    def payload():
        number_text = bounded_text(number(), 50, tr('Номер заказа'))
        created_date, due_date = as_date(created()), as_date(due())
        if due_date < created_date:
            raise UserError(tr('Плановая дата не может предшествовать дате заказа.'))
        return OrderDraft(number_text, buyer(), staff(), created_date, due_date)

    form.show(lambda draft: app.store.save_order(draft, order.id if order else None), payload, done,
              event="Изменение заказа" if order else "Создание заказа")


def reserve_book(app, order, books, done):
    options = [(book.id, tr('{0} · {1} · доступно {2}').format(book.title, book.year, book.available))
               for book in books if book.available]
    if not options:
        raise UserError(tr('Нет книг, доступных для резерва.'))
    form = EditForm(app, tr('Резерв для {0}').format(order.number), creating=True)
    reference = form.field(tr('Книга'), None, options)
    form.show(lambda book_id: app.store.change_order(order.id, "reserve", book_id),
              reference, done, action=tr('Зарезервировать'), event="Резерв экземпляра")
