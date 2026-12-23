# Архитектура приложения

## 1. Общая схема слоёв

Приложение разделено на слои по направлению зависимостей. Верхние слои
обращаются к нижним, обратных зависимостей нет.

```
Интерфейсы            cli.py        gui.py        mobile/main.py
                          \            |            /
Сервисный слой            +------- service.py ----+
                                     |
Домен                     models.py, validators.py, generator.py, strength.py
                                     |
Криптография              crypto.py
                                     |
Хранение                  storage.py (SQLite + шифрование полей)
                                     |
Файловая система          paths.py, файл vault.db, экспортные CSV и JSON
```

Ключевое решение – интерфейсы не работают с SQLite напрямую. Они вызывают
методы `PasswordManager`, который проверяет данные, применяет правила
предметной области и только затем обращается к `SQLiteVault`.

## 2. Диаграмма классов

```mermaid
classDiagram
    class Entry {
        +int id
        +str title
        +str username
        +str password
        +str url
        +str notes
        +str category
        +str created_at
        +str updated_at
        +to_dict() dict
    }

    class VaultStats {
        +int total
        +int weak
        +int reused
        +int short
        +float average_length
        +dict categories
    }

    class StrengthResult {
        +int score
        +str label
        +float entropy_bits
        +tuple warnings
        +is_weak() bool
    }

    class GeneratorOptions {
        +int length
        +bool lower
        +bool upper
        +bool digits
        +bool symbols
        +bool exclude_ambiguous
        +validate() None
        +alphabet() str
        +entropy_bits() float
    }

    class VaultCipher {
        +encrypt(str) str
        +decrypt(str) str
        +make_verifier() str
        +check_verifier(str) bool
        +from_password(str, bytes, int) VaultCipher
    }

    class SQLiteVault {
        -Path path
        -Connection _conn
        -VaultCipher _cipher
        +create(str) None
        +unlock(str) None
        +add(Entry) Entry
        +get(int) Entry
        +all() list
        +update(Entry) Entry
        +delete(int) None
        +change_master_password(str) None
    }

    class PasswordManager {
        +Path vault_path
        +create_vault(str) None
        +unlock(str) None
        +add_entry(...) Entry
        +update_entry(...) Entry
        +list_entries(str, str) list
        +stats() VaultStats
        +export_csv(...) int
        +import_csv(...) ImportResult
        +generate_password(...) str
        +check_strength(str) StrengthResult
    }

    PasswordManager "1" --> "1" SQLiteVault
    PasswordManager ..> Entry
    PasswordManager ..> VaultStats
    PasswordManager ..> StrengthResult
    PasswordManager ..> GeneratorOptions
    SQLiteVault "1" --> "1" VaultCipher
    SQLiteVault ..> Entry
```

## 3. Диаграмма последовательности. Открытие хранилища

```mermaid
sequenceDiagram
    participant U as Пользователь
    participant CLI as cli.py
    participant S as PasswordManager
    participant V as SQLiteVault
    participant C as VaultCipher

    U->>CLI: pm list
    CLI->>U: запрос мастер-пароля (скрытый ввод)
    U->>CLI: мастер-пароль
    CLI->>S: unlock(master)
    S->>V: unlock(master)
    V->>V: чтение метаданных (соль, итерации, верификатор)
    V->>C: from_password(master, salt, iterations)
    C-->>V: ключ и объект шифрования
    V->>C: check_verifier(verifier)
    alt пароль верный
        C-->>V: True
        V-->>S: хранилище открыто
        S-->>CLI: успех
        CLI->>S: list_entries(query)
        S-->>CLI: список записей
        CLI-->>U: таблица с маскированными паролями
    else пароль неверный
        C-->>V: False
        V-->>S: InvalidMasterPasswordError
        S-->>CLI: исключение
        CLI-->>U: сообщение об ошибке, код возврата 1
    end
```

## 4. Диаграмма последовательности. Добавление записи

