"""Runtime English/Marathi translator with Qt signal broadcast."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QObject, Signal


I18N_DIR = Path(__file__).resolve().parent


class Translator(QObject):
    language_changed = Signal(str)

    def __init__(self, initial_lang: str = "en") -> None:
        super().__init__()
        self._lang = initial_lang if initial_lang in ("en", "mr") else "en"
        self._dicts: dict[str, dict[str, str]] = {}
        for code in ("en", "mr"):
            path = I18N_DIR / f"{code}.json"
            self._dicts[code] = json.loads(path.read_text(encoding="utf-8"))

    @property
    def lang(self) -> str:
        return self._lang

    def set_language(self, lang: str) -> None:
        if lang in ("en", "mr") and lang != self._lang:
            self._lang = lang
            self.language_changed.emit(lang)

    def tr(self, key: str, default: str | None = None) -> str:
        return self._dicts.get(self._lang, {}).get(key, default or key)
