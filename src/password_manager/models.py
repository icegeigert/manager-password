"""Модели предметной области."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


def now_iso() -> str:
    """Текущее локальное время в формате ISO 8601 без микросекунд."""
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")


@dataclass
class Entry:
    """Одна учётная запись в хранилище.

    Пароль и заметки в открытом виде существуют только в памяти:
    в базу данных они попадают уже зашифрованными (см. storage.SQLiteVault).
    """

    title: str
    password: str
    username: str = ""
    url: str = ""
    notes: str = ""
    category: str = "Прочее"
    id: int | None = None
    created_at: str = ""
    updated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Представление записи для JSON-выгрузки."""
        return {
            "id": self.id,
            "title": self.title,
            "username": self.username,
            "url": self.url,
            "category": self.category,
            "notes": self.notes,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass(frozen=True)
class VaultStats:
    """Сводная статистика по хранилищу."""

    total: int = 0
    weak: int = 0
    reused: int = 0
    short: int = 0
    average_length: float = 0.0
    categories: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class ImportResult:
    """Результат импорта записей из файла."""

    added: int = 0
    skipped: int = 0
    errors: tuple[str, ...] = ()
