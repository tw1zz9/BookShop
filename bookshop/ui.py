"""Tkinter desktop UI for BookShop."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
import tkinter as tk
from tkinter import messagebox, ttk


from .i18n import set_language, tr
from . import styles as design
from .activity import ActivityJournal
from .preferences import config_file, load_preferences, save_preferences
from .printing import PrintPreviews
from .screens import SCREENS
from .storage import PostgresStore, UserError
from .widgets import Grid, contains, money


class Bookshop:
    def __init__(self, root):
        self.root = root
        root.geometry("1280x800")
        root.minsize(1060, 685)
        root.configure(background=design.PAPER)
        self.preferences_path = config_file()
        self.journal = ActivityJournal(self.preferences_path.parent)
        self.print_previews = PrintPreviews()
        self.preferences = load_preferences(self.preferences_path)
        set_language(self.preferences.language)
        root.title(tr("BookShop · Книжный магазин"))
        self.body_font, self.serif = design.install(root, self.preferences.theme, self.preferences.text_scale)
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.future = None
        self.store = None
        self.menu = []
        self.active_code = None
        self.search_field = None
        self.status = tk.StringVar(root)
        self.journal_status = tk.StringVar(root)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Control-f>", self.focus_search)
        root.bind("<Control-F>", self.focus_search)
        root.bind("<F3>", self.focus_search)
        root.bind("<<BookShopSearch>>", self.focus_search)
        self.login()

    def record_activity(self, event, result):
        recorded = self.journal.record(
            actor=self.store.identity if self.store else "",
            section=self.active_code or "", event=event, result=result,
        )
        if not recorded:
            self.journal_status.set(tr('Не удалось записать событие в журнал.'))

    def run(self, action, done, failed=None, busy_widget=None, *, event=None):
        if self.future is not None:
            return
        self.root.configure(cursor="watch")
        if busy_widget:
            busy_widget.state(["disabled"])
        self.future = self.executor.submit(action)

        def poll():
            if not self.future.done():
                self.root.after(40, poll)
                return
            future, self.future = self.future, None
            self.root.configure(cursor="")
            if busy_widget and busy_widget.winfo_exists():
                busy_widget.state(["!disabled"])
            try:
                value = future.result()
            except UserError as error:
                if event or self.store:
                    self.record_activity(event or "Операция раздела", "Отклонено")
                if failed:
                    failed(str(error))
                else:
                    self.status.set(str(error))
                    messagebox.showwarning("BookShop", str(error), parent=self.root)
            except Exception:
                if event or self.store:
                    self.record_activity(event or "Операция раздела", "Ошибка")
                messagebox.showerror("BookShop", tr('Не удалось завершить операцию.'), parent=self.root)
                raise
            else:
                if event:
                    self.record_activity(event, "Выполнено")
                done(value)

        self.root.after(15, poll)

    def clear(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def login(self, notice=""):
        self.clear()
        self.menu = []
        self.active_code = None
        self.search_field = None
        center = ttk.Frame(self.root)
        center.place(relx=.5, rely=.5, anchor="center")
        visual = ttk.Frame(center, style="Ink.TFrame", width=350, height=461)
        visual.grid(row=0, column=0, sticky="nsew")
        visual.pack_propagate(False)
        ttk.Label(visual, text="BookShop", style="InkBadge.TLabel").pack(
            anchor="w", padx=32, pady=(28, 17))
        ttk.Label(visual, text=tr('Книжный\nмагазин'), style="InkTitle.TLabel",
                  justify="left").pack(anchor="w", padx=30)
        art = tk.Canvas(visual, width=310, height=246, bg=design.LOGIN_INK, highlightthickness=0)
        art.pack(side="bottom", anchor="center", pady=(0, 27))
        self.draw_shelf(art)
        panel = ttk.Frame(center, style="Panel.TFrame", padding=(33, 35, 34, 28))
        panel.grid(row=0, column=1, sticky="nsew")
        ttk.Label(panel, text=tr('Вход'), style="PanelTitle.TLabel").pack(anchor="w", pady=(0, 4))
        ttk.Label(panel, text=tr('Учётная запись магазина'), style="PanelQuiet.TLabel").pack(
            anchor="w", pady=(0, 17))

        if notice:
            ttk.Label(panel, text=notice, style="PanelQuiet.TLabel", wraplength=310).pack(
                anchor="w", pady=(0, 9))
        login = tk.StringVar()
        password = tk.StringVar()
        host = tk.StringVar(value=os.getenv("BOOKSHOP_HOST", "localhost"))
        port = tk.StringVar(value=os.getenv("BOOKSHOP_PORT", "5432"))
        database = tk.StringVar(value=os.getenv("BOOKSHOP_DATABASE", "book_shop"))
        status = tk.StringVar()
        login_field = self.field(panel, tr('Логин'), login)
        pass_field = self.field(panel, tr('Пароль'), password, show="•")
        server_visible = tk.BooleanVar(value=False)
        server = ttk.Frame(panel, style="Panel.TFrame")
        server.grid_columnconfigure(0, weight=2)
        server.grid_columnconfigure(1, weight=1)
        server.grid_columnconfigure(2, weight=2)
        for col, label, var, width in ((0, tr('Сервер'), host, 14), (1, tr('Порт'), port, 6),
                                       (2, tr('База'), database, 12)):
            ttk.Label(server, text=label, style="PanelQuiet.TLabel").grid(row=0, column=col, sticky="w")
            ttk.Entry(server, textvariable=var, width=width).grid(
                row=1, column=col, sticky="ew", padx=(0, 8 if col < 2 else 0))
        error = ttk.Label(panel, textvariable=status, style="Error.TLabel", wraplength=337)
        error.pack(fill="x", pady=(7, 4))
        ttk.Label(panel, textvariable=self.journal_status, style="Error.TLabel", wraplength=337).pack(fill="x")
        actions = ttk.Frame(panel, style="Panel.TFrame")
        actions.pack(fill="x", pady=(0, 13))

        def sign_in():
            if self.future:
                return
            user, secret = login.get().strip(), password.get()
            try:
                server_port = int(port.get())
                if not 1 <= server_port <= 65535:
                    raise ValueError
            except ValueError:
                self.record_activity("Вход", "Отклонено")
                status.set(tr('Проверьте порт PostgreSQL.'))
                return
            if not all((user, secret, host.get().strip(), database.get().strip())):
                self.record_activity("Вход", "Отклонено")
                status.set(tr('Введите логин, пароль и параметры подключения.'))
                return
            address, db_name = host.get().strip(), database.get().strip()

            def connect():
                return PostgresStore(address, server_port, db_name, user, secret)

            def connected(store):
                password.set("")
                self.open_store(store)

            def rejected(message):
                self.record_activity("Вход", "Отклонено")
                status.set(message)

            status.set("")
            self.run(connect, connected, rejected, enter)

        enter = ttk.Button(actions, text=tr('Войти'), style="Primary.TButton", command=sign_in)
        enter.pack(side="left")

        def toggle_server():
            server_visible.set(not server_visible.get())
            if server_visible.get():
                server.pack(fill="x", before=error, pady=(0, 2))
            else:
                server.pack_forget()

        ttk.Button(panel, text=tr('Подключение PostgreSQL'), command=toggle_server).pack(anchor="w")
        login_field.bind("<Return>", lambda event: pass_field.focus_set())
        pass_field.bind("<Return>", lambda event: sign_in())
        login_field.focus_set()

    @staticmethod
    def field(panel, label, variable, **options):
        ttk.Label(panel, text=label, style="PanelQuiet.TLabel").pack(anchor="w", pady=(0, 4))
        entry = ttk.Entry(panel, textvariable=variable, width=32, **options)
        entry.pack(fill="x", pady=(0, 11))
        return entry

    @staticmethod
    def draw_shelf(canvas):
        canvas.create_line(13, 210, 294, 210, fill="#BE8B72", width=2)
        for left, height, width, color in (
            (30, 151, 38, "#36557E"), (72, 185, 36, "#B87B5B"),
            (114, 137, 45, "#748BAA"), (166, 172, 41, "#E9D7BE"),
            (213, 113, 28, "#526B94")
        ):
            top = 209 - height
            canvas.create_rectangle(left, top, left + width, 209, fill=color, outline="")
            for offset in (11, 17, height - 14):
                canvas.create_line(left + 6, top + offset, left + width - 6, top + offset,
                                   fill=design.LOGIN_INK, width=1)
        canvas.create_polygon(246, 208, 273, 208, 293, 88, 267, 82, fill="#9C6150")
        canvas.create_line(269, 97, 290, 102, fill=design.LOGIN_INK, width=1)
        canvas.create_line(249, 191, 274, 194, fill=design.LOGIN_INK, width=1)

    def open_store(self, store):
        self.store = store
        self.run(store.menu, self.build_shell, self.menu_error,
                 event="Вход")

    def menu_error(self, error):
        self.store.close()
        self.store = None
        self.login()
        messagebox.showwarning("BookShop", error, parent=self.root)

    def build_shell(self, items, page_code=None):
        self.clear()
        self.menu = items
        self.active_code = None
        self.header = ttk.Frame(self.root, style="Panel.TFrame", padding=(18, 8))
        self.header.pack(fill="x")
        brand = ttk.Label(self.header, text="BookShop", style="Brand.TLabel")
        brand.pack(side="left", padx=(0, 17))
        exit_button = ttk.Button(self.header, text=tr('Выход'), width=0, command=self.logout)
        exit_button.pack(side="right")
        self.navigation = ttk.Frame(self.header, style="Panel.TFrame")
        self.navigation.pack(side="left")
        self.nav_chrome = brand, exit_button
        self.nav_buttons = []
        self.nav_layout = None
        self.header.bind("<Configure>", lambda event: self.layout_navigation(event.width))
        ttk.Separator(self.root).pack(fill="x")
        footer = ttk.Frame(self.root, padding=(28, 4))
        footer.pack(side="bottom", fill="x")
        ttk.Label(footer, textvariable=self.status, style="Status.TLabel").pack(side="left")
        ttk.Label(footer, textvariable=self.journal_status, style="Status.TLabel").pack(side="left", padx=(10, 0))
        identity, source = self.store.identity, self.store.source
        ttk.Label(footer, text=f"{identity} · {source}", style="Status.TLabel").pack(side="right")
        self.page = ttk.Frame(self.root, padding=(28, 23, 28, 12))
        self.page.pack(fill="both", expand=True)
        pages = [item for item in self.menu if item.handler != "guide" and self.screen(item)]
        first = next((item for item in pages if item.parent_code is None), None)
        if first is None:
            first = next((item for item in pages if item.handler != "about"), pages[0] if pages else None)
        if page_code:
            first = next((item for item in self.menu if item.code == page_code), first)
        if first:
            self.open_page(first)
        else:
            self.status.set(tr("Доступные экраны не найдены. Проверьте настройки модулей и права."))

    def rebuild_nav(self):
        for widget in self.navigation.winfo_children():
            widget.destroy()
        self.nav_buttons = []
        self.nav_layout = None
        for item in (entry for entry in self.menu if entry.parent_code is None):
            children = [entry for entry in self.menu if entry.parent_code == item.code]
            selected = any(entry.code == self.active_code for entry in [item, *children])
            style = "ActiveNav.TButton" if selected else "Nav.TButton"
            if self.screen(item):
                button = ttk.Button(self.navigation, text=tr(item.label), width=0, style=style,
                                    command=lambda entry=item: self.open_page(entry))
            elif not item.handler and children:
                button = ttk.Menubutton(self.navigation, text=tr(item.label), width=0, style="ActiveNav.TMenubutton" if selected else "Nav.TMenubutton")
                menu = tk.Menu(button, tearoff=False)
                self.fill_menu(menu, item.code, {item.code})
                if menu.index("end") is None:
                    button.destroy()
                    continue
                button.configure(menu=menu)
            else:
                continue
            self.nav_buttons.append(button)
        self.layout_navigation(max(self.header.winfo_width(), self.root.winfo_width()))

    def layout_navigation(self, width):
        brand, exit_button = self.nav_chrome
        available = max(125, width - brand.winfo_reqwidth() - exit_button.winfo_reqwidth() - 58)
        cells = []
        row = col = used = 0
        for button in self.nav_buttons:
            needed = button.winfo_reqwidth() + 2
            if used and used + needed > available:
                row, col, used = row + 1, 0, 0
            cells.append((row, col))
            col += 1
            used += needed
        if (row and col == 1 and len(cells) >= 4 and cells[-3][0] == row - 1
                and sum(button.winfo_reqwidth() + 2 for button in self.nav_buttons[-3:]) <= available):
            cells[-3:] = [(row, 0), (row, 1), (row, 2)]
        if cells == self.nav_layout:
            return
        self.nav_layout = cells
        for button, (row, col) in zip(self.nav_buttons, cells):
            button.grid(row=row, column=col, sticky="w", padx=(0, 2), pady=(0, 2))

    def fill_menu(self, menu, parent_code, seen):
        for item in self.menu:
            if item.parent_code != parent_code or item.code in seen:
                continue
            if self.screen(item):
                menu.add_command(label=tr(item.label), command=lambda entry=item: self.open_page(entry))
            elif not item.handler:
                child_menu = tk.Menu(menu, tearoff=False)
                self.fill_menu(child_menu, item.code, seen | {item.code})
                if child_menu.index("end") is not None:
                    menu.add_cascade(label=tr(item.label), menu=child_menu)

    def open_page(self, item, selected_id=None):
        if self.future or item not in self.menu:
            return
        screen = self.screen(item)
        if screen is None:
            return
        if item.handler == "guide":
            self.show_screen(screen, item, selected_id)
            return
        self.active_code = item.code
        self.search_field = None
        self.rebuild_nav()
        for widget in self.page.winfo_children():
            widget.destroy()
        self.status.set("")
        self.show_screen(screen, item, selected_id)

    def show_screen(self, screen, item, selected_id):
        try:
            screen.show(self, item, selected_id)
        except (ImportError, OSError) as error:
            self.record_activity("Загрузка модуля", "Ошибка")
            self.status.set(str(error))
            messagebox.showerror("BookShop", str(error), parent=self.root)

    def screen(self, item):
        screen = SCREENS.get(item.handler)
        if screen and screen.matches(item):
            return screen
        return None

    def focus_search(self, _event):
        field = self.search_field
        if field is not None and field.winfo_ismapped():
            field.focus_set()
            field.select_range(0, "end")
            return "break"
        return None

    def apply_preferences(self, preferences):
        save_preferences(self.preferences_path, preferences)
        self.preferences = preferences
        set_language(preferences.language)
        self.root.title(tr("BookShop · Книжный магазин"))
        if self.journal_status.get():
            self.journal_status.set(tr("Не удалось записать событие в журнал."))
        self.body_font, self.serif = design.install(self.root, preferences.theme, preferences.text_scale)
        self.build_shell(self.menu, "settings")
        self.status.set(tr('Настройки сохранены.'))

    def print_reference(self, item, grid):
        if self.future is not None:
            return
        columns, rows = grid.snapshot()
        if not rows:
            self.status.set(tr('Нет строк для печати. Измените условия поиска.'))
            return
        self.run(lambda: self.print_previews.show(tr(item.label), columns, rows),
                 lambda _: self.status.set(tr('Предпросмотр открыт в браузере.')),
                 event="Подготовка справочника к печати")

    def logout(self, notice=""):
        if self.future:
            return
        self.record_activity("Выход", "Выполнено")
        self.store.close()
        self.store = None
        self.print_previews.clear()
        self.login(notice)

    def close(self):
        if self.future:
            self.root.after(100, self.close)
            return
        if self.store:
            self.record_activity("Выход", "Выполнено")
            self.store.close()
        self.print_previews.clear()
        self.executor.shutdown(wait=False)
        self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description=tr('Настольное приложение книжного магазина'))
    parser.parse_args()
    root = tk.Tk()
    Bookshop(root)
    root.mainloop()
