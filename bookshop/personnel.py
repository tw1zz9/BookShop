"""Personnel records and named HR references."""

from dataclasses import dataclass
from datetime import date

from .commerce import UserError

HR_REFERENCES = {
    "positions": "Должность",
    "professions": "Профессия",
    "specialties": "Специальность",
    "qualifications": "Квалификация",
    "departments": "Структура подразделения",
}
HR_LABELS = {
    "positions": "Должность", "professions": "Профессия", "specialties": "Специальность",
    "qualifications": "Квалификация", "departments": "Подразделение",
}
PERSONNEL_PAGES = ("employees", "work_records", *HR_REFERENCES)
GENDERS = ("женский", "мужской")
EVENTS = ("Прием", "Перевод", "Увольнение")
EVENT_FIELDS = {"Прием": "hired", "Перевод": "transferred", "Увольнение": "dismissed"}
EMPLOYEE_FIELDS = (
    ("Фамилия", "surname"), ("Имя", "given"), ("Отчество", "middle"), ("Пол", "gender"),
    ("Дата рождения", "born"), ("Трудовой стаж", "tenure"), ("Улица_ID", "street_id"), ("Дом", "building"),
)
WORK_FIELDS = (
    ("Сотрудник_ID", "employee_id"), ("Должность_ID", "positions"), ("Профессия_ID", "professions"),
    ("Специальность_ID", "specialties"), ("Квалификация_ID", "qualifications"),
    ("Структура подразделения_ID", "departments"), ("Вид мероприятия", "event"),
    ("Дата приема на работу", "hired"), ("Дата перевода", "transferred"), ("Дата увольнения", "dismissed"),
    ("Номер документа", "document"), ("Вид документа", "document_type"), ("Причина прекращения", "reason"),
)


@dataclass(frozen=True)
class NamedEntry:
    id: int
    name: str


@dataclass(frozen=True)
class Employee:
    id: int
    name: str
    gender: str
    born: date
    tenure: int
    address: str
    record_count: int


@dataclass(frozen=True)
class EmployeeDraft:
    surname: str
    given: str
    middle: str | None
    gender: str
    born: date
    tenure: int
    street_id: int
    building: str

    @property
    def name(self):
        return " ".join(name for name in (self.surname, self.given, self.middle) if name)


@dataclass(frozen=True)
class WorkRecord:
    id: int
    employee: str
    employee_id: int
    event: str
    event_date: date
    position: str
    profession: str
    specialty: str
    qualification: str
    department: str
    document: str
    document_type: str
    reason: str


@dataclass(frozen=True)
class WorkDraft:
    employee_id: int
    positions: int
    professions: int
    specialties: int
    qualifications: int
    departments: int
    event: str
    hired: date | None
    transferred: date | None
    dismissed: date | None
    document: str
    document_type: str
    reason: str | None

    @property
    def event_date(self):
        return getattr(self, EVENT_FIELDS[self.event])


class PostgresPersonnel:
    def employees(self):
        self._require("employees")
        return [Employee(*row) for row in self._query(
            "SELECT * FROM bookshop_ui.employees ORDER BY name, id"
        )]

    def employee_fields(self, employee_id=None):
        self._require("employees", "update" if employee_id is not None else "create")
        streets = self._query('SELECT "Улица_ID", "Название улицы" FROM public."Улица" ORDER BY 2')
        existing = self._personnel_draft("Сотрудник", "Сотрудник_ID", EMPLOYEE_FIELDS,
                                         EmployeeDraft, employee_id)
        return streets, existing

    def save_employee(self, draft, employee_id=None):
        self._require("employees", "update" if employee_id is not None else "create")
        return self._save_row(
            "Сотрудник", "Сотрудник_ID",
            [(column, getattr(draft, attr)) for column, attr in EMPLOYEE_FIELDS], employee_id
        )

    def delete_employee(self, employee_id):
        self._require("employees", "delete")
        self._delete_row("Сотрудник", "Сотрудник_ID", employee_id)

    def work_records(self):
        self._require("work_records")
        return [WorkRecord(*row) for row in self._query(
            "SELECT * FROM bookshop_ui.work_records ORDER BY event_date DESC, id DESC"
        )]

    def work_employees(self):
        self._require("work_records")
        return self._query("SELECT id, name FROM bookshop_ui.employees ORDER BY name, id")

    def work_fields(self, record_id=None):
        self._require("work_records", "update" if record_id is not None else "create")
        options = {code: self._hr_options(code) for code in HR_REFERENCES}
        options["employees"] = self.work_employees()
        existing = self._personnel_draft("Запись в трудовой книжке", "Запись_ID", WORK_FIELDS,
                                         WorkDraft, record_id)
        return options, existing

    def save_work_record(self, draft, record_id=None):
        self._require("work_records", "update" if record_id is not None else "create")
        return self._save_row(
            "Запись в трудовой книжке", "Запись_ID",
            [(column, getattr(draft, attr)) for column, attr in WORK_FIELDS], record_id
        )

    def delete_work_record(self, record_id):
        self._require("work_records", "delete")
        self._delete_row("Запись в трудовой книжке", "Запись_ID", record_id)

    def _hr_options(self, code):
        from psycopg import sql

        table = HR_REFERENCES[code]
        return self._query(sql.SQL('SELECT {}, "Наименование" FROM {} ORDER BY 2, 1').format(
            sql.Identifier(table + "_ID"), sql.Identifier("public", table)
        ))

    def hr_entries(self, code):
        self._require(code)
        return [NamedEntry(*row) for row in self._hr_options(code)]

    def save_hr_entry(self, code, name, entry_id=None):
        self._require(code, "update" if entry_id is not None else "create")
        table = HR_REFERENCES[code]
        return self._save_row(table, table + "_ID", [("Наименование", name)], entry_id)

    def delete_hr_entry(self, code, entry_id):
        self._require(code, "delete")
        table = HR_REFERENCES[code]
        self._delete_row(table, table + "_ID", entry_id)

    def _personnel_draft(self, table, key, fields, constructor, entry_id):
        from psycopg import sql

        if entry_id is None:
            return None
        rows = self._query(sql.SQL("SELECT {} FROM {} WHERE {} = %s").format(
            sql.SQL(", ").join(sql.Identifier(name) for name, _ in fields),
            sql.Identifier("public", table), sql.Identifier(key)
        ), (entry_id,))
        if not rows:
            raise UserError("Запись уже удалена.")
        return constructor(*rows[0])

    def _save_row(self, table, key, fields, entry_id):
        from psycopg import sql

        names = [sql.Identifier(name) for name, _ in fields]
        values = tuple(value for _, value in fields)
        relation = sql.Identifier("public", table)
        result_key = sql.Identifier(key)
        if entry_id is None:
            statement = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING {}").format(
                relation, sql.SQL(", ").join(names),
                sql.SQL(", ").join(sql.Placeholder() for _ in names), result_key
            )
        else:
            statement = sql.SQL("UPDATE {} SET {} WHERE {} = %s RETURNING {}").format(
                relation, sql.SQL(", ").join(sql.SQL("{} = %s").format(name) for name in names),
                result_key, result_key
            )
            values = (*values, entry_id)
        rows = self._query(statement, values)
        if not rows:
            raise UserError("Запись уже удалена.")
        return rows[0][0]

    def _delete_row(self, table, key, entry_id):
        from psycopg import sql

        result = self._query(sql.SQL("DELETE FROM {} WHERE {} = %s RETURNING {}").format(
            sql.Identifier("public", table), sql.Identifier(key), sql.Identifier(key)
        ), (entry_id,))
        if not result:
            raise UserError("Запись уже удалена.")
