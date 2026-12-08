"""Sales dashboard with date filters and scheduled refresh."""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .i18n import tr
from . import styles
from .charts import render
from .commerce import UserError
from .editors import as_date
from .reports import date_range, format_cell


class Analytics:
    def __init__(self, app, item):
        self.app = app
        self.start, self.end = tk.StringVar(), tk.StringVar()
        self.auto = tk.BooleanVar(value=True)
        self.chart = None
        self.image = None
        self.preview = None
        self.timer = None
        self.drawing = None
        self.container = ttk.Frame(app.page)
        self.container.pack(fill="both", expand=True)
        self.container.bind("<Destroy>", self.dispose)
        ttk.Label(self.container, text=tr(item.label), style="Title.TLabel").pack(anchor="w")
        toolbar = ttk.Frame(self.container, padding=(0, 7, 0, 8))
        toolbar.pack(fill="x")
        for label, variable in ((tr('С'), self.start), (tr('По'), self.end)):
            ttk.Label(toolbar, text=label, style="Quiet.TLabel").pack(side="left", padx=(0, 6))
            field = ttk.Entry(toolbar, width=13, textvariable=variable)
            field.pack(side="left", padx=(0, 12))
            field.bind("<Return>", lambda _: self.reload())
        self.refresh = ttk.Button(toolbar, text=tr('Обновить'), command=self.reload, style="Primary.TButton")
        self.refresh.pack(side="left", padx=(0, 12))
        ttk.Checkbutton(toolbar, text=tr('Автообновление'), variable=self.auto,
                        command=self.schedule).pack(side="left")
        self.png = ttk.Button(toolbar, text="PNG", command=lambda: self.export("PNG"))
        self.pdf = ttk.Button(toolbar, text="PDF", command=lambda: self.export("PDF"))
        self.details = ttk.Button(toolbar, text=tr('Данные графиков'), command=self.show_details)
        self.pdf.pack(side="right")
        self.png.pack(side="right", padx=(0, 7))
        self.details.pack(side="right", padx=(0, 7))
        for button in (self.png, self.pdf, self.details):
            button.state(["disabled"])
        self.canvas = tk.Canvas(self.container, background=styles.PAPER, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self.resize)
        self.reload()

    def reload(self):
        if not self.container.winfo_exists() or self.app.future is not None:
            return
        period = None
        if self.start.get() or self.end.get():
            try:
                period = date_range(as_date(self.start.get()), as_date(self.end.get()))
            except UserError as error:
                self.error(str(error))
                return

        theme = self.app.preferences.theme

        def load():
            chart = self.app.store.dashboard(period)
            try:
                image = render(chart, theme=theme)
            except (ImportError, OSError):
                raise UserError(tr('Для графиков нужны Pillow и системный шрифт с кириллицей.')) from None
            return chart, image

        self.app.status.set(tr('Загрузка аналитики…'))
        self.app.run(load, self.show, self.error, self.refresh)

    def show(self, payload):
        if not self.container.winfo_exists():
            return
        self.chart, self.image = payload
        self.start.set(self.chart.start.strftime("%d.%m.%Y"))
        self.end.set(self.chart.end.strftime("%d.%m.%Y"))
        self.draw()
        self.app.status.set(tr('Графики обновлены.') if self.chart.order_count else
                            tr('За выбранный период выполненных заказов нет.'))
        for button in (self.png, self.pdf):
            button.state(["!disabled"])
        self.details.state(["!disabled"] if self.chart.order_count else ["disabled"])
        self.schedule()

    def error(self, text):
        if not self.container.winfo_exists():
            return
        self.chart = self.image = self.preview = None
        self.canvas.delete("all")
        self.canvas.create_text(20, 25, text=text, anchor="nw", fill=styles.INK)
        self.app.status.set(text)
        for button in (self.png, self.pdf, self.details):
            button.state(["disabled"])
        self.schedule()

    def resize(self, _event):
        if self.drawing is not None:
            self.app.root.after_cancel(self.drawing)
        self.drawing = self.app.root.after(75, self.draw)

    def draw(self):
        self.drawing = None
        if self.image is None or not self.container.winfo_exists():
            return
        from PIL import Image, ImageTk

        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        scale = min(width / self.image.width, height / self.image.height)
        if scale <= .05:
            return
        size = max(1, round(scale * self.image.width)), max(1, round(scale * self.image.height))
        resized = self.image.resize(size, Image.Resampling.LANCZOS)
        self.preview = ImageTk.PhotoImage(resized)
        self.canvas.delete("all")
        self.canvas.create_image((width - size[0]) // 2, 0, anchor="nw", image=self.preview)

    def schedule(self):
        if self.timer is not None:
            self.app.root.after_cancel(self.timer)
            self.timer = None
        if self.auto.get() and self.container.winfo_exists():
            self.timer = self.app.root.after(30_000, self.tick)

    def tick(self):
        self.timer = None
        if self.app.future is not None:
            self.schedule()
        else:
            self.reload()

    def dispose(self, _event):
        for callback in (self.timer, self.drawing):
            if callback is not None:
                self.app.root.after_cancel(callback)
        self.timer = self.drawing = None

    def show_details(self):
        chart = self.chart
        if chart is None or not chart.order_count:
            return
        window = tk.Toplevel(self.container)
        window.title(tr('Данные графиков'))
        window.transient(self.app.root)
        window.minsize(560, 300)
        window.geometry("670x420")
        window.configure(background=styles.PAPER)
        content = ttk.Frame(window, padding=14)
        content.pack(fill="both", expand=True)
        ttk.Label(content, text=f"{chart.start:%d.%m.%Y} — {chart.end:%d.%m.%Y}",
                  style="Quiet.TLabel").pack(anchor="w", pady=(0, 8))
        ttk.Button(content, text=tr('Закрыть'), command=window.destroy).pack(
            side="bottom", anchor="e", pady=(8, 0))
        tabs = ttk.Notebook(content)
        tabs.pack(fill="both", expand=True)

        def add_table(title, columns, rows):
            frame = ttk.Frame(tabs)
            tabs.add(frame, text=title)
            keys = [f"column{index}" for index in range(len(columns))]
            tree = ttk.Treeview(frame, columns=keys, show="headings")
            scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
            tree.configure(yscrollcommand=scroll.set)
            scroll.pack(side="right", fill="y")
            tree.pack(fill="both", expand=True)
            for index, (heading, width, anchor) in enumerate(columns):
                tree.heading(keys[index], text=heading, anchor=anchor)
                tree.column(keys[index], width=width, minwidth=width, anchor=anchor, stretch=index == 0)
            tree.tag_configure("stripe", background=styles.current.stripe)
            for index, row in enumerate(rows):
                tree.insert("", "end", values=row, tags=("stripe",) if index % 2 else ())

        add_table(tr('По месяцам'), ((tr('Месяц'), 115, "w"), (tr('К оплате, ₽'), 180, "e"),
                                 (tr('Выполнено, шт.'), 165, "e")),
                  ((month, format_cell(total), count)
                   for month, total, count in zip(chart.months, chart.totals, chart.quantities)))
        add_table(tr('Лидеры продаж'), ((tr('Книга'), 325, "w"), (tr('Экземпляры, шт.'), 170, "e")), chart.titles)
        window.bind("<Escape>", lambda _: window.destroy())
        window.grab_set()
        window.focus_set()

    def export(self, kind):
        if self.image is None or self.app.future is not None:
            return
        extension = "." + kind.lower()
        path = filedialog.asksaveasfilename(
            parent=self.app.root, defaultextension=extension, filetypes=[(kind, "*" + extension)],
            initialfile=tr('BookShop — аналитика') + extension
        )
        if not path:
            return
        image = self.image

        def save():
            try:
                image.save(path, kind, resolution=128 if kind == "PDF" else None)
            except (OSError, ValueError):
                raise UserError(tr('Не удалось сохранить графики. Проверьте путь к файлу.')) from None

        self.app.run(save, lambda _: self.app.status.set(tr('Графики сохранены в {0}.').format(kind)),
                     lambda message: messagebox.showwarning(tr('Экспорт'), message, parent=self.app.root))
