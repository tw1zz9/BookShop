"""Interface language. Database identifiers and catalog data stay in their original form."""

from .english import ENGLISH


LANGUAGES = {"ru": "Русский", "en": "English"}
_language = "ru"


def set_language(language):
    global _language
    _language = language


def current_language():
    return _language


def tr(message, language=None):
    return ENGLISH.get(message, message) if (language or _language) == "en" else message
