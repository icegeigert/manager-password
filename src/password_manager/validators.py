"""Проверка и нормализация входных данных."""

from __future__ import annotations

from .errors import ValidationError

MAX_TITLE = 100
MAX_USERNAME = 120
MAX_PASSWORD = 512
MAX_URL = 300
MAX_NOTES = 2000
MAX_CATEGORY = 40
MIN_MASTER_LENGTH = 8


def clean_title(value: str) -> str:
    """Название записи обязательно и не длиннее 100 символов."""
    text = (value or "").strip()
    if not text:
        raise ValidationError("Название записи не может быть пустым")
    if len(text) > MAX_TITLE:
        raise ValidationError(f"Название длиннее {MAX_TITLE} символов")
    return text


def clean_username(value: str) -> str:
    text = (value or "").strip()
    if len(text) > MAX_USERNAME:
        raise ValidationError(f"Логин длиннее {MAX_USERNAME} символов")
    return text


def clean_password(value: str) -> str:
    """Пароль не обрезается: пробелы по краям могут быть его частью."""
    if not value:
        raise ValidationError("Пароль не может быть пустым")
    if len(value) > MAX_PASSWORD:
        raise ValidationError(f"Пароль длиннее {MAX_PASSWORD} символов")
    return value


def clean_url(value: str) -> str:
    text = (value or "").strip()
    if len(text) > MAX_URL:
        raise ValidationError(f"Адрес длиннее {MAX_URL} символов")
    if any(ch.isspace() for ch in text):
        raise ValidationError("Адрес не должен содержать пробелов")
    return text


def clean_notes(value: str) -> str:
    text = (value or "").strip()
    if len(text) > MAX_NOTES:
        raise ValidationError(f"Заметка длиннее {MAX_NOTES} символов")
    return text


def clean_category(value: str) -> str:
    text = (value or "").strip() or "Прочее"
    if len(text) > MAX_CATEGORY:
        raise ValidationError(f"Название категории длиннее {MAX_CATEGORY} символов")
    return text


def validate_master_password(value: str) -> str:
    """Требования к мастер-паролю: не короче 8 символов."""
    if value is None or len(value) < MIN_MASTER_LENGTH:
        raise ValidationError(
            f"Мастер-пароль должен быть не короче {MIN_MASTER_LENGTH} символов"
        )
    return value
