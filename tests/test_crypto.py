"""Тесты криптографического слоя."""

from __future__ import annotations

import pytest

from password_manager.crypto import (
    DEFAULT_ITERATIONS,
    VaultCipher,
    derive_key,
    generate_salt,
)
from password_manager.errors import CryptoError


def test_salt_has_expected_size() -> None:
    salt = generate_salt()
    assert len(salt) == 16
    assert salt != generate_salt()


def test_derive_key_is_deterministic() -> None:
    salt = b"0123456789abcdef"
    first = derive_key("Master#2026", salt, 10_000)
    second = derive_key("Master#2026", salt, 10_000)
    assert first == second
    assert len(first) == 44


def test_derive_key_depends_on_salt_and_iterations() -> None:
    first = derive_key("Master#2026", b"a" * 16, 10_000)
    second = derive_key("Master#2026", b"b" * 16, 10_000)
    third = derive_key("Master#2026", b"a" * 16, 20_000)
    assert first != second
    assert first != third


def test_derive_key_rejects_empty_password() -> None:
    with pytest.raises(CryptoError):
        derive_key("", b"0123456789abcdef")


def test_derive_key_rejects_too_few_iterations() -> None:
    with pytest.raises(CryptoError):
        derive_key("Master#2026", b"0123456789abcdef", 10)


def test_encrypt_decrypt_roundtrip_with_unicode() -> None:
    cipher = VaultCipher(derive_key("Master#2026", b"0123456789abcdef", 10_000))
    token = cipher.encrypt("Пароль с Юникодом и символами №%$#")
    assert token != "Пароль с Юникодом и символами №%$#"
    assert cipher.decrypt(token) == "Пароль с Юникодом и символами №%$#"


def test_encryption_is_not_deterministic() -> None:
    cipher = VaultCipher(derive_key("Master#2026", b"0123456789abcdef", 10_000))
    assert cipher.encrypt("secret") != cipher.encrypt("secret")


def test_wrong_key_cannot_decrypt() -> None:
    salt = b"0123456789abcdef"
    first = VaultCipher(derive_key("Master#2026", salt, 10_000))
    second = VaultCipher(derive_key("Other#2026", salt, 10_000))
    token = first.encrypt("secret")
    with pytest.raises(CryptoError):
        second.decrypt(token)


def test_verifier_accepts_only_matching_password() -> None:
    salt = b"0123456789abcdef"
    cipher = VaultCipher(derive_key("Master#2026", salt, 10_000))
    verifier = cipher.make_verifier()

    assert cipher.check_verifier(verifier) is True
    other = VaultCipher(derive_key("Wrong#2026", salt, 10_000))
    assert other.check_verifier(verifier) is False


def test_default_iterations_used_by_storage_are_strong() -> None:
    assert DEFAULT_ITERATIONS >= 300_000


def test_decrypt_broken_token_raises_crypto_error() -> None:
    cipher = VaultCipher(derive_key("Master#2026", b"0123456789abcdef", 10_000))
    with pytest.raises(CryptoError):
        cipher.decrypt("не-токен")
