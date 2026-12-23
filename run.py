#!/usr/bin/env python3
"""Запуск приложения без установки пакета.

Примеры:
    python run.py init
    python run.py add -t "Почта" -u user@example.com -g
    python run.py gui
    python run.py --help

Скрипт добавляет каталог src в sys.path, поэтому зависимости нужно
установить заранее: pip install -r requirements.txt
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from password_manager.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
