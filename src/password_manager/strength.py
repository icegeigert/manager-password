"""Оценка стойкости пароля без внешних словарей.

Используется упрощённая энтропийная модель: размер алфавита определяется
по фактически присутствующим классам символов, длина умножается на
log2(мощности алфавита). Затем применяются штрафы за словарные пароли,
повторы и последовательности.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

LOWER = "abcdefghijklmnopqrstuvwxyz"
UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
DIGITS = "0123456789"
SYMBOLS = "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~"

LABELS = ("Очень слабый", "Слабый", "Средний", "Сильный", "Отличный")

COMMON_PASSWORDS = frozenset(
    {
        "123456",
        "12345678",
        "123456789",
        "12345",
        "qwerty",
        "qwerty123",
        "password",
        "password1",
        "111111",
        "abc123",
        "letmein",
        "admin",
        "welcome",
        "monkey",
        "dragon",
        "football",
        "iloveyou",
        "sunshine",
        "princess",
        "1234567",
        "123123",
        "654321",
        "000000",
        "qwertyuiop",
        "zxcvbnm",
        "пароль",
        "йцукен",
        "1234567890",
    }
)

# Клавиатурные и алфавитные последовательности длиной не менее 4 символов.
SEQUENCES = (
    "qwertyuiop",
    "asdfghjkl",
    "zxcvbnm",
    "abcdefghijklmnopqrstuvwxyz",
    "0123456789",
    "9876543210",
)

# Подстановки символов, которые встречаются в паролях вместо букв.
# Цифра 1 может означать и l, и i, поэтому строятся два варианта строки.
_LEET_AS_L = str.maketrans(
    {"0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "!": "i"}
)
_LEET_AS_I = str.maketrans(
    {"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "!": "i"}
)


@dataclass(frozen=True)
class StrengthResult:
    """Результат оценки пароля."""

    score: int
    label: str
    entropy_bits: float
    warnings: tuple[str, ...] = ()

    @property
    def is_weak(self) -> bool:
        return self.score <= 1


def _alphabet_size(password: str) -> int:
    size = 0
    if any(ch in LOWER for ch in password):
        size += len(LOWER)
    if any(ch in UPPER for ch in password):
        size += len(UPPER)
    if any(ch in DIGITS for ch in password):
        size += len(DIGITS)
    if any(ch in SYMBOLS for ch in password):
        size += len(SYMBOLS)
    if any(ch.isspace() for ch in password):
        size += 1
    return max(size, 1)


def _deleet_variants(password: str) -> set[str]:
    """Варианты расшифровки типичных подстановок символов."""
    lowered = password.lower()
    return {lowered.translate(_LEET_AS_L), lowered.translate(_LEET_AS_I)}


def _has_sequence(password: str) -> bool:
    lowered = password.lower()
    for seq in SEQUENCES:
        for start in range(len(seq) - 3):
            part = seq[start : start + 4]
            if part in lowered or part[::-1] in lowered:
                return True
    return False


def _has_repeat(password: str) -> bool:
    return re.search(r"(.)\1\1", password) is not None


def estimate_strength(password: str) -> StrengthResult:
    """Оценить стойкость пароля по шкале 0..4."""
    if not password:
        return StrengthResult(0, LABELS[0], 0.0, ("Пароль пустой",))

    warnings: list[str] = []
    entropy = len(password) * math.log2(_alphabet_size(password))
    score = 0
    if entropy >= 80:
        score = 4
    elif entropy >= 60:
        score = 3
    elif entropy >= 40:
        score = 2
    elif entropy >= 28:
        score = 1

    normalized = password.lower()
    if normalized in COMMON_PASSWORDS or _deleet_variants(normalized) & COMMON_PASSWORDS:
        warnings.append("Пароль входит в список самых распространённых")
        score = 0
    if _has_sequence(password):
        warnings.append("Пароль содержит последовательность символов или цифр")
        score = min(score, 1)
    if _has_repeat(password):
        warnings.append("Пароль содержит повторяющиеся символы")
        score = min(score, 2)
    if len(password) < 8:
        warnings.append("Длина пароля меньше 8 символов")
        score = min(score, 1)
    if len(password) < 12 and score == 4:
        warnings.append("Для максимальной оценки желательно не менее 12 символов")
        score = 3
    unique = len(set(password))
    if unique <= 4:
        warnings.append("Слишком мало различных символов")
        score = min(score, 1)
    elif unique < max(3, len(password) // 3):
        warnings.append("Слишком мало различных символов")
        score = min(score, 2)

    return StrengthResult(score, LABELS[score], round(entropy, 1), tuple(warnings))
