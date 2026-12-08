"""Report queries, an isolated SELECT workspace, and XLSX export."""

from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
import sqlite3
import tempfile


from .i18n import tr
from .analytics_data import make_chart
from .commerce import UserError


REPORT_ACTIONS = ("order_document", "sales_document", "stock_document", "sql_report")
REPORT_HEADERS = {
    "order_document": ("Книга", "Экз.", "Цена позиции, ₽", "Сумма, ₽"),
    "sales_document": ("Номер заказа", "Заказчик", "Дата выполнения", "К оплате, ₽"),
    "stock_document": ("Книга", "Жанр", "Автор", "Издательство", "Доступно", "В резерве", "Всего"),
}
SOURCES = {
    "orders": (
        "CREATE TABLE orders (number TEXT, customer TEXT, created TEXT, due TEXT, "
        "status TEXT, completed TEXT, amount REAL)",
        "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?)"
    ),
    "order_lines": (
        "CREATE TABLE order_lines (number TEXT, title TEXT, price REAL)",
        "INSERT INTO order_lines VALUES (?, ?, ?)"
    ),
    "stock": (
        "CREATE TABLE stock (title TEXT, genre TEXT, authors TEXT, publisher TEXT, "
        "available INTEGER, reserved INTEGER, price REAL)",
        "INSERT INTO stock VALUES (?, ?, ?, ?, ?, ?, ?)"
    ),
}
MAX_SQL_ROWS = 500
DEFAULT_SELECT = 'SELECT "Название", "Год издания", "Цена продажная", "Остаток"\nFROM "Книга"\nORDER BY "Название";'


@dataclass(frozen=True)
class Report:
    title: str
    columns: tuple
    rows: list
    caption: str = ""
    limited: bool = False


def period_default(orders):
    dates = [row[5] for row in orders if row[5]]
    if dates:
        return min(dates), max(dates)
    end = date.today()
    return end - timedelta(days=90), end


def date_range(start, end):
    if start > end:
        raise UserError(tr('Дата начала должна быть раньше даты окончания или совпадать с ней.'))
    return start, end


ORDER_QUERY = """
    SELECT title, count(*), price, round(sum(price), 2)
    FROM order_lines WHERE number = ?
    GROUP BY title, price ORDER BY title, price
"""
SALES_QUERY = """
    SELECT number, customer, completed, amount
    FROM orders
    WHERE status = 'Выполнен' AND completed BETWEEN ? AND ?
    ORDER BY completed, number
"""
STOCK_QUERY = """
    SELECT title, genre, authors, publisher, available, reserved, available + reserved
    FROM stock ORDER BY title, genre
"""

ANALYTICS_BOUNDS = """
    SELECT min(completed), max(completed)
    FROM bookshop_ui.report_orders
    WHERE status = 'Выполнен'
"""
ANALYTICS_MONTHLY = """
    SELECT date_trunc('month', completed::timestamp)::date AS month,
           sum(amount), count(*)
    FROM bookshop_ui.report_orders
    WHERE status = 'Выполнен' AND completed BETWEEN %s AND %s
    GROUP BY 1
    ORDER BY month
"""
ANALYTICS_TOP = """
    SELECT line.title, count(*) AS copies
    FROM bookshop_ui.report_orders AS orders
    JOIN bookshop_ui.report_lines AS line ON line.number = orders.number
    WHERE orders.status = 'Выполнен' AND orders.completed BETWEEN %s AND %s
    GROUP BY line.title
    ORDER BY copies DESC, lower(line.title), line.title COLLATE "C"
    LIMIT 5
"""


def query_report(action, data, selection=None):
    if action == "order_document":
        selected = next((row for row in data["orders"] if row[0] == selection), None)
        if selected is None:
            raise UserError(tr('Выберите номер заказа из списка.'))
        with closing(_snapshot(data)) as db:
            rows = [(name, count, Decimal(str(price)), Decimal(str(total)))
                    for name, count, price, total in db.execute(ORDER_QUERY, (selection,))]
        caption = tr('{0} · {1} · к оплате {2} ₽').format(selected[1], tr(selected[4]), format_cell(selected[6]))
        return Report(tr('Состав заказа {0}').format(selection),
                      tuple(map(tr, REPORT_HEADERS[action])), rows, caption)

    if action == "sales_document":
        start, end = date_range(*selection)
        with closing(_snapshot(data)) as db:
            rows = [(number, customer, date.fromisoformat(completed), Decimal(str(amount)))
                    for number, customer, completed, amount in db.execute(
                        SALES_QUERY, (start.isoformat(), end.isoformat()))]
        caption = tr('{0:%d.%m.%Y} — {1:%d.%m.%Y} · сумма к оплате').format(start, end)
        return Report(tr('Выполненные заказы'), tuple(map(tr, REPORT_HEADERS[action])), rows, caption)

    with closing(_snapshot(data)) as db:
        rows = db.execute(STOCK_QUERY).fetchall()
    return Report(tr('Ведомость остатков'), tuple(map(tr, REPORT_HEADERS["stock_document"])), rows,
                  tr('Текущий остаток по каталогу'))


