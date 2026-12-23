# Руководство программиста

## 1. Требования к окружению разработки

| Компонент | Версия |
| --- | --- |
| Python | 3.10 и новее (проверено на 3.13.18) |
| cryptography | 42.0 и новее |
| pytest | 8.0 и новее |
| tkinter | из стандартной поставки |
| Kivy | 2.3 и новее, только для мобильного прототипа |
| Git | 2.30 и новее |

## 2. Подготовка окружения

```bash
git clone <адрес репозитория> password-manager
cd password-manager
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest
```

Установка пакета в режиме разработки добавляет команду `pm`

```bash
pip install -e .
pm --help
```

## 3. Структура исходного кода

```
src/password_manager/
├── __init__.py       версия пакета
├── __main__.py       запуск python -m password_manager
├── paths.py          выбор пути к хранилищу
├── errors.py         иерархия исключений
├── models.py         модели данных
├── validators.py     проверка и нормализация полей
├── crypto.py         PBKDF2, Fernet, верификатор
├── generator.py      генератор паролей и парольных фраз
├── strength.py       оценка стойкости
├── storage.py        SQLite и шифрование полей
├── service.py        бизнес-логика (фасад)
├── cli.py            командная строка
└── gui.py            графический интерфейс
src/mobile/main.py    прототип на Kivy
```

Правило зависимостей: `cli` и `gui` знают только `service`, `service` знает
`storage`, `validators`, `generator`, `strength` и `models`, `storage` знает
`crypto` и `models`. Обратные импорты запрещены.

## 4. Ключевые классы и функции

### 4.1. Криптография (`crypto.py`)

```python
salt = generate_salt()                     # 16 случайных байт
key = derive_key(master, salt, 300_000)    # PBKDF2-HMAC-SHA256
cipher = VaultCipher(key)
token = cipher.encrypt("пароль")           # строка base64
plain = cipher.decrypt(token)              # обратно в строку
verifier = cipher.make_verifier()          # маркер для проверки пароля
cipher.check_verifier(verifier)            # True или False
```

Ключ не хранится на диске: он вычисляется при каждом открытии хранилища.
Соль и число итераций лежат в таблице `meta`.

### 4.2. Хранилище (`storage.py`)

```python
vault = SQLiteVault("vault.db")
vault.create(master)                       # создаёт файл и метаданные
vault.unlock(master)                       # проверяет пароль
entry = vault.add(Entry(title="Почта", password="..."))
vault.update(entry)
vault.delete(entry.id)
vault.change_master_password("Новый#2026")
vault.close()
```

Метод `create` при ошибке удаляет файл, `change_master_password` работает
в транзакции `BEGIN IMMEDIATE` с откатом, `add` и `update` шифруют поля
`password` и `notes`.

### 4.3. Сервис (`service.py`)

```python
manager = PasswordManager("vault.db")
manager.create_vault("Master#2026")
manager.unlock("Master#2026")
manager.add_entry(title="GitHub", username="dev", password="...", category="Работа")
manager.list_entries("почта", category=None)
manager.stats()
manager.export_csv("backup.csv", with_passwords=False)
manager.import_csv("backup.csv")
```

Сервис проверяет состояние хранилища: любая операция без `unlock` даёт
`ValidationError`.

### 4.4. Генератор и стойкость

```python
options = GeneratorOptions(length=20, symbols=False)
password = generate(options)                    # гарантирует каждый включённый класс
options.entropy_bits()                          # оценка энтропии
result = estimate_strength("P@ssw0rd")          # StrengthResult
result.score, result.label, result.warnings
```

## 5. Соглашения о коде

1. Аннотации типов во всех публичных функциях и методах.
2. Строки документации в формате reST, на русском языке.
3. Приватные методы начинаются с подчёркивания.
4. Валидация только в `validators.py`, а не в интерфейсах.
5. Ошибки предметной области – наследники `PasswordManagerError`.
6. Никаких сетевых вызовов и обращений к системным часам, кроме меток времени.
7. Максимальная длина строки 100 символов.

