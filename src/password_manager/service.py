"""Бизнес-логика менеджера паролей.

Сервис объединяет хранилище, валидацию, генерацию паролей, поиск,
статистику и обмен данными через CSV. Интерфейсы (CLI, GUI, мобильный
прототип) работают только с этим классом и не обращаются к SQLite напрямую.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

from . import generator, validators
from .errors import DuplicateEntryError, ValidationError
from .generator import GeneratorOptions
from .models import Entry, ImportResult, VaultStats
from .storage import SQLiteVault
from .strength import StrengthResult, estimate_strength

DEFAULT_CATEGORIES = (
    "Личное",
    "Работа",
    "Финансы",
    "Учёба",
    "Почта",
    "Соцсети",
    "Прочее",
)

CSV_FIELDS = (
    "title",
    "username",
    "password",
    "url",
    "category",
    "notes",
    "created_at",
    "updated_at",
)

WEAK_SCORE_LIMIT = 1
SHORT_PASSWORD_LIMIT = 12


class PasswordManager:
    """Фасад предметной области."""

    def __init__(self, vault_path: str | Path | None = None) -> None:
        from .paths import default_vault_path

        self.vault_path = Path(vault_path) if vault_path else default_vault_path()
        self._vault = SQLiteVault(self.vault_path)

    # ------------------------------------------------------------------
    # состояние хранилища
    # ------------------------------------------------------------------
    def is_initialized(self) -> bool:
        """Создано ли хранилище по указанному пути."""
        return self._vault.exists()

    @property
    def is_unlocked(self) -> bool:
        return self._vault.is_open

    def create_vault(self, master_password: str) -> None:
        """Создать хранилище с заданным мастер-паролем."""
        validators.validate_master_password(master_password)
        self._vault.create(master_password)

    def unlock(self, master_password: str) -> None:
        """Открыть хранилище мастер-паролем."""
        self._vault.unlock(master_password)

    def close(self) -> None:
        """Закрыть хранилище."""
        self._vault.close()

    def _require_unlocked(self) -> None:
        if not self._vault.is_open:
            raise ValidationError("Хранилище не открыто: сначала введите мастер-пароль")

    # ------------------------------------------------------------------
    # операции с записями
    # ------------------------------------------------------------------
    def add_entry(
        self,
        title: str,
        password: str,
        username: str = "",
        url: str = "",
        notes: str = "",
        category: str = "Прочее",
        allow_duplicate: bool = False,
    ) -> Entry:
        """Создать запись и вернуть её."""
        self._require_unlocked()
        entry = Entry(
            title=validators.clean_title(title),
            username=validators.clean_username(username),
            password=validators.clean_password(password),
            url=validators.clean_url(url),
            notes=validators.clean_notes(notes),
            category=validators.clean_category(category),
        )
        if not allow_duplicate and self._find_duplicate(entry):
            raise DuplicateEntryError(
                f"Запись «{entry.title}» с таким логином уже существует"
            )
        return self._vault.add(entry)

    def update_entry(
        self,
        entry_id: int,
        title: str | None = None,
        password: str | None = None,
        username: str | None = None,
        url: str | None = None,
        notes: str | None = None,
        category: str | None = None,
    ) -> Entry:
        """Изменить переданные поля записи."""
        self._require_unlocked()
        entry = self._vault.get(entry_id)
        if title is not None:
            entry.title = validators.clean_title(title)
        if username is not None:
            entry.username = validators.clean_username(username)
        if password is not None:
            entry.password = validators.clean_password(password)
        if url is not None:
            entry.url = validators.clean_url(url)
        if notes is not None:
            entry.notes = validators.clean_notes(notes)
        if category is not None:
            entry.category = validators.clean_category(category)

        duplicate = self._find_duplicate(entry, exclude_id=entry.id)
        if duplicate:
            raise DuplicateEntryError(
                f"Запись «{entry.title}» с таким логином уже существует"
            )
        return self._vault.update(entry)

    def delete_entry(self, entry_id: int) -> None:
        self._require_unlocked()
        self._vault.delete(entry_id)

    def get_entry(self, entry_id: int) -> Entry:
        self._require_unlocked()
        return self._vault.get(entry_id)

    def list_entries(
        self,
        query: str = "",
        category: str | None = None,
    ) -> list[Entry]:
        """Список записей с поиском по названию, логину, адресу, заметкам.

        Поиск регистронезависимый, поддерживает несколько слов: запись
        попадает в выборку, если в ней встречаются все слова запроса.
        """
        self._require_unlocked()
        entries = self._vault.all()
        if category and category != "Все":
            entries = [e for e in entries if e.category.casefold() == category.casefold()]
        tokens = [token for token in query.casefold().split() if token]
        if not tokens:
            return entries

        result = []
        for entry in entries:
            haystack = " ".join(
                (entry.title, entry.username, entry.url, entry.category, entry.notes)
            ).casefold()
            if all(token in haystack for token in tokens):
                result.append(entry)
        return result

    def categories(self) -> list[str]:
        """Категории по умолчанию плюс фактически используемые в записях."""
        self._require_unlocked()
        used = {entry.category for entry in self._vault.all()}
        known = list(DEFAULT_CATEGORIES)
        for name in sorted(used):
            if name not in known:
                known.append(name)
        return known

    def _find_duplicate(
        self,
        entry: Entry,
        exclude_id: int | None = None,
    ) -> Entry | None:
        """Найти запись с тем же названием и логином (без учёта регистра)."""
        title = entry.title.casefold()
        username = entry.username.casefold()
        for other in self._vault.all():
            if exclude_id is not None and other.id == exclude_id:
                continue
            if other.title.casefold() == title and other.username.casefold() == username:
                return other
        return None

    # ------------------------------------------------------------------
    # генерация и оценка паролей
    # ------------------------------------------------------------------
    def generate_password(self, options: GeneratorOptions | None = None) -> str:
        """Сгенерировать случайный пароль."""
        return generator.generate(options or GeneratorOptions())

    def generate_passphrase(self, **kwargs: object) -> str:
        """Сгенерировать парольную фразу из словаря."""
        return generator.generate_passphrase(**kwargs)  # type: ignore[arg-type]

    @staticmethod
    def check_strength(password: str) -> StrengthResult:
        """Оценить стойкость пароля по шкале 0..4."""
        return estimate_strength(password)

    # ------------------------------------------------------------------
    # статистика
    # ------------------------------------------------------------------
    def stats(self) -> VaultStats:
        """Сводка по хранилищу: слабые, повторяющиеся и короткие пароли."""
        self._require_unlocked()
        entries = self._vault.all()
        if not entries:
            return VaultStats()

        counter = Counter(entry.password for entry in entries)
        weak = sum(
            1
            for entry in entries
            if self.check_strength(entry.password).score <= WEAK_SCORE_LIMIT
        )
        reused = sum(count for count in counter.values() if count > 1)
        short = sum(1 for entry in entries if len(entry.password) < SHORT_PASSWORD_LIMIT)
        average = round(
            sum(len(entry.password) for entry in entries) / len(entries), 1
        )
        categories = Counter(entry.category for entry in entries)
        return VaultStats(
            total=len(entries),
            weak=weak,
            reused=reused,
            short=short,
            average_length=average,
            categories=dict(sorted(categories.items())),
        )

    # ------------------------------------------------------------------
    # смена мастер-пароля
    # ------------------------------------------------------------------
    def change_master_password(self, current_password: str, new_password: str) -> None:
        """Проверить текущий мастер-пароль и заменить его на новый."""
        validators.validate_master_password(new_password)
        self._vault.unlock(current_password)
        if current_password == new_password:
            raise ValidationError("Новый мастер-пароль совпадает с текущим")
        self._vault.change_master_password(new_password)

    # ------------------------------------------------------------------
    # экспорт и импорт
    # ------------------------------------------------------------------
    def export_csv(self, path: str | Path, with_passwords: bool = False) -> int:
        """Выгрузить записи в CSV. Возвращает число выгруженных строк."""
        self._require_unlocked()
        entries = self._vault.all()
        target = Path(path).expanduser()
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(CSV_FIELDS))
            writer.writeheader()
            for entry in entries:
                writer.writerow(
                    {
                        "title": entry.title,
                        "username": entry.username,
                        "password": entry.password if with_passwords else "",
                        "url": entry.url,
                        "category": entry.category,
                        "notes": entry.notes,
                        "created_at": entry.created_at,
                        "updated_at": entry.updated_at,
                    }
                )
        return len(entries)

    def export_json(self, path: str | Path, with_passwords: bool = False) -> int:
        """Выгрузить записи в JSON (служебный формат и резервная копия)."""
        self._require_unlocked()
        entries = self._vault.all()
        payload = []
        for entry in entries:
            item = entry.to_dict()
            if with_passwords:
                item["password"] = entry.password
            payload.append(item)
        target = Path(path).expanduser()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return len(entries)

    def import_csv(self, path: str | Path) -> ImportResult:
        """Импортировать записи из CSV, пропуская дубликаты и ошибки."""
        self._require_unlocked()
        source = Path(path).expanduser()
        if not source.exists():
            raise ValidationError(f"Файл не найден: {source}")

        added = 0
        skipped = 0
        errors: list[str] = []

        with source.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames or "title" not in reader.fieldnames:
                raise ValidationError("В файле нет обязательного столбца title")
            for number, row in enumerate(reader, start=2):
                try:
                    entry = Entry(
                        title=validators.clean_title(row.get("title", "")),
                        username=validators.clean_username(row.get("username", "")),
                        password=validators.clean_password(row.get("password", "")),
                        url=validators.clean_url(row.get("url", "")),
                        notes=validators.clean_notes(row.get("notes", "")),
                        category=validators.clean_category(row.get("category", "")),
                    )
                except ValidationError as exc:
                    errors.append(f"строка {number}: {exc}")
                    continue
                if self._find_duplicate(entry):
                    skipped += 1
                    continue
                self._vault.add(entry)
                added += 1

        return ImportResult(added=added, skipped=skipped, errors=tuple(errors))
