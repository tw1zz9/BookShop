"""Documents workspace with typed preview and export."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .i18n import current_language, tr
from . import styles
from .editors import as_date
from .reports import DEFAULT_SELECT, REPORT_ACTIONS, format_cell, period_default, query_report, save_xlsx
from .commerce import UserError


class Documents:
    def __init__(self, app, item):
        self.app, self.item = app, item
        self.action = item.handler
        self.result = None
        self.data = None
        self.number = tk.StringVar()
        self.start = tk.StringVar()
        self.end = tk.StringVar()
        self.metadata = tk.StringVar()
        page = app.page
        ttk.Label(page, text=tr('Документы'), style="Title.TLabel").pack(anchor="w")
        navigation = ttk.Frame(page, padding=(0, 9, 0, 10))
        navigation.pack(fill="x")
        for report in app.menu:
            if report.handler in REPORT_ACTIONS:
                ttk.Button(navigation, text=tr(report.label), command=lambda entry=report: app.open_page(entry),
                           style="ActiveNav.TButton" if report.code == item.code else "TButton").pack(
                    side="left", padx=(0, 6))
        toolbar = ttk.Frame(page, padding=(0, 4, 0, 8))
        toolbar.pack(fill="x")
        command_area = toolbar
        if self.action == "order_document":
            ttk.Label(toolbar, text=tr('Номер заказа'), style="Quiet.TLabel").pack(side="left", padx=(0, 9))
            self.order = ttk.Combobox(toolbar, textvariable=self.number, state="readonly", width=24)
            self.order.pack(side="left")
            self.order.bind("<<ComboboxSelected>>", lambda _: self.preview())
        elif self.action == "sales_document":
            self.date_field(toolbar, tr('С'), self.start)
            self.date_field(toolbar, tr('По'), self.end)
        elif self.action == "sql_report":
            note = 'Имена таблиц PostgreSQL. Используйте двойные кавычки, например "Книга".'
            ttk.Label(page, text=tr(note),
                      style="Quiet.TLabel").pack(anchor="w", pady=(0, 5))
            editor_row = ttk.Frame(page)
            editor_row.pack(fill="x", pady=(0, 7))
            editor_row.columnconfigure(0, weight=1)
            self.editor = tk.Text(editor_row, height=4, width=40, wrap="none", undo=True,
                                  background=styles.WHITE, foreground=styles.INK, insertbackground=styles.INK,
                                  selectbackground=styles.SELECTION, selectforeground=styles.INK,
                                  padx=11, pady=7, borderwidth=1, relief="solid")
            self.editor.grid(row=0, column=0, sticky="nsew")
            command_area = ttk.Frame(editor_row)
            command_area.grid(row=0, column=1, sticky="n", padx=(10, 0))
            self.editor.insert("1.0", DEFAULT_SELECT)
            self.editor.bind("<Control-Return>", self.submit_sql)
        export = ttk.Button(toolbar, text=tr('Экспорт XLSX'), command=self.export)
        export.pack(side="right")
        export.state(["disabled"])
        self.export_button = export
        query_label = tr("Выполнить запрос") if current_language() == "en" else "Выполнить"
        command = ttk.Button(command_area, text=query_label if self.action == "sql_report" else tr("Сформировать"),
                             style="Primary.TButton", command=self.reload)
        command.pack(side="right", padx=(0, 8))
        self.reload_button = command
        ttk.Label(page, textvariable=self.metadata, style="Quiet.TLabel").pack(anchor="w", pady=(0, 7))
        table = ttk.Frame(page, style="Panel.TFrame")
        table.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(table, show="headings", selectmode="browse")
        self.tree.tag_configure("stripe", background=styles.current.stripe)
        vertical = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        horizontal = ttk.Scrollbar(table, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        self.reload()

    def submit_sql(self, _event):
        self.reload()
        return "break"

    @staticmethod
    def date_field(parent, label, variable):
        ttk.Label(parent, text=label, style="Quiet.TLabel").pack(side="left", padx=(0, 7))
        ttk.Entry(parent, textvariable=variable, width=13).pack(side="left", padx=(0, 13))

    def reload(self):
        if self.app.future:
            return
        sql = self.editor.get("1.0", "end-1c") if self.action == "sql_report" else None

        def load():
            if sql is not None:
                return None, self.app.store.select_report(sql)
            return self.app.store.report_data(self.action), None

        self.export_button.state(["disabled"])
        self.app.run(load, self.loaded, self.failed, self.reload_button)

    def failed(self, message):
        self.tree.delete(*self.tree.get_children())
        self.tree.configure(columns=())
        self.result = None
        self.metadata.set(message)
        self.app.status.set(tr('Документ не сформирован.'))
        self.export_button.state(["disabled"])

    def loaded(self, payload):
        self.data, result = payload
        if self.action == "order_document":
            numbers = [row[0] for row in self.data["orders"]]
            self.order.configure(values=numbers)
            if self.number.get() not in numbers:
                self.number.set(numbers[0] if numbers else "")
        if self.action == "sales_document" and not self.start.get():
            start, end = period_default(self.data["orders"])
            self.start.set(start.strftime("%d.%m.%Y"))
            self.end.set(end.strftime("%d.%m.%Y"))
        if result is not None:
            self.render(result)
        else:
            self.preview()

    def preview(self):
        if self.data is None:
            return
        try:
            selection = None
            if self.action == "sales_document":
                selection = as_date(self.start.get()), as_date(self.end.get())
            if self.action == "order_document":
                selection = self.number.get()
                if not selection:
                    self.failed(tr('Нет заказов для формирования документа.'))
                    return
            self.render(query_report(self.action, self.data, selection))
        except UserError as error:
            self.failed(str(error))

    def render(self, report):
        self.sort_column = None
        self.sort_reverse = False
        keys = [f"column-{i}" for i in range(len(report.columns))]
        self.tree.configure(columns=keys)
        for i, label in enumerate(report.columns):
            self.tree.heading(keys[i], text=label, anchor="e" if label.endswith("₽") else "w",
                              command=lambda column=i: self.sort(column))
            longest = max((len(format_cell(row[i])) for row in report.rows[:70]), default=0)
            width = min(300, max(110, (max(len(label), longest) + 3) * 8))
            self.tree.column(keys[i], width=width, minwidth=85,
                             anchor="e" if label.endswith("₽") else "w")
        self.show_rows(report)
        self.metadata.set(" · ".join(part for part in (report.title, report.caption) if part))
        status = tr('Строк: {0}').format(len(report.rows)) if report.rows else tr('По выбранным параметрам строк нет.')
        self.app.status.set(status)
        self.export_button.state(["!disabled"] if report.rows else ["disabled"])

    def show_rows(self, report):
        self.result = report
        self.tree.delete(*self.tree.get_children())
        for index, row in enumerate(report.rows):
            self.tree.insert("", "end", values=[format_cell(value) for value in row],
                             tags=("stripe",) if index % 2 else ())

    def sort(self, column):
        if self.result is None:
            return
        self.sort_reverse = self.sort_column == column and not self.sort_reverse
        self.sort_column = column
        for index, label in enumerate(self.result.columns):
            marker = ""
            if index == column:
                marker = "  ▼" if self.sort_reverse else "  ▲"
            self.tree.heading(f"column-{index}", text=label + marker)

        def key(row):
            value = row[column]
            if value is None:
                return not self.sort_reverse, 0, 0
            if isinstance(value, (int, float, Decimal)):
                return self.sort_reverse, 0, value
            if isinstance(value, date):
                return self.sort_reverse, 1, value.toordinal()
            return self.sort_reverse, 2, format_cell(value).casefold()

        rows = sorted(self.result.rows, key=key, reverse=self.sort_reverse)
        self.show_rows(replace(self.result, rows=rows))

    def export(self):
        if self.result is None or not self.result.rows:
            return
        path = filedialog.asksaveasfilename(parent=self.app.root, defaultextension=".xlsx",
                                            filetypes=[(tr('Книга Excel'), "*.xlsx")],
                                            initialfile=self.result.title.replace("/", "-") + ".xlsx")
        if not path:
            return
        result = self.result

        def save():
            try:
                save_xlsx(result, path)
            except (OSError, ValueError, ImportError):
                raise UserError(tr('Не удалось сохранить XLSX. Проверьте путь и закройте файл, если он открыт.')) from None

        self.app.run(save, lambda _: self.app.status.set(tr('Документ сохранён в XLSX.')),
                     lambda text: messagebox.showwarning(tr('Экспорт'), text, parent=self.app.root),
                     self.export_button)
