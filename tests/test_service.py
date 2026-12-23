"""Тесты бизнес-логики (сервисный слой)."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from password_manager.errors import (
    DuplicateEntryError,
    InvalidMasterPasswordError,
    ValidationError,
)
from password_manager.generator import GeneratorOptions
from password_manager.service import DEFAULT_CATEGORIES, PasswordManager


def test_create_and_unlock(manager: PasswordManager) -> None:
    assert manager.is_initialized()
    assert manager.is_unlocked
    manager.close()
    assert not manager.is_unlocked
    manager.unlock("Master#2026")
    assert manager.is_unlocked


def test_short_master_password_rejected(vault_path: Path) -> None:
    fresh = PasswordManager(vault_path)
    with pytest.raises(ValidationError):
        fresh.create_vault("short")


def test_operations_require_unlocked_vault(vault_path: Path) -> None:
    fresh = PasswordManager(vault_path)
    with pytest.raises(ValidationError):
        fresh.add_entry("Почта", "password123")


def test_add_entry_returns_full_record(manager: PasswordManager) -> None:
    entry = manager.add_entry(
        title="  Госуслуги  ",
        username=" ivanov ",
        password="kX9#mQ2!vL8$pR4n",
        url="https://gosuslugi.ru",
        category="Личное",
        notes="СНИЛС",
    )
    assert entry.id == 1
    assert entry.title == "Госуслуги"
    assert entry.username == "ivanov"
    assert entry.created_at


@pytest.mark.parametrize(
    "kwargs",
    [
        {"title": "", "password": "password123"},
        {"title": "x" * 101, "password": "password123"},
        {"title": "Почта", "password": ""},
        {"title": "Почта", "password": "p" * 600},
        {"title": "Почта", "password": "password123", "url": "https://bad url"},
        {"title": "Почта", "password": "password123", "notes": "n" * 2001},
    ],
)
def test_add_entry_validates_input(manager: PasswordManager, kwargs: dict) -> None:
    with pytest.raises(ValidationError):
        manager.add_entry(**kwargs)


def test_duplicate_detected(manager: PasswordManager) -> None:
    manager.add_entry("Почта", "password123", username="ivanov")
    with pytest.raises(DuplicateEntryError):
        manager.add_entry("Почта", "other12345", username="ivanov")


def test_duplicate_allowed_explicitly(manager: PasswordManager) -> None:
    manager.add_entry("Почта", "password123", username="ivanov")
    entry = manager.add_entry(
        "Почта", "other12345", username="ivanov", allow_duplicate=True
    )
    assert entry.id == 2


def test_duplicate_ignores_case(manager: PasswordManager) -> None:
    manager.add_entry("Почта", "password123", username="Ivanov")
    with pytest.raises(DuplicateEntryError):
        manager.add_entry("почта", "password123", username="ivanov")


def test_update_partial_fields(manager: PasswordManager) -> None:
    entry = manager.add_entry("Почта", "password123", username="ivanov")
    updated = manager.update_entry(entry.id, category="Работа", password="New#2026pass")
    assert updated.category == "Работа"
    assert updated.password == "New#2026pass"
    assert updated.username == "ivanov"


def test_update_to_duplicate_raises(manager: PasswordManager) -> None:
    first = manager.add_entry("Почта", "password123", username="ivanov")
    second = manager.add_entry("GitHub", "password456", username="dev")
    with pytest.raises(DuplicateEntryError):
        manager.update_entry(second.id, title="Почта", username="ivanov")
    assert manager.get_entry(first.id).title == "Почта"


def test_delete_entry(manager: PasswordManager) -> None:
    entry = manager.add_entry("Почта", "password123")
    manager.delete_entry(entry.id)
    assert manager.list_entries() == []


def test_search_by_title_username_and_notes(filled_manager: PasswordManager) -> None:
    assert [e.title for e in filled_manager.list_entries("госусл")] == ["Госуслуги"]
    assert [e.title for e in filled_manager.list_entries("github")] == ["GitHub"]
    # поиск по заметкам и по домену адреса
    assert [e.title for e in filled_manager.list_entries("снилс")] == ["Госуслуги"]
    assert [e.title for e in filled_manager.list_entries("mail.ru")] == ["Почта Mail.ru"]
    assert filled_manager.list_entries("нет такой записи") == []


def test_search_supports_multiple_words(filled_manager: PasswordManager) -> None:
    assert len(filled_manager.list_entries("ivanov работа")) == 1
    assert filled_manager.list_entries("ivanov почта") != []


def test_filter_by_category(filled_manager: PasswordManager) -> None:
    work = filled_manager.list_entries(category="Работа")
    assert len(work) == 1
    assert work[0].title == "GitHub"
    assert len(filled_manager.list_entries(category="Все")) == 3


def test_categories_include_defaults_and_used(manager: PasswordManager) -> None:
    manager.add_entry("Своё", "password123", category="Хобби")
    categories = manager.categories()
    for name in DEFAULT_CATEGORIES:
        assert name in categories
    assert "Хобби" in categories


def test_stats_counts_weak_reused_and_short(manager: PasswordManager) -> None:
    manager.add_entry("Слабый", "qwerty123")
    manager.add_entry("Короткий", "Ab1!xY", category="Работа")
    manager.add_entry("Дубль один", "SamePassword#2026")
    manager.add_entry("Дубль два", "SamePassword#2026")
    stats = manager.stats()
    assert stats.total == 4
    assert stats.weak == 2
    assert stats.reused == 2
    assert stats.short == 2
    assert stats.categories == {"Работа": 1, "Прочее": 3}


def test_stats_on_empty_vault(manager: PasswordManager) -> None:
    stats = manager.stats()
    assert stats.total == 0
    assert stats.categories == {}


def test_generate_password_and_strength(manager: PasswordManager) -> None:
    password = manager.generate_password(GeneratorOptions(length=20))
    assert len(password) == 20
    # стойкость проверяется на фиксированной строке, чтобы тест не зависел
    # от случайной комбинации символов
    assert manager.check_strength("kX9#mQ2!vL8$pR4nW3").score >= 3


def test_generate_passphrase(manager: PasswordManager) -> None:
    phrase = manager.generate_passphrase(words=5, add_digits=False)
    assert len(phrase.split("-")) == 5


def test_change_master_password(filled_manager: PasswordManager, vault_path: Path) -> None:
    filled_manager.change_master_password("Master#2026", "NewMaster#2026")
    with pytest.raises(InvalidMasterPasswordError):
        PasswordManager(vault_path).unlock("Master#2026")

    reopened = PasswordManager(vault_path)
    reopened.unlock("NewMaster#2026")
    try:
        assert len(reopened.list_entries()) == 3
        assert reopened.list_entries("госусл")[0].password == "kX9#mQ2!vL8$pR4n"
    finally:
        reopened.close()


def test_change_master_password_requires_correct_current(
    filled_manager: PasswordManager,
) -> None:
    with pytest.raises(InvalidMasterPasswordError):
        filled_manager.change_master_password("Wrong#2026", "NewMaster#2026")


def test_change_master_password_rejects_same_value(
    filled_manager: PasswordManager,
) -> None:
    with pytest.raises(ValidationError):
        filled_manager.change_master_password("Master#2026", "Master#2026")


def test_export_csv_without_passwords(filled_manager: PasswordManager, tmp_path: Path) -> None:
    target = tmp_path / "export.csv"
    count = filled_manager.export_csv(target)
    assert count == 3
    with target.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 3
    assert all(row["password"] == "" for row in rows)
    assert {row["title"] for row in rows} == {"Госуслуги", "GitHub", "Почта Mail.ru"}


def test_export_csv_with_passwords(filled_manager: PasswordManager, tmp_path: Path) -> None:
    target = tmp_path / "backup.csv"
    filled_manager.export_csv(target, with_passwords=True)
    text = target.read_text(encoding="utf-8-sig")
    assert "kX9#mQ2!vL8$pR4n" in text


def test_export_json(filled_manager: PasswordManager, tmp_path: Path) -> None:
    target = tmp_path / "export.json"
    count = filled_manager.export_json(target, with_passwords=False)
    assert count == 3
    payload = target.read_text(encoding="utf-8")
    assert "Госуслуги" in payload
    assert "kX9#mQ2!vL8$pR4n" not in payload


def test_import_csv_roundtrip(filled_manager: PasswordManager, tmp_path: Path) -> None:
    backup = tmp_path / "backup.csv"
    filled_manager.export_csv(backup, with_passwords=True)
    filled_manager.close()

    fresh_path = tmp_path / "fresh.db"
    fresh = PasswordManager(fresh_path)
    fresh.create_vault("Fresh#2026")
    fresh.unlock("Fresh#2026")
    try:
        result = fresh.import_csv(backup)
        assert result.added == 3
        assert result.skipped == 0
        assert result.errors == ()
        assert len(fresh.list_entries()) == 3

        again = fresh.import_csv(backup)
        assert again.added == 0
        assert again.skipped == 3
    finally:
        fresh.close()


def test_import_csv_reports_bad_rows(manager: PasswordManager, tmp_path: Path) -> None:
    source = tmp_path / "bad.csv"
    source.write_text(
        "title,username,password\n"
        "Хорошая,user,Password#2026\n"
        ",user,Password#2026\n"
        "БезПароля,user,\n",
        encoding="utf-8",
    )
    result = manager.import_csv(source)
    assert result.added == 1
    assert len(result.errors) == 2
    assert "строка 3" in result.errors[0]


def test_import_missing_file(manager: PasswordManager, tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        manager.import_csv(tmp_path / "nope.csv")


def test_import_csv_without_title_column(manager: PasswordManager, tmp_path: Path) -> None:
    source = tmp_path / "bad_header.csv"
    source.write_text("name,password\nA,b\n", encoding="utf-8")
    with pytest.raises(ValidationError):
        manager.import_csv(source)


def test_vault_path_property(vault_path: Path) -> None:
    manager = PasswordManager(vault_path)
    assert manager.vault_path == vault_path
