"""Доменные исключения приложения.

Все исключения наследуются от PasswordManagerError, поэтому CLI и GUI
могут обрабатывать любые ошибки домена единообразно.
"""


class PasswordManagerError(Exception):
    """Базовое исключение для всех ошибок предметной области."""


class ValidationError(PasswordManagerError):
    """Некорректные входные данные (пустое название, слишком длинный текст и т.п.)."""


class VaultExistsError(PasswordManagerError):
    """Хранилище уже создано по указанному пути."""


class VaultNotFoundError(PasswordManagerError):
    """Файл хранилища не найден."""


class InvalidVaultError(PasswordManagerError):
    """Файл повреждён или не является хранилищем менеджера паролей."""


class InvalidMasterPasswordError(PasswordManagerError):
    """Мастер-пароль не подходит к хранилищу."""


class CryptoError(PasswordManagerError):
    """Ошибка шифрования или расшифрования данных."""


class EntryNotFoundError(PasswordManagerError):
    """Запись с указанным идентификатором отсутствует."""


class DuplicateEntryError(PasswordManagerError):
    """Запись с таким же названием и логином уже существует."""
