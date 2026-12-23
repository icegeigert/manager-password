"""Тесты генератора паролей."""

from __future__ import annotations

import string

import pytest

from password_manager.errors import ValidationError
from password_manager.generator import (
    DIGITS,
    LOWER,
    MAX_LENGTH,
    SYMBOLS,
    UPPER,
    GeneratorOptions,
    generate,
    generate_passphrase,
    passphrase_entropy_bits,
)


def test_default_length_is_sixteen() -> None:
    assert len(generate()) == 16


@pytest.mark.parametrize("length", [6, 10, 24, 64, MAX_LENGTH])
def test_custom_length_respected(length: int) -> None:
    assert len(generate(GeneratorOptions(length=length))) == length


def test_only_lowercase_alphabet() -> None:
    password = generate(
        GeneratorOptions(length=20, lower=True, upper=False, digits=False, symbols=False)
    )
    assert set(password) <= set(LOWER)


def test_digits_only() -> None:
    password = generate(
        GeneratorOptions(length=12, lower=False, upper=False, digits=True, symbols=False)
    )
    assert password.isdigit()
    assert len(password) == 12


def test_all_classes_present_in_long_password() -> None:
    password = generate(GeneratorOptions(length=32))
    assert any(ch in LOWER for ch in password)
    assert any(ch in UPPER for ch in password)
    assert any(ch in DIGITS for ch in password)
    assert any(ch in SYMBOLS for ch in password)


def test_symbols_excluded_when_disabled() -> None:
    password = generate(GeneratorOptions(length=40, symbols=False))
    assert set(password) <= set(string.ascii_letters + string.digits)


def test_ambiguous_characters_excluded() -> None:
    options = GeneratorOptions(length=60, exclude_ambiguous=True)
    password = generate(options)
    for character in "il1Lo0O":
        assert character not in password


def test_two_passwords_differ() -> None:
    passwords = {generate(GeneratorOptions(length=24)) for _ in range(100)}
    assert len(passwords) == 100


def test_no_character_classes_raises() -> None:
    with pytest.raises(ValidationError):
        generate(
            GeneratorOptions(lower=False, upper=False, digits=False, symbols=False)
        )


@pytest.mark.parametrize("length", [0, 5, MAX_LENGTH + 1])
def test_invalid_length_raises(length: int) -> None:
    with pytest.raises(ValidationError):
        generate(GeneratorOptions(length=length))


def test_entropy_is_positive() -> None:
    assert GeneratorOptions(length=16).entropy_bits() > 90
    assert GeneratorOptions(length=64).entropy_bits() > GeneratorOptions(length=16).entropy_bits()


def test_passphrase_contains_requested_words() -> None:
    phrase = generate_passphrase(words=4, add_digits=False, separator="-")
    assert len(phrase.split("-")) == 4
    assert phrase.split("-")[0][0].isupper()


def test_passphrase_adds_digits() -> None:
    phrase = generate_passphrase(words=3, add_digits=True)
    assert phrase.split("-")[-1].isdigit()


@pytest.mark.parametrize("words", [1, 2, 9])
def test_passphrase_words_validation(words: int) -> None:
    with pytest.raises(ValidationError):
        generate_passphrase(words=words)


def test_passphrase_entropy_grows_with_words() -> None:
    assert passphrase_entropy_bits(6) > passphrase_entropy_bits(4)
