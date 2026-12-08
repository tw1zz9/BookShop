"""Catalog records and storage implementations."""

from dataclasses import dataclass
from decimal import Decimal


from .commerce import PostgresCommerce, UserError
from .reports import PostgresReporting
from .warehouse import PostgresWarehouse
from .clients import PostgresClients
from .personnel import PostgresPersonnel
from .catalog_refs import PostgresReferences
from .account import PostgresAccount
from .original_tables import PostgresOriginalTables


@dataclass(frozen=True)
class MenuItem:
    code: str
    parent_code: str | None
    label: str
    handler: str | None
    position: int
    can_create: bool = False
    can_update: bool = False
    can_delete: bool = False
    module_name: str | None = None
    entry_point: str | None = None
    dll_name: str | None = None
    export_name: str | None = None


@dataclass(frozen=True)
class Book:
    id: int
    title: str
    year: int
    genre: str
    publisher: str
    authors: str
    price: Decimal
    available: int
    reserved: int


@dataclass(frozen=True)
class Genre:
    id: int
    name: str


def genre_name(value: str) -> str:
    name = value.strip()
    if not name:
        raise UserError("Введите название жанра.")
    if len(name) > 100:
        raise UserError("Название должно содержать не более 100 символов.")
    return name


class PostgresStore(PostgresCommerce, PostgresReporting, PostgresWarehouse, PostgresClients,
                    PostgresPersonnel, PostgresReferences, PostgresAccount, PostgresOriginalTables):
    def __init__(self, host, port, database, login, password):
        try:
            import psycopg
        except ImportError:
            raise UserError("Установите зависимости из requirements.txt для подключения к PostgreSQL.") from None
        self.driver = psycopg
        try:
            self.connection = psycopg.connect(
                host=host, port=port, dbname=database, user=login, password=password,
                connect_timeout=5, autocommit=True, options="-c statement_timeout=7000",
            )
        except psycopg.OperationalError:
            raise UserError("Вход не выполнен. Проверьте сервер, имя базы, логин и пароль.") from None
        self.identity = login
        self.source = database
        try:
            if not self.menu():
                raise UserError("Для этой учётной записи нет доступных разделов.")
        except Exception:
            self.close()
            raise

    def _query(self, statement, params=()):
        try:
            with self.connection.cursor() as cursor:
                cursor.execute(statement, params)
                return cursor.fetchall() if cursor.description else []
        except self.driver.errors.UndefinedFunction as error:
            if "allowed_menu_dll_routes" in (error.diag.message_primary or ""):
                raise UserError("Не загружены точки входа DLL. Примените миграцию 012_menu_dlls.sql.") from None
            if "allowed_menu_routes" in (error.diag.message_primary or ""):
                raise UserError("Не загружено описание модулей. Примените миграцию 011_menu_routes.sql.") from None
            raise UserError("В базе отсутствует меню BookShop. Проверьте миграцию 001.") from None
        except self.driver.errors.InsufficientPrivilege:
            raise UserError("Эта операция недоступна для вашей роли.") from None
        except self.driver.errors.UniqueViolation:
            raise UserError("Запись с таким уникальным значением уже есть.") from None
        except self.driver.errors.ForeignKeyViolation:
            raise UserError("Операция невозможна из-за связанной записи.") from None
        except self.driver.errors.CheckViolation as error:
            message = error.diag.message_primary if not error.diag.constraint_name else None
            raise UserError(message or "Данные нарушают правила базы.") from None
        except self.driver.OperationalError:
            raise UserError("Связь с сервером прервана или запрос занял слишком много времени.") from None
        except self.driver.Error:
            raise UserError("Операцию не удалось выполнить. Проверьте состояние базы и применённые миграции.") from None

    def menu(self):
        return [MenuItem(*row) for row in self._query(
            "SELECT * FROM bookshop_ui.allowed_menu_dll_routes() ORDER BY sort_order, code"
        )]

    def books(self):
        self._require("catalog")
        return [Book(*row) for row in self._query(
            """SELECT id, title, year, genre, publisher, authors, price, available, reserved
               FROM bookshop_ui.catalog ORDER BY title, id"""
        )]

    def genres(self):
        self._require("genres")
        return [Genre(*row) for row in self._query(
            'SELECT "Жанр_ID", "Наименование" FROM public."Жанр" ORDER BY "Наименование", "Жанр_ID"'
        )]

    def save_genre(self, name, genre_id=None):
        name = genre_name(name)
        if genre_id is None:
            self._require("genres", "create")
            self._query('INSERT INTO public."Жанр" ("Наименование") VALUES (%s)', (name,))
        else:
            self._require("genres", "update")
            result = self._query(
                'UPDATE public."Жанр" SET "Наименование" = %s WHERE "Жанр_ID" = %s RETURNING "Жанр_ID"',
                (name, genre_id),
            )
            if not result:
                raise UserError("Запись уже изменилась или была удалена. Обновите список.")

    def delete_genre(self, genre_id):
        self._require("genres", "delete")
        result = self._query(
            'DELETE FROM public."Жанр" WHERE "Жанр_ID" = %s RETURNING "Жанр_ID"', (genre_id,)
        )
        if not result:
            raise UserError("Запись уже удалена. Обновите список.")

    def _require(self, code, action=None):
        entry = next((item for item in self.menu() if item.code == code), None)
        if not entry or (action and not getattr(entry, f"can_{action}")):
            raise UserError("Эта операция недоступна для вашей роли.")

    def close(self):
        self.connection.close()
