"""Appearance and password pages in the More menu."""

import tkinter as tk
from tkinter import ttk


from .i18n import LANGUAGES, tr
from . import styles
from .account import validate_password
from .commerce import UserError
from .preferences import Preferences, SIZES, THEMES


class Settings:
    def __init__(self, app, item):
        self.app = app
        self.theme = tk.StringVar(value=app.preferences.theme)
        self.text_scale = tk.IntVar(value=app.preferences.text_scale)
        self.language = tk.StringVar(value=app.preferences.language)
        page = app.page
        ttk.Label(page, text=tr(item.label), style="Title.TLabel").pack(anchor="w")
        panel = ttk.Frame(page, style="Panel.TFrame", padding=(24, 20))
        panel.pack(anchor="nw", pady=(14, 0))
        for index, (title, options, value) in enumerate((
            (tr("Тема"), THEMES, self.theme),
            (tr("Размер текста"), SIZES, self.text_scale),
            (tr("Язык"), LANGUAGES, self.language),
        )):
            row = ttk.Frame(panel, style="Panel.TFrame")
            row.grid(row=index * 2, column=0, columnspan=2, sticky="ew", pady=(0, 12))
            ttk.Label(row, text=title, style="PanelBold.TLabel", width=15).pack(side="left")
            chooser = ttk.Combobox(row, state="readonly", values=[tr(label) for label in options.values()], width=21)
            chooser.current(list(options).index(value.get()))
            chooser.pack(side="left")
            chooser.bind("<<ComboboxSelected>>",
                         lambda event, control=chooser, keys=list(options), target=value:
                         target.set(keys[control.current()]))
        self.sample = tk.Frame(panel, highlightthickness=1)
        self.sample.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(2, 11))
        self.preview_title = tk.Label(self.sample, text=tr('Состав заказа'), anchor="w", padx=13, pady=7)
        self.preview_title.pack(fill="x")
        self.preview_row = tk.Label(self.sample, text=tr('Дороги северного ветра · 2 экз.'),
                                    anchor="w", padx=13, pady=6)
        self.preview_row.pack(fill="x")
        self.notice = tk.StringVar()
        ttk.Label(panel, textvariable=self.notice, style="Error.TLabel", wraplength=420).grid(
            row=7, column=0, columnspan=2, sticky="w")
        ttk.Button(panel, text=tr('Применить'), command=self.save, style="Primary.TButton").grid(
            row=8, column=0, sticky="w", pady=(10, 0))
        self.theme.trace_add("write", self.render_preview)
        self.text_scale.trace_add("write", self.render_preview)
        self.language.trace_add("write", self.render_preview)
        self.render_preview()

    def render_preview(self, *_):
        colors = styles.DARK if self.theme.get() == "dark" else styles.LIGHT
        size = round(11 * self.text_scale.get() / 100)
        self.sample.configure(highlightbackground=colors.line, highlightcolor=colors.line)
        self.preview_title.configure(text=tr("Состав заказа", self.language.get()),
                                     background=colors.heading, foreground=colors.ink,
                                     font=(self.app.body_font, size, "bold"))
        self.preview_row.configure(text=tr("Дороги северного ветра · 2 экз.", self.language.get()),
                                   background=colors.panel, foreground=colors.ink,
                                   font=(self.app.body_font, size))

    def save(self):
        try:
            self.app.apply_preferences(Preferences(self.theme.get(), self.text_scale.get(), self.language.get()))
        except OSError:
            self.notice.set(tr('Не удалось сохранить настройки в профиле пользователя.'))


class PasswordPage:
    def __init__(self, app, item):
        self.app = app
        page = app.page
        ttk.Label(page, text=tr(item.label), style="Title.TLabel").pack(anchor="w")
        panel = ttk.Frame(page, style="Panel.TFrame", padding=(24, 20))
        panel.pack(anchor="nw", pady=(14, 0))
        if not hasattr(app.store, "change_password"):
            ttk.Label(panel, text=tr('Войдите в PostgreSQL, чтобы изменить пароль.'),
                      style="PanelQuiet.TLabel").pack(anchor="w", pady=(0, 12))
            ttk.Button(panel, text=tr('К окну входа'), command=app.logout).pack(anchor="w")
            return
        ttk.Label(panel, text=app.store.identity, style="PanelBold.TLabel").pack(anchor="w", pady=(0, 10))
        self.current, self.new, self.repeated = (tk.StringVar() for _ in range(3))
        current = app.field(panel, tr('Текущий пароль'), self.current, show="•")
        app.field(panel, tr('Новый пароль, от 8 символов'), self.new, show="•")
        confirmation = app.field(panel, tr('Повторите новый пароль'), self.repeated, show="•")
        self.notice = tk.StringVar()
        ttk.Label(panel, textvariable=self.notice, style="Error.TLabel", wraplength=345).pack(
            fill="x", pady=(0, 8))
        self.submit = ttk.Button(panel, text=tr('Сменить пароль'),
                                 style="Primary.TButton", command=self.change)
        self.submit.pack(anchor="w")
        confirmation.bind("<Return>", lambda _: self.change())
        current.focus_set()

    def change(self):
        if self.app.future:
            return
        current, new, repeated = self.current.get(), self.new.get(), self.repeated.get()
        try:
            validate_password(current, new, repeated)
        except UserError as error:
            self.app.record_activity("Смена пароля", "Отклонено")
            self.notice.set(str(error))
            return
        self.notice.set("")

        def done(_):
            for secret in (self.current, self.new, self.repeated):
                secret.set("")
            self.app.logout(tr('Пароль изменён. Войдите с новым паролем.'))

        self.app.run(lambda: self.app.store.change_password(current, new, repeated),
                     done, self.notice.set, self.submit, event="Смена пароля")