def _sql_value(value):
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value


def _snapshot(data, sources=SOURCES):
    db = sqlite3.connect(":memory:")
    try:
        for key, rows in data.items():
            create, insert = sources[key]
            db.execute(create)
            db.executemany(insert, (tuple(_sql_value(value) for value in row) for row in rows))
        db.execute("PRAGMA query_only = ON")
        return db
    except Exception:
        db.close()
        raise




def format_cell(value):
    if value is None:
        return ""
    if isinstance(value, date):
        return value.strftime("%d.%m.%Y")
    if isinstance(value, Decimal):
        return f"{value:,.2f}".replace(",", " ").replace(".", ",")
    return str(value)


def save_xlsx(report, path):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    book = Workbook()
    sheet = book.active
    sheet.title = "BookShop"
    sheet.append([report.title])
    sheet["A1"].font = Font(bold=True, size=16, color="192A44")
    sheet.append([report.caption])
    sheet.append(list(report.columns))
    for cell in (*sheet[1], *sheet[2], *sheet[3]):
        if isinstance(cell.value, str):
            cell.data_type = "s"
    for cell in sheet[3]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(fill_type="solid", fgColor="274E79")
        cell.alignment = Alignment(wrap_text=True)
    for row in report.rows:
        sheet.append([xlsx_value(value) for value in row])
        for cell in sheet[sheet.max_row]:
            if isinstance(cell.value, str):
                cell.data_type = "s"
            elif isinstance(cell.value, date):
                cell.number_format = "DD.MM.YYYY"
    sheet.freeze_panes = "A4"
    if report.rows:
        sheet.auto_filter.ref = f"A3:{get_column_letter(len(report.columns))}{sheet.max_row}"
    for i, column in enumerate(report.columns, start=1):
        longest = max((len(format_cell(row[i - 1])) for row in report.rows[:150]), default=0)
        sheet.column_dimensions[get_column_letter(i)].width = min(55, max(15, longest + 3, len(column) + 3))
    target = Path(path)
    with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".xlsx", delete=False) as output:
        temp = Path(output.name)
    try:
        book.save(temp)
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)


def xlsx_value(value):
    if isinstance(value, datetime) and value.tzinfo is not None:
        return value.isoformat()
    if value is None or isinstance(value, (str, int, float, Decimal, date)):
        return value
    return str(value)


class PostgresReporting:
    def _select_result(self, statement, params=(), maximum=MAX_SQL_ROWS):
        try:
            with self.connection.transaction():
                self._query("SET TRANSACTION READ ONLY")
                self._query("SET LOCAL search_path TO public, pg_catalog")
                self._query("SET LOCAL statement_timeout = '3s'")
                with self.connection.cursor() as cursor:
                    cursor.execute(statement, params or None, prepare=True)
                    return tuple(column.name for column in cursor.description), cursor.fetchmany(maximum + 1)
        except self.driver.errors.QueryCanceled:
            raise UserError("Запрос выполнялся слишком долго. Уточните выборку.") from None
        except self.driver.Error as error:
            raise UserError(tr("Проверьте запрос: {0}").format(error.diag.message_primary or str(error))) from None

    def select_report(self, text):
        from psycopg import sql

        self._require("sql_report")
        text = text.strip().removesuffix(";").rstrip()
        if not text:
            raise UserError("Введите запрос SELECT.")
        if len(text) > 20_000 or "\x00" in text:
            raise UserError("Запрос слишком длинный или содержит недопустимые символы.")
        # PostgreSQL parses this as one subquery. The transaction also blocks writes inside it.
        statement = sql.SQL("SELECT * FROM (\n{}\n) AS bookshop_result LIMIT 501").format(sql.SQL(text))
        columns, rows = self._select_result(statement)
        limited = len(rows) > MAX_SQL_ROWS
        return Report(tr('Результат SELECT'), columns, rows[:MAX_SQL_ROWS],
                      tr('Первые {0} строк').format(MAX_SQL_ROWS) if limited else "", limited)

    def dashboard(self, period=None):
        with self.connection.transaction():
            self._query("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            self._require("analytics")
            if period is None:
                first, last = self._query(ANALYTICS_BOUNDS)[0]
                period = (first, last) if first is not None else period_default(())
            start, end = date_range(*period)
            monthly = self._query(ANALYTICS_MONTHLY, (start, end))
            titles = self._query(ANALYTICS_TOP, (start, end))
        return make_chart(start, end, monthly, titles)

    def report_data(self, action):
        self._require(action)
        data = {}
        with self.connection.transaction():
            self._query("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            if action in ("order_document", "sales_document"):
                data["orders"] = self._query(
                    "SELECT number, customer, created, due, status, completed, amount "
                    "FROM bookshop_ui.report_orders ORDER BY created DESC, number"
                )
            if action == "order_document":
                data["order_lines"] = self._query(
                    "SELECT number, title, price FROM bookshop_ui.report_lines"
                )
            if action == "stock_document":
                data["stock"] = self._query(
                    "SELECT title, genre, authors, publisher, available, reserved, price "
                    "FROM bookshop_ui.catalog"
                )
        return data
