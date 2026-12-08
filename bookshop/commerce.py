"""Book editing and order workflows."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .i18n import tr

class UserError(Exception):
    """An error that can be presented without exposing database details."""

    def __str__(self):
        return tr(super().__str__())

LITERATURE = ("Учебная", "Научная", "Художественная", "Справочная", "Другая")
CLOSED = ("Выполнен", "Отменен")


@dataclass(frozen=True)
class Order:
    id: int
    number: str
    customer: str
    created: date
    due: date
    status: str
    amount: Decimal
    customer_id: int
    employee_id: int
    completed: date | None = None


@dataclass(frozen=True)
class OrderLine:
    id: int
    copy_id: int
    title: str
    price: Decimal
    book_id: int | None = None


@dataclass(frozen=True)
class BookDraft:
    title: str
    year: int
    genre_id: int
    publisher_id: int
    city_id: int
    kind: str
    cost: Decimal
    price: Decimal


@dataclass(frozen=True)
class OrderDraft:
    number: str
    customer_id: int
    employee_id: int
    created: date
    due: date


class PostgresCommerce:
    def book_fields(self, book_id=None):
        self._require("catalog", "update" if book_id is not None else "create")
        options = {
            "genres": self._query('SELECT "Жанр_ID", "Наименование" FROM public."Жанр" ORDER BY 2'),
            "publishers": self._query('SELECT "Издательство_ID", "Название издательства" '
                                      'FROM public."Издательство" ORDER BY 2'),
            "cities": self._query('SELECT "Город_ID", "Название города" FROM public."Город" ORDER BY 2'),
        }
        if book_id is None:
            return options, None
        rows = self._query(
            """SELECT "Название", "Год издания", "Жанр_ID", "Издательство_ID", "Город издания_ID",
                      "Вид литературы", "Цена закупочная", "Цена продажная"
               FROM public."Книга" WHERE "Книга_ID" = %s""", (book_id,)
        )
        if not rows:
            raise UserError("Книга уже удалена. Обновите каталог.")
        return options, BookDraft(*rows[0])

    def save_book(self, draft, book_id=None):
        self._require("catalog", "update" if book_id is not None else "create")
        values = (draft.title, draft.year, draft.genre_id, draft.publisher_id, draft.city_id,
                  draft.kind, draft.cost, draft.price)
        if book_id is None:
            return self._query(
                """INSERT INTO public."Книга" (
                     "Название", "Год издания", "Жанр_ID", "Издательство_ID", "Город издания_ID",
                     "Вид литературы", "Цена закупочная", "Цена продажная")
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING "Книга_ID" """, values
            )[0][0]
        rows = self._query(
            """UPDATE public."Книга"
               SET ("Название", "Год издания", "Жанр_ID", "Издательство_ID", "Город издания_ID",
                    "Вид литературы", "Цена закупочная", "Цена продажная") = (%s,%s,%s,%s,%s,%s,%s,%s)
               WHERE "Книга_ID" = %s RETURNING "Книга_ID" """, (*values, book_id)
        )
        if not rows:
            raise UserError("Книга уже удалена. Обновите каталог.")
        return book_id

    def delete_book(self, book_id):
        self._require("catalog", "delete")
        rows = self._query(
            'DELETE FROM public."Книга" WHERE "Книга_ID" = %s RETURNING "Книга_ID"', (book_id,)
        )
        if not rows:
            raise UserError("Книга уже удалена. Обновите каталог.")

    def orders(self):
        self._require("orders")
        return [Order(*row) for row in self._query(
            "SELECT * FROM bookshop_ui.orders ORDER BY created DESC, number"
        )]

    def order_lines(self, order_id):
        self._require("orders")
        return [OrderLine(*row) for row in self._query(
            "SELECT id, copy_id, title, price FROM bookshop_ui.order_lines WHERE order_id = %s ORDER BY id",
            (order_id,)
        )]

    def order_snapshot(self):
        orders = self.orders()
        grouped = {}
        for order_id, *line in self._query(
            "SELECT order_id, id, copy_id, title, price FROM bookshop_ui.order_lines ORDER BY id"
        ):
            grouped.setdefault(order_id, []).append(OrderLine(*line))
        return orders, grouped

    def order_fields(self, editing=False):
        self._require("orders", "update" if editing else "create")
        return {
            "customers": self._query("SELECT id, label FROM bookshop_ui.customers ORDER BY label, id"),
            "staff": self._query("SELECT id, label FROM bookshop_ui.staff_labels ORDER BY label, id"),
        }

    def save_order(self, draft, order_id=None):
        self._require("orders", "update" if order_id is not None else "create")
        values = (draft.number, draft.customer_id, draft.employee_id, draft.created, draft.due)
        if order_id is None:
            return self._query(
                """INSERT INTO public."Заказ" ("Номер заказа", "Заказчик_ID", "Сотрудник_ID",
                   "Дата заказа", "Плановая дата выполнения", "Сумма к оплате")
                   VALUES (%s,%s,%s,%s,%s,0) RETURNING "Заказ_ID" """, values
            )[0][0]
        rows = self._query(
            """UPDATE public."Заказ"
               SET ("Номер заказа", "Заказчик_ID", "Сотрудник_ID",
                    "Дата заказа", "Плановая дата выполнения") = (%s,%s,%s,%s,%s)
               WHERE "Заказ_ID" = %s AND "Статус" NOT IN ('Выполнен', 'Отменен')
               RETURNING "Заказ_ID" """, (*values, order_id)
        )
        if not rows:
            raise UserError("Заказ закрыт или уже удалён.")
        return order_id

    def change_order(self, order_id, action, target=None):
        self._require("orders", "delete" if action == "delete" else "update")
        self._query("SELECT bookshop_ui.change_order(%s, %s, %s)", (order_id, action, target))
