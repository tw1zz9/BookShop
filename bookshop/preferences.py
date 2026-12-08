"""Local appearance preferences for the BookShop desktop application."""

from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import tempfile

from .i18n import LANGUAGES
THEMES = {"light": "Светлая", "dark": "Тёмная"}
SIZES = {95: "Компактный", 100: "Обычный", 115: "Крупный"}


@dataclass(frozen=True)
class Preferences:
    theme: str = "light"
    text_scale: int = 100
    language: str = "ru"


def config_file():
    override = os.environ.get("BOOKSHOP_CONFIG_DIR")
    if override:
        return Path(override) / "appearance.json"
    if os.name == "nt":
        parent = Path(os.getenv("APPDATA") or Path.home() / "AppData" / "Roaming")
        return parent / "BookShop" / "appearance.json"
    parent = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config")
    return parent / "bookshop" / "appearance.json"


def load_preferences(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return Preferences()
    if not isinstance(data, dict):
        return Preferences()
    theme, scale, language = data.get("theme"), data.get("text_scale"), data.get("language")
    return Preferences(theme if isinstance(theme, str) and theme in THEMES else "light",
                       scale if type(scale) is int and scale in SIZES else 100,
                       language if isinstance(language, str) and language in LANGUAGES else "ru")


def save_preferences(path, preferences):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     prefix=".appearance-", delete=False) as output:
        temporary = Path(output.name)
    try:
        temporary.write_text(json.dumps(asdict(preferences), ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
