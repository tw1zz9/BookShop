"""General reference records and transactional links between authors and books."""

from dataclasses import dataclass

from .commerce import UserError
from .personnel import NamedEntry


REFERENCES = {
    "publishers": ("Издательство", "Название издательства", 255),
    "cities": ("Город", "Название города", 100),
    "streets": ("Улица", "Название улицы", 150),
    "banks": ("Банк", "Название", 255),
}
REFERENCE_PAGES = ("authors", *REFERENCES)
AUTHOR_FIELDS = ("Фамилия", "Имя", "Отчество")


@dataclass(frozen=True)
class Author:
    id: int
    family: str
    given: str
    middle: str | None

    @property
    def name(self):
        return " ".join(name for name in (self.family, self.given, self.middle) if name)


class PostgresReferences:
    def references(self, code):
        from psycopg import sql

        self._require(code)
        table, name, _ = REFERENCES[code]
        return [NamedEntry(*row) for row in self._query(
            sql.SQL("SELECT {}, {} FROM {} ORDER BY 2, 1").format(
                sql.Identifier(table + "_ID"), sql.Identifier(name), sql.Identifier("public", table)
            )
        )]

    def save_reference(self, code, value, row_id=None):
        self._require(code, "update" if row_id is not None else "create")
        table, column, _ = REFERENCES[code]
        return self._save_row(table, table + "_ID", [(column, value)], row_id)

    def delete_reference(self, code, row_id):
        self._require(code, "delete")
        table = REFERENCES[code][0]
        self._delete_row(table, table + "_ID", row_id)

    def authors(self):
        self._require("authors")
        return [Author(*row) for row in self._query(
            'SELECT "Автор_ID", "Фамилия", "Имя", "Отчество" FROM public."Автор" ORDER BY 2, 3, 4, 1'
        )]

    def save_author(self, value, row_id=None):
        self._require("authors", "update" if row_id is not None else "create")
        return self._save_row("Автор", "Автор_ID", list(zip(AUTHOR_FIELDS, value)), row_id)

    def delete_author(self, row_id):
        self._require("authors", "delete")
        self._delete_row("Автор", "Автор_ID", row_id)

    def book_author_options(self, book_id):
        self._require("catalog", "update")
        rows = self._query(
            """SELECT a."Автор_ID", a."Фамилия", a."Имя", a."Отчество", l."Книга_ID" IS NOT NULL
               FROM public."Автор" AS a
               LEFT JOIN public."Автор - Книга" AS l
                   ON l."Автор_ID" = a."Автор_ID" AND l."Книга_ID" = %s
               ORDER BY 2, 3, 4, 1""", (book_id,)
        )
        return [Author(*row[:4]) for row in rows], {row[0] for row in rows if row[4]}

    def save_book_authors(self, book_id, author_ids, previous_ids):
        self._require("catalog", "update")
        desired = sorted(set(author_ids))
        with self.connection.transaction():
            if not self._query('SELECT "Книга_ID" FROM public."Книга" WHERE "Книга_ID" = %s FOR UPDATE',
                               (book_id,)):
                raise UserError("Книга уже удалена. Обновите каталог.")
            current = {row[0] for row in self._query(
                'SELECT "Автор_ID" FROM public."Автор - Книга" WHERE "Книга_ID" = %s', (book_id,)
            )}
            if current != set(previous_ids):
                raise UserError("Список авторов уже изменился. Откройте окно заново.")
            removed, added = sorted(current - set(desired)), sorted(set(desired) - current)
            if removed:
                self._query('DELETE FROM public."Автор - Книга" WHERE "Книга_ID" = %s AND "Автор_ID" = ANY(%s)',
                            (book_id, removed))
            if added:
                self._query(
                    """INSERT INTO public."Автор - Книга" ("Книга_ID", "Автор_ID")
                       SELECT %s, author FROM unnest(%s::integer[]) AS author""",
                    (book_id, added)
                )
