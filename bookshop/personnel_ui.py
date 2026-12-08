"""Staff cards, employment history and editable personnel references."""

from datetime import date
import tkinter as tk
from tkinter import messagebox, ttk



from .i18n import tr
from .commerce import UserError
from .editors import EditForm, as_date, bounded_text, optional_text, suggested_number
from .personnel import EVENT_FIELDS, EVENTS, GENDERS, HR_LABELS, HR_REFERENCES, EmployeeDraft, WorkDraft


def employee_editor(app, record, streets, existing, done):
    form = EditForm(app, tr('Изменить сотрудника') if record else tr('Добавить сотрудника'),
                    creating=record is None)
    surname = form.field(tr('Фамилия'), existing.surname if existing else "")
    given = form.field(tr('Имя'), existing.given if existing else "")
    middle = form.field(tr('Отчество'), (existing.middle or "") if existing else "")
    gender = form.field(tr("Пол"), existing.gender if existing else None, [(value, tr(value)) for value in GENDERS])
    born = form.field(tr('Дата рождения'), existing.born.strftime("%d.%m.%Y") if existing else "",
                      example="ДД.ММ.ГГГГ")
    tenure = form.field(tr('Стаж, лет'), existing.tenure if existing else 0)
    street = form.field(tr('Улица'), existing.street_id if existing else None, streets)
    building = form.field(tr('Дом'), existing.building if existing else "")

    def payload():
        birthday = as_date(born())
        if birthday > date.today():
            raise UserError(tr('Дата рождения не может быть в будущем.'))
        try:
            years = int(tenure())
            if not 0 <= years <= 2_147_483_647:
                raise ValueError
        except ValueError:
            raise UserError(tr('Трудовой стаж указывается целым числом лет от нуля.')) from None
        return EmployeeDraft(
            bounded_text(surname(), 100, tr('Фамилия')), bounded_text(given(), 100, tr('Имя')),
            optional_text(middle(), 100, tr('Отчество')), gender(), birthday, years,
            street(), bounded_text(building(), 20, tr('Дом'))
        )

    form.show(lambda draft: app.store.save_employee(draft, record.id if record else None), payload, done,
              event="Изменение сотрудника" if record else "Добавление сотрудника")


