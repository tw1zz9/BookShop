"""Client directory and coherent personal/corporate profiles."""

from dataclasses import dataclass
from datetime import date

from .commerce import UserError


PERSON = "Физическое лицо"
COMPANY = "Юридическое лицо"
ADDRESS_FIELDS = (
    ("Телефон", "phone"), ("Номер счета", "account"), ("Город_ID", "city_id"),
    ("Улица_ID", "street_id"), ("Банк_ID", "bank_id"),
)
PROFILE_FIELDS = {
    PERSON: (
        ("Фамилия", "surname"), ("Имя", "given"), ("Отчество", "middle"),
        ("Серия паспорта", "passport_series"), ("Номер паспорта", "passport_number"),
        ("Дата выдачи", "passport_date"), ("Кем выдан", "passport_issuer"), *ADDRESS_FIELDS,
    ),
    COMPANY: (
        ("Название", "company"), ("Аббревиатура", "legal_form"), ("Дом", "building"), ("Офис", "office"),
        ("Фамилия руководителя", "surname"), ("Имя руководителя", "given"),
        ("Отчество руководителя", "middle"), *ADDRESS_FIELDS,
    ),
}


@dataclass(frozen=True)
class ClientSummary:
    id: int
    kind: str
    label: str
    city: str
    phone: str
    order_count: int


@dataclass(frozen=True)
class ClientDraft:
    kind: str
    surname: str
    given: str
    middle: str | None
    phone: str
    account: str
    city_id: int
    street_id: int
    bank_id: int
    passport_series: str | None = None
    passport_number: str | None = None
    passport_date: date | None = None
    passport_issuer: str | None = None
    company: str | None = None
    legal_form: str | None = None
    building: str | None = None
    office: str | None = None

    @property
    def label(self):
        return self.company if self.kind == COMPANY else " ".join(
            value for value in (self.surname, self.given, self.middle) if value
        )


class PostgresClients:
    def clients(self):
        self._require("clients")
        return [ClientSummary(*row) for row in self._query(
            "SELECT id, kind, label, city, phone, order_count "
            "FROM bookshop_ui.client_directory ORDER BY label, id"
        )]

    def client_fields(self, kind, client_id=None):
        from psycopg import sql

        self._require("clients", "update" if client_id is not None else "create")
        if kind not in PROFILE_FIELDS:
            raise UserError("Выберите тип клиента.")
        options = {
            "cities": self._query('SELECT "Город_ID", "Название города" FROM public."Город" ORDER BY 2'),
            "streets": self._query('SELECT "Улица_ID", "Название улицы" FROM public."Улица" ORDER BY 2'),
            "banks": self._query('SELECT "Банк_ID", "Название" FROM public."Банк" ORDER BY 2'),
        }
        if client_id is None:
            return options, None
        fields = PROFILE_FIELDS[kind]
        rows = self._query(
            sql.SQL('SELECT {} FROM {} WHERE "Заказчик_ID" = %s').format(
                sql.SQL(", ").join(sql.Identifier(column) for column, _ in fields),
                sql.Identifier("public", kind)
            ), (client_id,)
        )
        if not rows:
            raise UserError("Карточка клиента уже удалена.")
        return options, ClientDraft(kind, **dict(zip((attribute for _, attribute in fields), rows[0])))

    def save_client(self, draft, client_id=None):
        from psycopg import sql

        if draft.kind not in PROFILE_FIELDS:
            raise UserError("Выберите тип клиента.")
        self._require("clients", "update" if client_id is not None else "create")
        fields = PROFILE_FIELDS[draft.kind]
        names = [sql.Identifier(column) for column, _ in fields]
        values = tuple(getattr(draft, attribute) for _, attribute in fields)
        relation = sql.Identifier("public", draft.kind)
        try:
            with self.connection.transaction():
                if client_id is None:
                    client_id = self._query(
                        'INSERT INTO public."Заказчик" ("Тип заказчика") VALUES (%s) RETURNING "Заказчик_ID"',
                        (draft.kind,)
                    )[0][0]
                    columns = [sql.Identifier("Заказчик_ID"), *names]
                    statement = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                        relation, sql.SQL(", ").join(columns),
                        sql.SQL(", ").join(sql.Placeholder() for _ in columns)
                    )
                    self._query(statement, (client_id, *values))
                else:
                    pairs = [sql.SQL("{} = %s").format(name) for name in names]
                    updated = self._query(
                        sql.SQL('UPDATE {} SET {} WHERE "Заказчик_ID" = %s RETURNING "Заказчик_ID"').format(
                            relation, sql.SQL(", ").join(pairs)
                        ), (*values, client_id)
                    )
                    if not updated:
                        raise UserError("Карточка клиента уже удалена или тип клиента изменился.")
        except self.driver.errors.CheckViolation as error:
            raise UserError(error.diag.message_primary) from None
        return client_id

    def delete_client(self, client_id):
        from psycopg import sql

        self._require("clients", "delete")
        with self.connection.transaction():
            item = self._query(
                'SELECT "Тип заказчика" FROM public."Заказчик" WHERE "Заказчик_ID" = %s FOR UPDATE',
                (client_id,)
            )
            if not item:
                raise UserError("Клиент уже удалён.")
            if self._query('SELECT 1 FROM public."Заказ" WHERE "Заказчик_ID" = %s LIMIT 1', (client_id,)):
                raise UserError("У клиента есть заказы. Его карточку удалить нельзя.")
            self._query(sql.SQL('DELETE FROM {} WHERE "Заказчик_ID" = %s').format(
                sql.Identifier("public", item[0][0])
            ), (client_id,))
            self._query('DELETE FROM public."Заказчик" WHERE "Заказчик_ID" = %s', (client_id,))
