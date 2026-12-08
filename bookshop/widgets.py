"""Shared Tk table and display helpers."""

from decimal import Decimal
from tkinter import ttk
from tkinter.font import Font

from . import styles as design
from .i18n import tr


def money(number: Decimal) -> str:
    return f"{number:,.2f}".replace(",", " ").replace(".", ",").removesuffix(",00") + " ₽"


def contains(record, text):
    fragments = text.casefold().split()
    return all(any(fragment in str(value).casefold() for value in record) for fragment in fragments)


class Grid:
    def __init__(self, parent, columns, height=10, *, fit_columns=False):
        wrapper = ttk.Frame(parent, style="Panel.TFrame")
        wrapper.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(wrapper, columns=[key for key, *_ in columns], show="headings",
                                 selectmode="browse", height=height, takefocus=True)
        self.columns = [(key, tr(title), width, stretch, align) for key, title, width, stretch, align in columns]
        self.rows = []
        self.row_map = {}
        self.sort_key = None
        self.reverse = False
        self.on_pick = None
        self.tree.tag_configure("stripe", background=design.current.stripe)
        scroll = ttk.Scrollbar(wrapper, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        for index, (key, title, width, stretch, align) in enumerate(self.columns, 1):
            self.tree.heading(key, text=title, command=lambda col=key: self.sort(col))
            scaled_width = round(width * design.text_scale / 100)
            self.tree.column(key, width=scaled_width, minwidth=scaled_width if not stretch else 95,
                             stretch=stretch, anchor=align)
            if index <= 9:
                self.tree.bind(f"<Control-Key-{index}>", lambda event, col=key: self.sort_with_key(col))
        self.tree.bind("<<TreeviewSelect>>", self.changed)
        self.tree.bind("<Control-f>", self.focus_search)
        self.tree.bind("<Control-F>", self.focus_search)
        self.tree.bind("<F3>", self.focus_search)
        if fit_columns:
            heading = Font(root=self.tree, font=ttk.Style(self.tree).lookup("Treeview.Heading", "font"))
            ideal = [round(width * design.text_scale / 100) for _, _, width, _, _ in self.columns]
            minimum = [max(heading.measure(title + "  ▼") + 14, width if align != "w" else 0)
                       for (_, title, _, _, align), width in zip(self.columns, ideal)]
            weights = [max(0, width - base) for width, base in zip(ideal, minimum)]
            total = sum(weights) or 1

            def fit(event):
                spare = max(0, event.width - sum(minimum) - 4)
                for (key, *_), base, weight in zip(self.columns, minimum, weights):
                    self.tree.column(key, minwidth=base, width=base + spare * weight // total, stretch=False)

            self.tree.bind("<Configure>", fit)

    def focus_search(self, _event):
        self.tree.winfo_toplevel().event_generate("<<BookShopSearch>>")
        return "break"

    def sort_with_key(self, key):
        self.sort(key)
        return "break"

    def sort(self, key):
        self.reverse = self.sort_key == key and not self.reverse
        self.sort_key = key
        for col, title, *_ in self.columns:
            marker = ("  ▼" if self.reverse else "  ▲") if col == key else ""
            self.tree.heading(col, text=title + marker)
        self.render()

    def selected(self):
        selection = self.tree.selection()
        if not selection:
            return None
        return self.row_map.get(selection[0])

    def snapshot(self):
        titles = [title for _, title, *_ in self.columns]
        rows = [self.cells(self.row_map[row_id]) for row_id in self.tree.get_children()]
        return titles, rows

    def set_rows(self, rows, cells):
        self.rows = rows
        self.cells = cells
        self.render()

    def render(self):
        selection = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        self.row_map = {}
        rows = self.rows
        if self.sort_key:
            def key(row):
                value = getattr(row, self.sort_key)
                if value is None:
                    return (not self.reverse, "")
                return (self.reverse, value.casefold() if isinstance(value, str) else value)
            rows = sorted(rows, key=key, reverse=self.reverse)
        for index, row in enumerate(rows):
            iid = str(row.id)
            self.row_map[iid] = row
            self.tree.insert("", "end", iid=iid, values=self.cells(row),
                             tags=("stripe",) if index % 2 else ())
        if self.row_map:
            iid = selection[0] if selection and selection[0] in self.row_map else next(iter(self.row_map))
            self.tree.selection_set(iid)
            self.tree.focus(iid)
        self.changed()

    def changed(self, *_):
        if self.on_pick:
            self.on_pick(self.selected())
