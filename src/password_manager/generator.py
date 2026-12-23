"""Генератор случайных паролей и парольных фраз.

Все случайные решения принимаются модулем secrets (криптостойкий генератор),
а не модулем random, чтобы последовательность нельзя было предсказать.
"""

from __future__ import annotations

import math
import secrets
from dataclasses import dataclass

from .errors import ValidationError

LOWER = "abcdefghijklmnopqrstuvwxyz"
UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
DIGITS = "0123456789"
SYMBOLS = "!@#$%^&*()-_=+[]{}<>?/.,;"
AMBIGUOUS = "il1Lo0O"

MIN_LENGTH = 6
MAX_LENGTH = 128
DEFAULT_LENGTH = 16

# 64 слова по 6 бит энтропии каждое: 4 слова дают 24 бита, 6 слов - 36 бит.
WORDLIST = (
    "anchor", "apple", "arrow", "beach", "bench", "berry", "blade", "blank",
    "bloom", "bottle", "bridge", "bright", "brook", "cabin", "candle", "carpet",
    "castle", "cedar", "chalk", "cherry", "circle", "cliff", "cloud", "coffee",
    "copper", "coral", "crane", "crystal", "dawn", "delta", "desert", "dolphin",
    "eagle", "ember", "fabric", "falcon", "fence", "field", "flame", "flute",
    "forest", "fountain", "garden", "glacier", "grape", "harbor", "honey", "island",
    "jungle", "kettle", "lantern", "lemon", "lilac", "magnet", "maple", "meadow",
    "melon", "mirror", "nectar", "olive", "onyx", "orange", "orchard", "otter",
)


@dataclass(frozen=True)
class GeneratorOptions:
    """Параметры генерации пароля."""

    length: int = DEFAULT_LENGTH
    lower: bool = True
    upper: bool = True
    digits: bool = True
    symbols: bool = True
    exclude_ambiguous: bool = False

    def validate(self) -> None:
        """Проверить параметры, выбросить ValidationError при нарушении."""
        if not (MIN_LENGTH <= self.length <= MAX_LENGTH):
            raise ValidationError(
                f"Длина пароля должна быть от {MIN_LENGTH} до {MAX_LENGTH} символов"
            )
        if not any((self.lower, self.upper, self.digits, self.symbols)):
            raise ValidationError("Включите хотя бы один класс символов")

    def alphabet(self) -> str:
        """Итоговый алфавит пароля."""
        self.validate()
        parts = []
        if self.lower:
            parts.append(LOWER)
        if self.upper:
            parts.append(UPPER)
        if self.digits:
            parts.append(DIGITS)
        if self.symbols:
            parts.append(SYMBOLS)
        alphabet = "".join(parts)
        if self.exclude_ambiguous:
            alphabet = "".join(ch for ch in alphabet if ch not in AMBIGUOUS)
        return alphabet

    def entropy_bits(self) -> float:
        """Теоретическая энтропия пароля при данных параметрах."""
        alphabet = self.alphabet()
        return round(self.length * math.log2(len(alphabet)), 1)


def generate(options: GeneratorOptions | None = None) -> str:
    """Сгенерировать пароль по заданным параметрам.

    В пароль гарантированно попадает хотя бы один символ из каждого
    включённого класса, после чего символы перемешиваются криптостойким
    перемешиванием.
    """
    options = options or GeneratorOptions()
    options.validate()

    required: list[str] = []
    if options.lower:
        required.append(secrets.choice(_filter(LOWER, options.exclude_ambiguous)))
    if options.upper:
        required.append(secrets.choice(_filter(UPPER, options.exclude_ambiguous)))
    if options.digits:
        required.append(secrets.choice(_filter(DIGITS, options.exclude_ambiguous)))
    if options.symbols:
        required.append(secrets.choice(SYMBOLS))

    if len(required) > options.length:
        raise ValidationError(
            "Длина пароля меньше числа включённых классов символов"
        )

    alphabet = options.alphabet()
    rest = [secrets.choice(alphabet) for _ in range(options.length - len(required))]
    chars = required + rest
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def _filter(charset: str, exclude_ambiguous: bool) -> str:
    if not exclude_ambiguous:
        return charset
    filtered = "".join(ch for ch in charset if ch not in AMBIGUOUS)
    return filtered or charset


def generate_passphrase(
    words: int = 4,
    separator: str = "-",
    add_digits: bool = True,
    capitalize: bool = True,
) -> str:
    """Сгенерировать парольную фразу из слов словаря WORDLIST."""
    if not 3 <= words <= 8:
        raise ValidationError("Число слов в парольной фразе должно быть от 3 до 8")
    if not 1 <= len(separator) <= 3:
        raise ValidationError("Разделитель должен быть длиной от 1 до 3 символов")

    # слова выбираются без повторений, порядок случайный
    picked = secrets.SystemRandom().sample(WORDLIST, words)
    if capitalize:
        picked = [word.capitalize() for word in picked]
    phrase = separator.join(picked)
    if add_digits:
        phrase += separator + str(secrets.randbelow(90) + 10)
    return phrase


def passphrase_entropy_bits(words: int = 4, add_digits: bool = True) -> float:
    """Оценка энтропии парольной фразы: log2(словаря) на слово плюс цифры."""
    bits = words * math.log2(len(WORDLIST))
    if add_digits:
        bits += math.log2(90)
    return round(bits, 1)