def work_editor(app, record, employee_id, options, existing, done):
    form = EditForm(app, tr('Изменить трудовую запись') if record else tr('Новая трудовая запись'),
                    creating=record is None)
    columns = ttk.Frame(form.body, style="Panel.TFrame")
    columns.grid(row=1, column=0, columnspan=2, sticky="ew")
    left, right = (ttk.Frame(columns, style="Panel.TFrame") for _ in range(2))
    left.grid(row=0, column=0, sticky="nsew", padx=(0, 21))
    right.grid(row=0, column=1, sticky="nsew")
    for container, title in ((left, tr('Кадровое событие')), (right, tr('Место работы'))):
        ttk.Label(container, text=title, style="PanelBold.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 9))
    person = form.field(tr('Сотрудник'), existing.employee_id if existing else employee_id,
                        options["employees"], container=left, row=1, width=28)
    event = form.field(tr('Мероприятие'), existing.event if existing else EVENTS[0],
                       [(value, tr("Приём" if value == "Прием" else value)) for value in EVENTS],
                       container=left, row=2, width=28)
    event_date = form.field(tr('Дата события'), (existing.event_date if existing else date.today()).strftime("%d.%m.%Y"),
                            container=left, row=3, width=28)
    kind = form.field(tr('Вид документа'), existing.document_type if existing else "Приказ",
                      container=left, row=4, width=28)
    number = form.field(tr('Номер документа'), existing.document if existing else suggested_number("ПР"),
                        container=left, row=5, width=28)
    reason = form.field(tr('Причина увольнения'), (existing.reason or "") if existing else "",
                        container=left, row=6, width=28)
    references = {
        code: form.field(tr(HR_LABELS[code]), getattr(existing, code) if existing else None,
                         options[code], container=right, row=index, width=29)
        for index, code in enumerate(HR_REFERENCES, 1)
    }
    form.row = 2

    def payload():
        movement = event()
        reason_text = optional_text(reason(), 255, tr('Причина увольнения'))
        if reason_text and movement != "Увольнение":
            raise UserError(tr('Укажите причину только для события «Увольнение».'))
        values = {field: (getattr(existing, field) if existing and movement == existing.event else None)
                  for field in EVENT_FIELDS.values()}
        values[EVENT_FIELDS[movement]] = as_date(event_date())
        return WorkDraft(person(), *(references[code]() for code in HR_REFERENCES), movement,
                         values["hired"], values["transferred"], values["dismissed"],
                         bounded_text(number(), 50, tr('Номер документа')),
                         bounded_text(kind(), 100, tr('Вид документа')), reason_text)

    form.show(lambda draft: app.store.save_work_record(draft, record.id if record else None), payload, done,
              event="Изменение трудовой записи" if record else "Добавление трудовой записи")


EMPLOYEE_COLUMNS = (
    ("name", "Сотрудник", 248, True, "w"),
    ("born", "Дата рождения", 150, False, "center"),
    ("gender", "Пол", 96, False, "w"),
    ("tenure", "Стаж, лет", 100, False, "e"),
    ("address", "Адрес", 200, True, "w"),
    ("record_count", "Записей", 80, False, "e"),
)
WORK_COLUMNS = (
    ("employee", "Сотрудник", 240, True, "w"),
    ("event_date", "Дата", 110, False, "center"),
    ("event", "Событие", 120, False, "w"),
    ("position", "Должность", 182, True, "w"),
    ("department", "Подразделение", 163, True, "w"),
    ("document", "Документ", 152, True, "w"),
)
REFERENCE_COLUMNS = (("name", "Наименование", 425, True, "w"),)


class Personnel:
    def __init__(self, app, permission, grid_type, contains, employee_id=None):
        self.app, self.permission, self.contains = app, permission, contains
        self.code = permission.handler
        self.employee_id = employee_id
        self.items = []
        self.employee_choices = []
        self.query, self.selection, self.detail = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.work_page = next((entry for entry in app.menu if entry.handler == "work_records"), None)
        page = app.page
        ttk.Label(page, text=tr(permission.label), style="Title.TLabel").pack(anchor="w")
        shortcuts = ttk.Frame(page, padding=(0, 8, 0, 5))
        shortcuts.pack(fill="x")
        for entry in app.menu:
            if entry.handler in ("employees", "work_records"):
                ttk.Button(shortcuts, text=tr(entry.label), command=lambda item=entry: app.open_page(item),
                           style="ActiveNav.TButton" if entry.code == permission.code else "TButton").pack(
                    side="left", padx=(0, 7))
        refs = [entry for entry in app.menu if entry.handler in HR_REFERENCES]
        if refs:
            dropdown = ttk.Menubutton(shortcuts, text=tr('Кадровые справочники'), width=0,
                                      style="ActiveNav.TMenubutton" if self.code in HR_REFERENCES else "Nav.TMenubutton")
            menu = tk.Menu(dropdown, tearoff=False)
            for entry in refs:
                menu.add_command(label=tr(entry.label), command=lambda item=entry: app.open_page(item))
            dropdown.configure(menu=menu)
            dropdown.pack(side="left")
        toolbar = ttk.Frame(page, padding=(0, 8, 0, 10))
        toolbar.pack(fill="x")
        search = ttk.Entry(toolbar, textvariable=self.query, width=29)
        search.pack(side="left")
        app.search_field = search
        ttk.Label(toolbar, text=tr('Поиск'), style="Quiet.TLabel").pack(side="left", padx=(8, 15))
        if self.code == "work_records":
            self.employee_combo = ttk.Combobox(toolbar, textvariable=self.selection, width=28,
                                              state="readonly")
            self.employee_combo.pack(side="left")
            self.employee_combo.bind("<<ComboboxSelected>>", self.set_employee)
        ttk.Button(toolbar, text=tr('Обновить'), command=self.load).pack(side="right")
        if self.code in HR_REFERENCES:
            ttk.Button(toolbar, text=tr('Печать'), width=0,
                       command=lambda: app.print_reference(permission, self.grid)).pack(side="right", padx=(0, 7))
        if permission.can_create:
            prompt = {"employees": tr('Добавить сотрудника'), "work_records": tr('Новая запись')}.get(
                self.code, tr('Добавить значение'))
            ttk.Button(toolbar, text=prompt, command=lambda: self.edit(None),
                       style="Primary.TButton").pack(side="right", padx=(0, 7))
        panel = ttk.Frame(page, style="Panel.TFrame", padding=(12, 8))
        panel.pack(side="bottom", fill="x")
        ttk.Label(panel, textvariable=self.detail, style="PanelQuiet.TLabel",
                  wraplength=590, justify="left").pack(side="left", fill="x", expand=True)
        self.buttons = []
        for enabled, label, callback in (
            (permission.can_delete, tr('Удалить'), self.remove),
            (permission.can_update, tr('Изменить'), lambda: self.edit(self.grid.selected())),
            (self.code == "employees" and self.work_page is not None, tr('Трудовые записи'), self.open_history),
        ):
            if enabled:
                button = ttk.Button(panel, text=label, command=callback, width=0)
                button.pack(side="right", padx=(6, 0))
                self.buttons.append(button)
        self.grid = grid_type(page, {"employees": EMPLOYEE_COLUMNS, "work_records": WORK_COLUMNS}.get(
            self.code, REFERENCE_COLUMNS))
        self.grid.on_pick = self.selected
        self.query.trace_add("write", self.filter)
        self.selected(None)
        search.focus_set()
        self.load()

    def load(self, target=None):
        def read():
            store = self.app.store
            if self.code == "employees":
                return store.employees(), []
            if self.code == "work_records":
                return store.work_records(), store.work_employees()
            return store.hr_entries(self.code), []

        def show(payload):
            self.items, employees = payload
            if self.code == "work_records":
                names = [name for _, name in employees]
                self.employee_choices = [None, *(key for key, _ in employees)]
                labels = [tr('Все сотрудники'), *(f"{name} · №{key}" if names.count(name) > 1 else name
                                                for key, name in employees)]
                self.employee_combo.configure(values=labels)
                if self.employee_id not in self.employee_choices:
                    self.employee_id = None
                self.employee_combo.current(self.employee_choices.index(self.employee_id))
            self.filter()
            if target is not None and self.grid.tree.exists(str(target)):
                self.grid.tree.selection_set(str(target))
                self.grid.tree.see(str(target))

        self.app.run(read, show)

    def set_employee(self, _event):
        index = self.employee_combo.current()
        if index >= 0 and self.employee_choices:
            self.employee_id = self.employee_choices[index]
            self.filter()

    def cells(self, item):
        if self.code == "employees":
            return item.name, item.born.strftime("%d.%m.%Y"), tr(item.gender), item.tenure, item.address, item.record_count
        if self.code == "work_records":
            return (item.employee, item.event_date.strftime("%d.%m.%Y"),
                    tr("Приём" if item.event == "Прием" else item.event),
                    item.position, item.department, f"{item.document_type} № {item.document}")
        return (item.name,)

    def filter(self, *_):
        rows = [row for row in self.items
                if (self.code != "work_records" or self.employee_id is None or row.employee_id == self.employee_id)
                and self.contains(self.cells(row), self.query.get())]
        self.grid.set_rows(rows, self.cells)
        self.app.status.set(tr('Показано: {0} из {1}').format(len(rows), len(self.items)))

    def selected(self, row):
        for button in self.buttons:
            button.state(["!disabled" if row else "disabled"])
        if row is None:
            self.detail.set("")
        elif self.code == "employees":
            self.detail.set(tr('{0} · Записей: {1}').format(row.name, row.record_count))
        elif self.code == "work_records":
            message = f"{row.profession} · {row.specialty} · {row.qualification}"
            self.detail.set(message + (tr('\nПричина увольнения: {0}').format(row.reason) if row.reason else ""))
        else:
            self.detail.set(row.name)

    def open_history(self):
        employee = self.grid.selected()
        if employee and self.work_page:
            self.app.open_page(self.work_page, employee.id)

    def edit(self, row):
        record_id = row.id if row else None
        store = self.app.store
        if self.code == "employees":
            self.app.run(lambda: store.employee_fields(record_id),
                         lambda fields: employee_editor(self.app, row, *fields, self.load))
        elif self.code == "work_records":
            self.app.run(lambda: store.work_fields(record_id),
                         lambda values: work_editor(self.app, row, self.employee_id, *values, self.load))
        else:
            form = EditForm(self.app, tr('{0} · изменить').format(tr(self.permission.label)) if row else tr('Добавить значение'),
                            creating=row is None)
            value = form.field(tr('Наименование'), row.name if row else tr("Новая запись"), width=42)
            form.show(lambda name: store.save_hr_entry(self.code, name, record_id),
                      lambda: bounded_text(value(), 255, tr('Наименование')), self.load,
                      event="Изменение записи" if row else "Добавление записи")

    def remove(self):
        row = self.grid.selected()
        if not row or not messagebox.askyesno(
            tr('Кадры'), tr('Удалить выбранную запись?'), default="no", parent=self.app.root
        ):
            return
        store = self.app.store
        if self.code == "employees":
            action = lambda: store.delete_employee(row.id)
        elif self.code == "work_records":
            action = lambda: store.delete_work_record(row.id)
        else:
            action = lambda: store.delete_hr_entry(self.code, row.id)
        self.app.run(action, lambda _: self.load(), event="Удаление записи")