```mermaid
sequenceDiagram
    participant U as Пользователь
    participant CLI as cli.py
    participant S as PasswordManager
    participant V as SQLiteVault
    participant C as VaultCipher

    U->>CLI: pm add -t GitHub -u dev -g
    CLI->>S: generate_password(options)
    S-->>CLI: пароль
    CLI->>S: add_entry(title, password, username)
    S->>S: валидация полей, проверка дубликата
    S->>V: add(entry)
    V->>C: encrypt(password), encrypt(notes)
    C-->>V: токены
    V->>V: INSERT INTO entries, commit
    V-->>S: запись с id и датами
    S-->>CLI: Entry
    CLI-->>U: подтверждение и оценка стойкости
```

## 5. Модули и их назначение

| Модуль | Строк | Назначение |
| --- | --- | --- |
| `errors.py` | 45 | иерархия доменных исключений |
| `models.py` | 75 | модели `Entry`, `VaultStats`, `ImportResult`, метка времени |
| `validators.py` | 70 | нормализация и проверка полей, требования к мастер-паролю |
| `crypto.py` | 130 | PBKDF2, шифрование Fernet, верификатор |
| `generator.py` | 150 | генератор паролей и парольных фраз, параметры и энтропия |
| `strength.py` | 150 | оценка стойкости, словарь частых паролей, штрафы |
| `storage.py` | 330 | схема SQLite, CRUD с шифрованием, смена мастер-пароля |
| `service.py` | 340 | фасад бизнес-логики, поиск, статистика, CSV и JSON |
| `paths.py` | 30 | выбор пути к хранилищу по переменным окружения |
| `cli.py` | 460 | разбор аргументов и команды CLI |
| `gui.py` | 620 | окно tkinter, диалоги записи, генератора, смены пароля |
| `mobile/main.py` | 420 | экраны Kivy, прототип мобильного приложения |

## 6. Соблюдение принципов SOLID и DRY

| Принцип | Реализация |
| --- | --- |
| SRP | каждый модуль отвечает за одно: шифрование, хранение, генерация, интерфейс |
| OCP | новые классы символов и категории добавляются без изменения существующего кода |
| LSP | все доменные исключения наследуются от `PasswordManagerError` и обрабатываются единообразно |
| ISP | интерфейсы используют только нужные методы фасада, а не весь набор |
| DIP | интерфейсы зависят от `PasswordManager`, а не от `sqlite3` |
| DRY | валидация вынесена в `validators.py`, маскирование и форматирование таблиц – в помощники CLI, шифрование – в единственный класс `VaultCipher` |

## 7. Обработка ошибок

Все предсказуемые сбои описываются доменными исключениями. Интерфейсы
перехватывают только `PasswordManagerError` и ошибки ввода-вывода, поэтому
пользователь видит понятное сообщение вместо трассировки.

| Исключение | Причина | Реакция интерфейса |
| --- | --- | --- |
| `ValidationError` | пустое название, короткий мастер-пароль, неверный URL | сообщение и код возврата 1 |
| `VaultExistsError` | повторная инициализация | подсказка открыть существующее хранилище |
| `VaultNotFoundError` | файл не создан | подсказка выполнить `pm init` |
| `InvalidMasterPasswordError` | неверный пароль | сообщение без подсказок о содержимом |
| `InvalidVaultError` | файл повреждён или чужой формат | отказ от работы с файлом |
| `DuplicateEntryError` | совпали название и логин | предложение изменить название |
| `EntryNotFoundError` | запись удалена или неверный id | сообщение с идентификатором |
| `CryptoError` | повреждённый токен, закрытое хранилище | сообщение и повторный вход |

## 8. Решения по интерфейсам

**CLI.** Построен на `argparse` с подкомандами, поэтому справка и проверка
аргументов выполняются стандартными средствами. Мастер-пароль читается через
`getpass`, что исключает его попадание в историю команд.

**GUI.** Используется `tkinter` из стандартной библиотеки, дополнительных
зависимостей нет. Окно спроектировано под минимальную ширину 420 пикселей,
что позволяет демонстрировать тот же интерфейс как мобильный макет.

**Мобильный прототип.** Kivy выбран из-за единого кода для Android и настольных
систем и повторного использования модуля `service`.
