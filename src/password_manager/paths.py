"""Пути хранения данных приложения."""

from __future__ import annotations

import os
from pathlib import Path

VAULT_FILENAME = "vault.db"
ENV_VAULT = "PM_VAULT"
ENV_HOME = "PM_HOME"


def default_vault_path() -> Path:
    """Путь к хранилищу по умолчанию.

    Приоритет: переменная окружения PM_VAULT, затем каталог PM_HOME (или
    ~/.password_manager) с файлом vault.db.
    """
    explicit = os.environ.get(ENV_VAULT)
    if explicit:
        return Path(explicit).expanduser()
    home = os.environ.get(ENV_HOME)
    base = Path(home).expanduser() if home else Path.home() / ".password_manager"
    return base / VAULT_FILENAME
