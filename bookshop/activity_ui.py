"""Read-only journal view."""

from datetime import datetime
from tkinter import ttk

from .i18n import tr
from .activity import RECENT_LIMIT


def activity_page(app, item, grid_type):
    page = app.page
    header = ttk.Frame(page)
    header.pack(fill="x", pady=(0, 13))
    ttk.Label(header, text=tr(item.label), style="Title.TLabel").pack(anchor="w")
    scope = tr('Локальный профиль')
    ttk.Label(header, text=tr('{0} · последние {1} событий').format(scope, RECENT_LIMIT),
              style="Quiet.TLabel").pack(side="left", pady=(7, 0))
    refresh = ttk.Button(header, text=tr('Обновить'))
    refresh.pack(side="right")
    grid = grid_type(page, (
        ("occurred", tr('Дата и время'), 187, False, "w"),
        ("actor", tr('Пользователь'), 150, True, "w"),
        ("section", tr('Раздел'), 150, True, "w"),
        ("event", tr('Действие'), 250, True, "w"),
        ("result", tr('Результат'), 145, False, "w"),
    ))
    labels = {entry.code: tr(entry.label) for entry in app.menu}

    def receive(rows):
        grid.set_rows(rows, lambda entry: (
            datetime.fromisoformat(entry.occurred).astimezone().strftime("%d.%m.%Y %H:%M:%S"),
            entry.actor or "—",
            labels.get(entry.section, entry.section) or "—", tr(entry.event), tr(entry.result),
        ))
        app.status.set(tr('Событий в списке: {0}').format(len(rows)) if rows else tr('В журнале пока нет событий.'))

    def load():
        app.run(app.journal.recent, receive, app.status.set, refresh)

    refresh.configure(command=load)
    load()