## 6. Запуск и отладка

| Задача | Команда |
| --- | --- |
| Запуск CLI | `python run.py --help` |
| Запуск GUI | `python run.py gui` |
| Все тесты | `python -m pytest` |
| Один файл | `python -m pytest tests/test_service.py` |
| Один тест | `python -m pytest tests/test_crypto.py::test_wrong_key_cannot_decrypt` |
| Пропуск медленных | `python -m pytest -k "not cli"` |
| Замеры | `python scripts/benchmark.py` |
| Сборка пакета | `python -m build` |

Отладочный запуск с хранилищем во временном каталоге

```bash
export PM_VAULT=/tmp/pm-debug/vault.db
export PM_MASTER_PASSWORD='Master#2026'
python -m password_manager init
python -m password_manager add -t Тест -p 'Pass#2026word' -g
python -m password_manager stats
```

Переменная `PM_MASTER_PASSWORD` предназначена для тестов и демонстраций.
В повседневной работе её лучше не задавать.

## 7. Как добавить функцию

**Пример: новая команда CLI `categories`.**

1. Добавить метод в сервис, если требуется новая логика.
2. Написать тест в `tests/test_service.py` и `tests/test_cli.py`.
3. Добавить подкоманду в `build_parser` и обработчик `cmd_categories`.
4. Обновить README и руководство пользователя.
5. Прогнать `python -m pytest`, закоммитить с префиксом `Day N`.

**Пример: новый класс символов в генераторе.**

1. Добавить поле в `GeneratorOptions` и строку в `alphabet`.
2. Включить символ в `required`, чтобы он гарантированно попадал в пароль.
3. Добавить тест на состав пароля и на энтропию.

## 8. Тестирование

| Слой | Подход |
| --- | --- |
| `crypto`, `generator`, `strength` | чистые функции, тесты без файлов |
| `storage` | временный каталог `tmp_path`, реальная база SQLite |
| `service` | фикстуры `manager` и `filled_manager` из `conftest.py` |
| `cli` | запуск подпроцесса с переменными `PM_VAULT` и `PM_MASTER_PASSWORD` |
| `gui` | импорт модуля и создание окна при наличии `DISPLAY` |

Фикстуры объявлены в `tests/conftest.py`. Тесты не зависят от текущего
каталога и не оставляют файлов после себя.

## 9. Сборка и публикация

```bash
python -m pip install build
python -m build                       # создаёт dist/*.whl и *.tar.gz
pip install dist/password_manager-1.0.0-py3-none-any.whl
```

Релиз в Git

```bash
git tag -a v1.0.0 -m "Релиз 1.0.0"
git push origin main --tags
```

## 10. Расширение мобильного прототипа

Прототип находится в `src/mobile/main.py` и импортирует пакет из `src`.
При добавлении экрана нужно:

1. Создать класс – наследник `Screen`.
2. Добавить его в `build` приложения.
3. Обращаться к данным только через `self.service` (экземпляр `PasswordManager`).
4. Проверить сценарий по чек-листу из `docs/day6`.

## 11. Известные ограничения

1. Открытые названия, логины и категории видны в файле базы.
2. Строки паролей не затираются в памяти после использования.
3. GUI не покрыт автоматическими сценариями, только дымовым тестом.
4. Импорт поддерживает только собственный формат CSV.
5. Мобильный прототип не проверялся на устройстве Android.
6. Пакетная вставка при импорте выполняет `commit` на каждую запись.

## 12. Полезные ссылки

| Тема | Файл |
| --- | --- |
| Архитектура и диаграммы | `docs/day3/01_arhitektura.md` |
| Схема базы и системная интеграция | `docs/day4/01_sistemnaya_integraciya.md` |
| Безопасность и оптимизация | `docs/day5/01_optimizaciya_i_bezopasnost.md` |
| Мобильный прототип | `docs/day6/01_mobilnyy_prototip.md` |
| Тест-план и тест-кейсы | `docs/day7/` |
