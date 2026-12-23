"""Тесты слоя хранения (SQLite + шифрование)."""

from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from password_manager.errors import (
    EntryNotFoundError,
    InvalidMasterPasswordError,
    InvalidVaultError,
    VaultExistsError,
    VaultNotFoundError,
)
from password_manager.models import Entry
from password_manager.storage import SQLiteVault

MASTER = "Master#2026"
SECOND_MASTER = "Second#2026"


@pytest.fixture()
def vault(tmp_path: Path) -> SQLiteVault:
    instance = SQLiteVault(tmp_path / "vault.db")
    instance.create(MASTER)
    instance.add(Entry(title="Госуслуги", username="ivanov", password="kX9#mQ2!vL8$pR4n"))
    yield instance
    instance.close()


def test_create_creates_file(tmp_path: Path) -> None:
    path = tmp_path / "vault.db"
    secure_vault = SQLiteVault(path)
    secure_vault.create(MASTER)
    try:
        assert path.exists()
        assert path.stat().st_size > 0
        assert secure_vault.is_open
    finally:
        secure_vault.close()


@pytest.mark.skipif(os.name == "nt", reason="права POSIX не применимы к Windows")
def test_create_restricts_permissions(tmp_path: Path) -> None:
    path = tmp_path / "vault.db"
    secure_vault = SQLiteVault(path)
    secure_vault.create(MASTER)
    try:
        mode = stat.S_IMODE(path.stat().st_mode)
        assert mode == 0o600
    finally:
        secure_vault.close()


def test_create_twice_raises(vault: SQLiteVault) -> None:
    with pytest.raises(VaultExistsError):
        vault.create(SECOND_MASTER)


def test_unlock_with_wrong_password(vault: SQLiteVault, tmp_path: Path) -> None:
    vault.close()
    other = SQLiteVault(tmp_path / "vault.db")
    with pytest.raises(InvalidMasterPasswordError):
        other.unlock("Wrong#2026")


def test_unlock_missing_file(tmp_path: Path) -> None:
    other = SQLiteVault(tmp_path / "missing.db")
    with pytest.raises(VaultNotFoundError):
        other.unlock(MASTER)


def test_unlock_corrupted_file(tmp_path: Path) -> None:
    path = tmp_path / "broken.db"
    path.write_bytes(b"this is not a sqlite database at all")
    other = SQLiteVault(path)
    with pytest.raises(InvalidVaultError):
        other.unlock(MASTER)


def test_add_and_read_entry(vault: SQLiteVault) -> None:
    entry = vault.add(
        Entry(title="Почта", username="ivanov@mail.ru", password="Tr0ub4dor&3Horse")
    )
    assert entry.id is not None
    assert entry.created_at and entry.updated_at

    stored = vault.get(entry.id)
    assert stored.title == "Почта"
    assert stored.password == "Tr0ub4dor&3Horse"
    assert stored.username == "ivanov@mail.ru"


def test_passwords_are_not_stored_in_plain_text(tmp_path: Path) -> None:
    path = tmp_path / "vault.db"
    secure_vault = SQLiteVault(path)
    secure_vault.create(MASTER)
    secure_vault.add(Entry(title="Банк", username="client", password="SuperSecret#123"))
    secure_vault.close()

    raw = path.read_bytes()
    assert b"SuperSecret#123" not in raw
    assert "Банк".encode("utf-8") in raw  # название хранится открыто


def test_entries_sorted_by_title(vault: SQLiteVault) -> None:
    vault.add(Entry(title="apple", password="p1"))
    vault.add(Entry(title="Banana", password="p2"))
    titles = [entry.title for entry in vault.all()]
    assert titles == ["apple", "Banana", "Госуслуги"]


def test_update_entry(vault: SQLiteVault) -> None:
    entry = vault.all()[0]
    entry.password = "NewPass#777"
    entry.url = "https://example.com"
    updated = vault.update(entry)
    assert updated.password == "NewPass#777"
    assert vault.get(entry.id).url == "https://example.com"


def test_update_missing_entry(vault: SQLiteVault) -> None:
    ghost = Entry(title="Нет такой", password="x", id=999)
    with pytest.raises(EntryNotFoundError):
        vault.update(ghost)


def test_delete_entry(vault: SQLiteVault) -> None:
    entry = vault.all()[0]
    vault.delete(entry.id)
    assert vault.count() == 0
    with pytest.raises(EntryNotFoundError):
        vault.get(entry.id)


def test_delete_missing_entry(vault: SQLiteVault) -> None:
    with pytest.raises(EntryNotFoundError):
        vault.delete(12345)


def test_count(vault: SQLiteVault) -> None:
    vault.add(Entry(title="Второй", password="p2"))
    assert vault.count() == 2


def test_change_master_password(vault: SQLiteVault, tmp_path: Path) -> None:
    vault.change_master_password(SECOND_MASTER)
    entries = vault.all()
    assert entries[0].password == "kX9#mQ2!vL8$pR4n"
    vault.close()

    reopened = SQLiteVault(tmp_path / "vault.db")
    with pytest.raises(InvalidMasterPasswordError):
        reopened.unlock(MASTER)
    reopened.unlock(SECOND_MASTER)
    try:
        assert reopened.all()[0].title == "Госуслуги"
    finally:
        reopened.close()


def test_operations_require_open_vault(tmp_path: Path) -> None:
    closed = SQLiteVault(tmp_path / "empty.db")
    with pytest.raises(Exception):
        closed.all()


def test_vacuum_keeps_data(vault: SQLiteVault) -> None:
    vault.vacuum()
    assert vault.count() == 1


def test_meta_snapshot_contains_service_info(vault: SQLiteVault) -> None:
    meta = vault.meta_snapshot()
    assert meta["schema_version"] == "1"
    assert meta["kdf"] == "pbkdf2-hmac-sha256"
    assert int(meta["iterations"]) >= 10_000
    assert meta["entries"] == "1"
