"""Замеры производительности ключевых операций.

Скрипт используется для отчёта по практике: фиксирует время вывода ключа,
скорость вставки и чтения записей, размер файла хранилища.

Запуск:
    python scripts/benchmark.py
"""

from __future__ import annotations

import statistics
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from password_manager.crypto import DEFAULT_ITERATIONS, derive_key, generate_salt  # noqa: E402
from password_manager.generator import GeneratorOptions, generate  # noqa: E402
from password_manager.service import PasswordManager  # noqa: E402

MASTER = "Master#2026"
ENTRIES = 1000


def measure(function, repeats: int = 5) -> tuple[float, float]:
    """Вернуть медиану и минимум времени выполнения в миллисекундах."""
    samples = []
    for _ in range(repeats):
        started = time.perf_counter()
        function()
        samples.append((time.perf_counter() - started) * 1000)
    return statistics.median(samples), min(samples)


def main() -> int:
    salt = generate_salt()

    print("1. Вывод ключа PBKDF2-HMAC-SHA256")
    for iterations in (100_000, 300_000, 600_000):
        median, best = measure(
            lambda value=iterations: derive_key(MASTER, salt, value), repeats=3
        )
        print(f"   {iterations:>7} итераций: медиана {median:6.1f} мс, минимум {best:6.1f} мс")

    with tempfile.TemporaryDirectory() as tmp:
        vault_path = Path(tmp) / "bench.db"
        manager = PasswordManager(vault_path)

        print("\n2. Создание хранилища")
        started = time.perf_counter()
        manager.create_vault(MASTER)
        manager.unlock(MASTER)
        print(f"   время: {(time.perf_counter() - started) * 1000:.1f} мс")

        print(f"\n3. Вставка {ENTRIES} записей")
        started = time.perf_counter()
        for index in range(ENTRIES):
            manager.add_entry(
                title=f"Сервис №{index}",
                username=f"user{index}@example.com",
                password=generate(GeneratorOptions(length=16)),
                url=f"https://service{index}.example.com",
                category="Работа" if index % 2 else "Личное",
                notes="Тестовая запись для замера производительности",
            )
        insert_time = time.perf_counter() - started
        print(f"   всего: {insert_time:.2f} с, на запись: {insert_time / ENTRIES * 1000:.2f} мс")

        print(f"\n4. Чтение и расшифрование {ENTRIES} записей")
        median, best = measure(lambda: manager.list_entries(), repeats=3)
        print(f"   медиана: {median:.1f} мс, минимум: {best:.1f} мс")

        print("\n5. Поиск по хранилищу")
        for query in ("Сервис №7", "user42", "личное"):
            median, best = measure(lambda q=query: manager.list_entries(q), repeats=3)
            print(f"   запрос «{query}»: медиана {median:6.2f} мс")

        print("\n6. Смена мастер-пароля (перешифрование всех записей)")
        started = time.perf_counter()
        manager.change_master_password(MASTER, "NewMaster#2026")
        print(f"   время: {(time.perf_counter() - started) * 1000:.0f} мс")

        manager.close()
        size = vault_path.stat().st_size
        print(f"\n7. Размер файла хранилища: {size / 1024:.1f} КБ "
              f"({size / ENTRIES:.0f} байт на запись)")

    print(f"\nПараметры: Python {sys.version.split()[0]}, "
          f"итераций PBKDF2 по умолчанию {DEFAULT_ITERATIONS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
