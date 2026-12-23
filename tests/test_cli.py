"""Интеграционные тесты интерфейса командной строки.

Каждая команда запускается отдельным процессом, как у реального пользователя:
проверяется код возврата, вывод и состояние файла хранилища.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC = REPO_ROOT / "src"
MASTER = "Master#2026"


def run_cli(vault: Path, *args: str, master: str = MASTER) -> subprocess.CompletedProcess:
    env = {
        **os.environ,
        "PYTHONPATH": str(SRC),
        "PM_VAULT": str(vault),
        "PM_MASTER_PASSWORD": master,
        "PYTHONIOENCODING": "utf-8",
    }
    return subprocess.run(
        [sys.executable, "-m", "password_manager", *args],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


@pytest.fixture()
def vault(tmp_path: Path) -> Path:
    path = tmp_path / "vault.db"
    result = run_cli(path, "init")
    assert result.returncode == 0, result.stderr
    return path


def test_help_lists_commands(tmp_path: Path) -> None:
    result = run_cli(tmp_path / "vault.db", "--help")
    assert result.returncode == 0
    for command in ("init", "add", "list", "search", "gen", "stats", "export"):
        assert command in result.stdout


def test_version(tmp_path: Path) -> None:
    result = run_cli(tmp_path / "vault.db", "version")
    assert result.returncode == 0
    assert "1.0.0" in result.stdout


def test_init_creates_vault(vault: Path) -> None:
    assert vault.exists()
    assert vault.stat().st_size > 0


def test_init_twice_fails(vault: Path) -> None:
    result = run_cli(vault, "init")
    assert result.returncode == 1
    assert "уже существует" in result.stderr


def test_command_without_vault_reports_hint(tmp_path: Path) -> None:
    result = run_cli(tmp_path / "missing.db", "list")
    assert result.returncode == 1
    assert "не найдено" in result.stderr
    assert "init" in result.stderr


def test_wrong_master_password(vault: Path) -> None:
    result = run_cli(vault, "list", master="Wrong#2026")
    assert result.returncode == 1
    assert "Неверный мастер-пароль" in result.stderr


def test_add_and_list(vault: Path) -> None:
    add = run_cli(
        vault,
        "add",
        "-t", "Госуслуги",
        "-u", "ivanov",
        "-c", "Личное",
        "--url", "https://gosuslugi.ru",
        "-g",
        "--length", "18",
    )
    assert add.returncode == 0, add.stderr
    assert "Сгенерированный пароль" in add.stdout

    listing = run_cli(vault, "list")
    assert listing.returncode == 0
    assert "Госуслуги" in listing.stdout
    assert "ivanov" in listing.stdout
    assert "Всего записей: 1" in listing.stdout


def test_show_masks_and_reveals_password(vault: Path) -> None:
    run_cli(vault, "add", "-t", "GitHub", "-u", "dev", "-p", "kX9#mQ2!vL8$pR4n")
    masked = run_cli(vault, "show", "1")
    assert "kX9#mQ2!vL8$pR4n" not in masked.stdout
    assert "•" in masked.stdout

    revealed = run_cli(vault, "show", "1", "--reveal")
    assert "kX9#mQ2!vL8$pR4n" in revealed.stdout


def test_search_finds_entry(vault: Path) -> None:
    run_cli(vault, "add", "-t", "Почта Mail.ru", "-u", "ivanov@mail.ru", "-p", "Pass#2026word")
    found = run_cli(vault, "search", "почта")
    assert found.returncode == 0
    assert "Почта Mail.ru" in found.stdout

    empty = run_cli(vault, "search", "нет-такого")
    assert "Записей не найдено" in empty.stdout


def test_edit_entry(vault: Path) -> None:
    run_cli(vault, "add", "-t", "Сайт", "-u", "user", "-p", "Pass#2026word")
    edit = run_cli(vault, "edit", "1", "-c", "Работа", "--url", "https://example.com")
    assert edit.returncode == 0, edit.stderr
    shown = run_cli(vault, "show", "1")
    assert "Работа" in shown.stdout
    assert "https://example.com" in shown.stdout


def test_delete_entry(vault: Path) -> None:
    run_cli(vault, "add", "-t", "Удалить", "-p", "Pass#2026word")
    deleted = run_cli(vault, "delete", "1", "-y")
    assert deleted.returncode == 0
    listing = run_cli(vault, "list")
    assert "Записей не найдено" in listing.stdout


def test_delete_missing_entry(vault: Path) -> None:
    result = run_cli(vault, "delete", "42", "-y")
    assert result.returncode == 1
    assert "не найдена" in result.stderr


def test_generate_password_only(tmp_path: Path) -> None:
    result = run_cli(tmp_path / "vault.db", "gen", "--length", "24", "--no-symbols")
    assert result.returncode == 0
    password = result.stdout.strip().splitlines()[0]
    assert len(password) == 24
    assert password.isalnum()


def test_generate_passphrase(tmp_path: Path) -> None:
    result = run_cli(tmp_path / "vault.db", "gen", "--passphrase", "--words", "5")
    assert result.returncode == 0
    assert len(result.stdout.strip().split("-")) >= 5


def test_generate_invalid_length(tmp_path: Path) -> None:
    result = run_cli(tmp_path / "vault.db", "gen", "--length", "2")
    assert result.returncode == 1
    assert "Длина пароля" in result.stderr


def test_stats_output(vault: Path) -> None:
    run_cli(vault, "add", "-t", "Слабый", "-p", "qwerty123")
    result = run_cli(vault, "stats")
    assert result.returncode == 0
    assert "Всего записей:        1" in result.stdout
    assert "Слабых паролей:       1" in result.stdout


def test_export_and_import(vault: Path, tmp_path: Path) -> None:
    run_cli(vault, "add", "-t", "GitHub", "-u", "dev", "-p", "kX9#mQ2!vL8$pR4n")
    backup = tmp_path / "backup.csv"
    exported = run_cli(vault, "export", str(backup), "--with-passwords")
    assert exported.returncode == 0
    assert backup.exists()

    other = tmp_path / "other.db"
    run_cli(other, "init")
    imported = run_cli(other, "import", str(backup))
    assert imported.returncode == 0, imported.stderr
    assert "Добавлено: 1" in imported.stdout


def test_duplicate_add_requires_flag(vault: Path) -> None:
    run_cli(vault, "add", "-t", "Почта", "-u", "user", "-p", "Pass#2026word")
    duplicate = run_cli(vault, "add", "-t", "Почта", "-u", "user", "-p", "Pass#2026other")
    assert duplicate.returncode == 1
    assert "уже существует" in duplicate.stderr


def test_passwd_requires_different_new_password(vault: Path) -> None:
    result = run_cli(vault, "passwd")
    assert result.returncode == 1
    assert "совпадает" in result.stderr


def test_unknown_command(tmp_path: Path) -> None:
    result = run_cli(tmp_path / "vault.db", "unknown")
    assert result.returncode == 2
