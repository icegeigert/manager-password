"""Тесты выбора пути к хранилищу и smoke-тест графического интерфейса."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from password_manager.paths import default_vault_path


def test_default_path_from_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    target = tmp_path / "custom.db"
    monkeypatch.setenv("PM_VAULT", str(target))
    assert default_vault_path() == target


def test_default_path_from_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("PM_VAULT", raising=False)
    monkeypatch.setenv("PM_HOME", str(tmp_path))
    assert default_vault_path() == tmp_path / "vault.db"


def test_default_path_fallback_to_user_home(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PM_VAULT", raising=False)
    monkeypatch.delenv("PM_HOME", raising=False)
    assert default_vault_path().name == "vault.db"


def test_gui_module_imports() -> None:
    """Модуль интерфейса должен импортироваться без активного дисплея."""
    import password_manager.gui as gui

    assert hasattr(gui, "PasswordManagerApp")
    assert callable(gui.run_gui)


@pytest.mark.skipif(
    os.name != "posix" or not os.environ.get("DISPLAY"),
    reason="нет графического дисплея",
)
def test_gui_starts_and_closes(tmp_path: Path) -> None:
    from password_manager.gui import PasswordManagerApp

    app = PasswordManagerApp(tmp_path / "gui.db")
    app.update_idletasks()
    app.destroy()
