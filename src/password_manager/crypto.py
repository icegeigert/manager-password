"""Криптографический слой.

Схема защиты:
1. Из мастер-пароля и случайной соли выводится ключ через PBKDF2-HMAC-SHA256
   с большим числом итераций (защита от перебора).
2. Ключ используется для симметричного шифрования AES-128 в режиме CBC
   с аутентификацией HMAC-SHA256 (алгоритм Fernet из библиотеки cryptography).
3. Проверка правильности мастер-пароля выполняется попыткой расшифровать
   служебный маркер-верификатор, сохранённый в базе.
"""

from __future__ import annotations

import base64
import hashlib
import secrets

from cryptography.fernet import Fernet, InvalidToken

from .errors import CryptoError, InvalidMasterPasswordError

SALT_SIZE = 16
KEY_SIZE = 32
DEFAULT_ITERATIONS = 300_000
MIN_ITERATIONS = 10_000
MAX_ITERATIONS = 2_000_000
VERIFIER_PLAINTEXT = b"password-manager-vault-v1"


def generate_salt(size: int = SALT_SIZE) -> bytes:
    """Случайная соль криптостойким генератором."""
    if size < 8:
        raise CryptoError("Соль должна быть не короче 8 байт")
    return secrets.token_bytes(size)


def derive_key(
    master_password: str,
    salt: bytes,
    iterations: int = DEFAULT_ITERATIONS,
) -> bytes:
    """Вывести ключ Fernet из мастер-пароля и соли."""
    if not master_password:
        raise CryptoError("Мастер-пароль не может быть пустым")
    if not MIN_ITERATIONS <= iterations <= MAX_ITERATIONS:
        raise CryptoError(
            f"Число итераций должно быть в диапазоне {MIN_ITERATIONS}..{MAX_ITERATIONS}"
        )
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        master_password.encode("utf-8"),
        salt,
        iterations,
        dklen=KEY_SIZE,
    )
    return base64.urlsafe_b64encode(digest)


class VaultCipher:
    """Шифрование и расшифрование отдельных значений хранилища."""

    def __init__(self, key: bytes) -> None:
        try:
            self._fernet = Fernet(key)
        except Exception as exc:  # cryptography raises ValueError for bad keys
            raise CryptoError("Некорректный ключ шифрования") from exc

    @classmethod
    def from_password(
        cls,
        master_password: str,
        salt: bytes,
        iterations: int = DEFAULT_ITERATIONS,
    ) -> "VaultCipher":
        return cls(derive_key(master_password, salt, iterations))

    def encrypt(self, value: str) -> str:
        """Зашифровать строку, вернуть токен в base64."""
        try:
            token = self._fernet.encrypt(value.encode("utf-8"))
        except Exception as exc:
            raise CryptoError("Не удалось зашифровать значение") from exc
        return token.decode("ascii")

    def decrypt(self, token: str) -> str:
        """Расшифровать токен, полученный методом encrypt."""
        try:
            plain = self._fernet.decrypt(token.encode("ascii"))
        except (InvalidToken, ValueError, UnicodeEncodeError) as exc:
            raise CryptoError("Не удалось расшифровать значение") from exc
        return plain.decode("utf-8")

    def encrypt_bytes(self, payload: bytes) -> bytes:
        return self._fernet.encrypt(payload)

    def decrypt_bytes(self, token: bytes) -> bytes:
        try:
            return self._fernet.decrypt(token)
        except InvalidToken as exc:
            raise CryptoError("Не удалось расшифровать данные") from exc

    def make_verifier(self) -> str:
        """Маркер, по которому проверяется мастер-пароль."""
        return self.encrypt(VERIFIER_PLAINTEXT.decode("ascii"))

    def check_verifier(self, token: str) -> bool:
        """True, если ключ подходит к верификатору."""
        try:
            return self.decrypt(token) == VERIFIER_PLAINTEXT.decode("ascii")
        except CryptoError:
            return False

    def require_verifier(self, token: str) -> None:
        """Проверить верификатор или выбросить InvalidMasterPasswordError."""
        if not self.check_verifier(token):
            raise InvalidMasterPasswordError("Неверный мастер-пароль")
