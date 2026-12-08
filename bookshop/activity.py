"""Local journal of BookShop events. Never store operation payloads."""

from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
import sqlite3

from .commerce import UserError


RECENT_LIMIT = 200
SCHEMA = """
    CREATE TABLE IF NOT EXISTS activity (
        id INTEGER PRIMARY KEY,
        occurred TEXT NOT NULL,
        actor TEXT NOT NULL,
        section TEXT NOT NULL,
        event TEXT NOT NULL,
        result TEXT NOT NULL
    )
"""


@dataclass(frozen=True)
class Activity:
    id: int
    occurred: str
    actor: str
    section: str
    event: str
    result: str


class ActivityJournal:
    def __init__(self, directory):
        self.directory = directory

    def path(self):
        return self.directory / "activity.sqlite3"

    def record(self, *, actor, section, event, result):
        now = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path(), timeout=0.25)) as connection, connection:
                connection.execute(SCHEMA)
                connection.execute(
                    "INSERT INTO activity (occurred, actor, section, event, result) VALUES (?, ?, ?, ?, ?)",
                    (now, actor, section, event, result),
                )
        except (OSError, sqlite3.Error):
            return False
        return True

    def recent(self):
        path = self.path()
        try:
            with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
                rows = connection.execute(
                    "SELECT id, occurred, actor, section, event, result "
                    "FROM activity ORDER BY id DESC LIMIT ?", (RECENT_LIMIT,),
                ).fetchall()
        except (OSError, sqlite3.Error):
            if not path.exists():
                return []
            raise UserError("Не удалось прочитать журнал действий в локальном профиле.") from None
        return [Activity(*row) for row in rows]
