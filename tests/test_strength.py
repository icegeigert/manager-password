"""Тесты оценки стойкости пароля."""

from __future__ import annotations

import pytest

from password_manager.strength import (
    COMMON_PASSWORDS,
    LABELS,
    SEQUENCES,
    StrengthResult,
    estimate_strength,
)


def test_empty_password_is_very_weak() -> None:
    result = estimate_strength("")
    assert result.score == 0
    assert result.label == LABELS[0]
    assert result.warnings


@pytest.mark.parametrize("password", ["123456", "qwerty", "password", "admin", "пароль"])
def test_common_passwords_score_zero(password: str) -> None:
    assert estimate_strength(password).score == 0


@pytest.mark.parametrize("password", ["P@ssw0rd", "Pa$$word", "adm1n", "l3tm3in"])
def test_leet_variants_detected(password: str) -> None:
    result = estimate_strength(password)
    assert result.score <= 1
    assert any("распространённых" in warning for warning in result.warnings)


def test_strong_password_gets_max_score() -> None:
    result = estimate_strength("kX9#mQ2!vL8$pR4nW3")
    assert result.score == 4
    assert result.label == LABELS[4]
    assert result.entropy_bits > 100


def test_medium_password() -> None:
    result = estimate_strength("Tr0ub4dor&3")
    assert result.score == 3


def test_short_password_is_penalized() -> None:
    result = estimate_strength("Ab1!")
    assert result.score <= 1
    assert any("8 символов" in warning for warning in result.warnings)


def test_sequence_is_penalized() -> None:
    result = estimate_strength("12345678901234567890")
    assert result.score <= 1
    assert any("последовательность" in warning for warning in result.warnings)


def test_repeats_are_penalized() -> None:
    result = estimate_strength("aaaaaaaaaaaa")
    assert result.score <= 1
    assert any("повторяющиеся" in warning for warning in result.warnings)


def test_few_unique_symbols_are_penalized() -> None:
    result = estimate_strength("abababababababab")
    assert result.score <= 2


def test_entropy_grows_with_length() -> None:
    short = estimate_strength("kX9#mQ2!")
    long = estimate_strength("kX9#mQ2!kX9#mQ2!kX9#mQ2!")
    assert long.entropy_bits > short.entropy_bits


def test_cyrillic_password_supported() -> None:
    result = estimate_strength("СложныйПароль#2026")
    assert isinstance(result, StrengthResult)
    assert result.score >= 2


def test_score_index_matches_label() -> None:
    for password in ("123456", "Ab1!", "Tr0ub4dor&3", "kX9#mQ2!vL8$pR4nW3"):
        result = estimate_strength(password)
        assert result.label == LABELS[result.score]
        assert 0 <= result.score <= 4


def test_common_passwords_list_not_empty() -> None:
    assert len(COMMON_PASSWORDS) >= 20
    assert all(SEQUENCES)
