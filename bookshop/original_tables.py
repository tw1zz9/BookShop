"""Read the original PostgreSQL tables and display the two junction tables."""

from .commerce import UserError


PAGE_SIZE = 200
LINKS = {
    "author_books": ("Автор - Книга", """
        SELECT link."Автор - Книга_ID", link."Книга_ID", link."Автор_ID",
               b."Название" AS "Книга",
               concat_ws(' ', a."Фамилия", a."Имя", a."Отчество") AS "Автор"
        FROM public."Автор - Книга" AS link
        JOIN public."Книга" AS b USING ("Книга_ID")
        JOIN public."Автор" AS a USING ("Автор_ID")
    """),
    "order_copies": ("Заказ - Экземпляр", """
        SELECT line.id AS "Заказ - Экземпляр_ID", line.order_id AS "Заказ_ID",
               line.copy_id AS "Экземпляр_ID", orders.number AS "Номер заказа",
               line.title AS "Книга", line.price AS "Цена позиции"
        FROM bookshop_ui.order_lines AS line
        JOIN bookshop_ui.orders AS orders ON orders.id = line.order_id
    """),
}


class PostgresOriginalTables:
    def original_table_names(self):
        self._require("original_tables")
        return [row[0] for row in self._query("""
            SELECT c.relname
            FROM pg_catalog.pg_class AS c
            JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p', 'v', 'm')
              AND pg_catalog.has_table_privilege(c.oid, 'SELECT')
            ORDER BY c.relkind NOT IN ('r', 'p'), c.relname
        """)]

    def original_table(self, section, table, search="", offset=0, sort=None, reverse=False):
        from psycopg import sql

        self._require(section)
        if section in LINKS:
            source = sql.SQL("({})").format(sql.SQL(LINKS[section][1]))
        elif section == "original_tables" and table in self.original_table_names():
            source = sql.Identifier("public", table)
        else:
            raise UserError("Эта таблица недоступна.")

        order = sql.SQL("1")
        if sort is not None:
            order = sql.Identifier(sort)
        direction = sql.SQL("DESC" if reverse else "ASC")
        statement = sql.SQL("""
            SELECT original.*
            FROM {} AS original
            WHERE %s = '' OR pg_catalog.strpos(pg_catalog.lower(original::text), pg_catalog.lower(%s)) > 0
            ORDER BY {} {}, 1
            LIMIT %s OFFSET %s
        """).format(source, order, direction)
        return self._select_result(statement, (search, search, PAGE_SIZE + 1, offset))
