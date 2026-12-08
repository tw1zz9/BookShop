"""Verify menu, table visibility and operation restrictions on a seeded PostgreSQL copy."""

from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch

from bookshop.catalog_refs import REFERENCES
from bookshop.commerce import UserError
from bookshop.personnel import HR_REFERENCES
from bookshop.reports import REPORT_ACTIONS, period_default, query_report
from bookshop.original_tables_ui import WORKSPACES
from bookshop.storage import PostgresStore
from bookshop.ui import Bookshop
from test_login import LoginChecks, descendants


def getters(store):
    tables = {
        "catalog": store.books,
        "genres": store.genres,
        "orders": store.orders,
        "clients": store.clients,
        "receipts": store.receipts,
        "suppliers": store.suppliers,
        "copies": store.copies,
        "authors": store.authors,
        "employees": store.employees,
        "work_records": store.work_records,
    }
    tables.update({code: lambda key=code: store.references(key) for code in REFERENCES})
    tables.update({code: lambda key=code: store.hr_entries(key) for code in HR_REFERENCES})
    return tables


def assert_denied(operation):
    try:
        operation()
    except UserError as error:
        assert "недоступна для вашей роли" in str(error), error
    else:
        raise AssertionError("Operation was permitted")


def check_session(app, case, store):
    app.open_store(store)
    case.settle()
    allowed = {item.code: item for item in store.menu()}
    assert app.menu == list(allowed.values())
    for code, read in getters(store).items():
        item = allowed.get(code)
        if item is None:
            assert_denied(read)
            continue
        rows = read()
        case.page(code)
        table = case.widget(ttk.Treeview)
        assert len(table.get_children()) == len(rows), (store.identity, code)
        assert app.search_field is not None
        if rows:
            table.selection_set(table.get_children()[0])
            table.event_generate("<<TreeviewSelect>>")
            app.root.update()
            first_column = table.item(table.get_children()[0], "values")[0]
            app.search_field.insert(0, first_column)
            assert table.get_children(), (store.identity, code, first_column)
            app.search_field.delete(0, "end")
            assert len(table.get_children()) == len(rows)
        buttons = {w.cget("text") for w in descendants(app.page)
                   if isinstance(w, (ttk.Button, ttk.Menubutton))}
        for verb, attr in (("Изменить", "can_update"), ("Удалить", "can_delete")):
            assert (verb in buttons) == getattr(item, attr), (store.identity, code, verb)
        create_prefixes = ("Добавить", "Новый", "Новая", "Принять поставку")
        visible = any(text.startswith(create_prefixes) and text != "Добавить из наличия"
                      and (code != "clients" or text != "Новый заказ")
                      for text in buttons)
        assert visible == item.can_create, (store.identity, code, buttons)
        for action in ("create", "update", "delete"):
            if not getattr(item, f"can_{action}"):
                assert_denied(lambda: store._require(code, action))

    assert {"documents", "analytics", "order_document", "sales_document", "stock_document"} <= allowed.keys()
    assert ("sql_report" in allowed) == (store.identity == "shop_owner")
    for action in REPORT_ACTIONS:
        if action not in allowed:
            assert_denied(lambda: store.report_data(action))
            continue
        case.page(action)
        data = store.report_data(action)
        if action != "sql_report":
            selection = None
            if action == "order_document":
                selection = next(row[0] for row in data["order_lines"])
                picker = case.widget(ttk.Combobox)
                picker.set(selection)
                picker.event_generate("<<ComboboxSelected>>")
                case.settle()
            if action == "sales_document":
                selection = period_default(data["orders"])
            report = query_report(action, data, selection)
            assert report.columns and report.rows, (store.identity, action)
            assert len(case.widget(ttk.Treeview).get_children()) == len(report.rows)
            with TemporaryDirectory() as folder:
                target = Path(folder) / "document.xlsx"
                with patch("bookshop.documents_ui.filedialog.asksaveasfilename", return_value=str(target)):
                    case.widget(ttk.Button, "Экспорт XLSX").invoke()
                    case.settle()
                assert target.read_bytes().startswith(b"PK")
            continue
        assert store.select_report('SELECT COUNT(*) FROM "Книга"').rows[0][0] > 0
        assert not store.select_report('SELECT "Название" FROM "Книга" WHERE 1 = 0').rows

    if "original_tables" in allowed:
        expected = set(WORKSPACES)
        assert expected <= set(store.original_table_names())
        for name in expected:
            columns, rows = store.original_table("original_tables", name)
            assert columns and rows, name
        case.page("original_tables")
        picker = case.widget(ttk.Combobox)
        assert expected <= set(picker["values"])
        picker.set("Физическое лицо")
        picker.event_generate("<<ComboboxSelected>>")
        case.settle()
        assert case.widget(ttk.Treeview).get_children()
    else:
        assert_denied(store.original_table_names)

    for section, table in (("author_books", "Автор - Книга"), ("order_copies", "Заказ - Экземпляр")):
        if section in allowed:
            case.page(section)
            assert case.widget(ttk.Treeview).get_children()
            columns, rows = store.original_table(section, table)
            assert "Книга" in columns and rows
        else:
            assert_denied(lambda: store.original_table(section, table))
    case.page("analytics")
    canvas = case.widget(tk.Canvas)
    deadline = time.monotonic() + 3
    while not canvas.find_all() and time.monotonic() < deadline:
        app.root.update()
        time.sleep(.025)
    assert canvas.find_all(), (store.identity, "analytics canvas")
    chart = store.dashboard()
    assert chart.months and chart.titles
    future = chart.end + timedelta(days=365)
    assert store.dashboard((future, future)).order_count == 0
    with TemporaryDirectory() as folder:
        for label, magic in (("PNG", b"\x89PNG"), ("PDF", b"%PDF-")):
            target = Path(folder) / f"chart.{label.lower()}"
            with patch("bookshop.analytics_ui.filedialog.asksaveasfilename", return_value=str(target)):
                case.widget(ttk.Button, label).invoke()
                case.settle()
            assert target.read_bytes().startswith(magic), (store.identity, label)
    return sum(code in allowed for code in getters(store))


def verify_live_tables(port, logins):
    case = LoginChecks()
    with TemporaryDirectory() as profile, patch.dict("os.environ", BOOKSHOP_CONFIG_DIR=profile):
        case.root = tk.Tk()
        case.app = Bookshop(case.root)
        errors = []
        case.root.report_callback_exception = lambda _type, error, _traceback: errors.append(error)
        visits = 0
        try:
            for user, password in logins.items():
                store = PostgresStore("127.0.0.1", port, "book_shop_dev", user, password)
                try:
                    visits += check_session(case.app, case, store)
                    case.app.logout()
                    case.settle()
                finally:
                    store.close()
            assert not errors, errors
        finally:
            case.app.close()
    print(f"PostgreSQL GUI matrix: {visits} allowed table visits across {len(logins)} roles.", flush=True)
    print(f"All {len(logins)} roles previewed and exported three XLSX documents and analytics in PNG/PDF.", flush=True)
