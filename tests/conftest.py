"""Общие фикстуры для тестов."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from password_manager.service import PasswordManager  # noqa: E402

MASTER = "Master#2026"


@pytest.fixture()
def vault_path(tmp_path: Path) -> Path:
    return tmp_path / "vault.db"


@pytest.fixture()
def manager(vault_path: Path) -> PasswordManager:
    """Открытый менеджер с пустым хранилищем."""
    instance = PasswordManager(vault_path)
    instance.create_vault(MASTER)
    instance.unlock(MASTER)
    yield instance
    instance.close()


@pytest.fixture()
def filled_manager(manager: PasswordManager) -> PasswordManager:
    """Хранилище с тремя записями разных категорий."""
    manager.add_entry(
        title="Госуслуги",
        username="ivanov",
        password="kX9#mQ2!vL8$pR4n",
        url="https://gosuslugi.ru",
        category="Личное",
        notes="СНИЛС в сейфе",
    )
    manager.add_entry(
        title="GitHub",
        username="ivanov-dev",
        password="Tr0ub4dor&3Horse",
        url="https://github.com",
        category="Работа",
    )
    manager.add_entry(
        title="Почта Mail.ru",
        username="ivanov@mail.ru",
        password="qwerty123",
        url="https://mail.ru",
        category="Почта",
    )
    return manager
