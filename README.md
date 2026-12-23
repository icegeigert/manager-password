# Менеджер паролей

Локальное приложение для хранения учётных данных: логинов, паролей, адресов
и заметок. Данные шифруются и хранятся в одном файле SQLite, сетевые
обращения отсутствуют. Есть интерфейс командной строки, графический
интерфейс и мобильный прототип на Kivy.

Учебный сквозной проект по ПМ.01 «Разработка модулей программного обеспечения
для компьютерных систем», тема № 9 «Менеджер паролей».

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Tests](https://img.shields.io/badge/tests-131%20passed%2C%201%20skipped-brightgreen)
![License](https://img.shields.io/badge/license-MIT-green)

## Возможности

- создание и открытие хранилища с мастер-паролем;
- добавление, изменение, удаление записей с категориями и заметками;
- поиск по названию, логину, адресу, категории и заметкам, фильтр по категории;
- генератор паролей: длина 6–128, классы символов, исключение похожих символов;
- генератор парольных фраз из словаря;
- оценка стойкости с предупреждениями о словарных паролях и последовательностях;
- статистика: слабые, повторяющиеся и короткие пароли;
- смена мастер-пароля с перешифрованием всех записей в транзакции;
- экспорт CSV и JSON, импорт CSV с пропуском дубликатов;
- графический интерфейс: поиск, генератор, статистика, копирование в буфер;
- мобильный прототип на Kivy из четырёх экранов;
- 132 автотеста и непрерывная интеграция.

## Безопасность

| Механизм | Реализация |
| --- | --- |
| Вывод ключа | PBKDF2-HMAC-SHA256, 300 000 итераций, соль 16 байт |
| Шифрование | Fernet: AES-128-CBC + HMAC-SHA256 |
| Проверка мастер-пароля | зашифрованный верификатор, сам пароль не хранится |
| Маскирование | пароль скрыт в списке и в `show`, открывается только с `--reveal` |
| Доступ к файлу | права 0600 в Linux и macOS |
| Буфер обмена | очистка через 30 секунд после копирования |
| Сеть | не используется |

Подробнее: [docs/day5/01_optimizaciya_i_bezopasnost.md](docs/day5/01_optimizaciya_i_bezopasnost.md).

## Быстрый старт

```bash
git clone <адрес репозитория> password-manager
cd password-manager
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python run.py init                 # создать хранилище, задать мастер-пароль
python run.py add -t GitHub -u dev -g
python run.py list
python run.py stats
python run.py gui                  # графический интерфейс
```

Хранилище по умолчанию: `~/.password_manager/vault.db`. Путь меняется ключом
`--vault` или переменной окружения `PM_VAULT`.

## Команды

| Команда | Назначение |
| --- | --- |
| `init` | создать новое хранилище |
| `add -t Название -u Логин -g` | добавить запись со сгенерированным паролем |
| `list [-q запрос] [-c категория]` | показать записи |
| `search слово ...` | найти записи |
| `show ID [--reveal]` | показать запись |
| `edit ID -c Категория` | изменить запись |
| `delete ID [--yes]` | удалить запись |
| `gen [--length 20] [--passphrase]` | сгенерировать пароль |
| `export FILE [--format csv\|json] [--with-passwords]` | выгрузить данные |
| `import FILE` | импортировать CSV |
| `stats` | статистика по хранилищу |
| `passwd` | сменить мастер-пароль |
| `gui` | открыть графический интерфейс |
| `version` | версия программы |

Полное описание: [docs/day8/01_rukovodstvo_polzovatelya.md](docs/day8/01_rukovodstvo_polzovatelya.md).

## Пример сессии

```
$ python run.py init
Придумайте мастер-пароль:
Повторите мастер-пароль:
Хранилище создано: /home/user/.password_manager/vault.db

$ python run.py add -t "Почта" -u ivanov@mail.ru -c "Почта" -g --length 16
Сгенерированный пароль: xR4!mQ7pL2#vT9n
Добавлена запись #1: Почта
Стойкость пароля: Отличный

$ python run.py list
ID  Название  Логин           Категория  Пароль            Адрес
--  --------  --------------  ---------  ----------------  -----
1   Почта     ivanov@mail.ru  Почта      ••••••••••••••••

Всего записей: 1

$ python run.py search mail
...
$ python run.py stats
Всего записей:        1
Слабых паролей:       0
```

## Структура репозитория

```
.
├── README.md
├── CHANGELOG.md
├── LICENSE
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
├── requirements-mobile.txt
├── run.py
├── .github/workflows/ci.yml
├── docs/
│   ├── dnevnik_praktiki.md
│   ├── day1/ ... day8/          документы по дням практики
│   └── presentation/            презентация для защиты
├── src/
│   ├── password_manager/        ядро, CLI, GUI
│   └── mobile/main.py           мобильный прототип на Kivy
├── tests/                       132 автотеста
└── scripts/                     замеры производительности
```

## Тестирование

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

```
131 passed, 1 skipped in 12.9s
```

Пропущенный тест проверяет запуск графического окна и выполняется только
при наличии дисплея. Тест-план, тест-кейсы и баг-репорты находятся
в каталоге [docs/day7](docs/day7).

## Замеры производительности

```bash
python scripts/benchmark.py
```

| Операция | Результат |
| --- | --- |
| Вывод ключа, 300 000 итераций | 53,6 мс |
| Создание хранилища | 103 мс |
| Чтение 1000 записей | 6,7 мс |
| Поиск по 1000 записей | 7,5–8,0 мс |
| Смена мастер-пароля, 1000 записей | 111 мс |

## Мобильный прототип

```bash
pip install -r requirements-mobile.txt
python src/mobile/main.py
```

Инструкция по сборке APK: [docs/day6/01_mobilnyy_prototip.md](docs/day6/01_mobilnyy_prototip.md).

## Документация

| Документ | Файл |
| --- | --- |
| Техническое задание | [docs/day1/01_tehnicheskoe_zadanie.md](docs/day1/01_tehnicheskoe_zadanie.md) |
| WBS | [docs/day1/02_wbs.md](docs/day1/02_wbs.md) |
| Календарный план и диаграмма Ганта | [docs/day1/03_kalendarnyy_plan.md](docs/day1/03_kalendarnyy_plan.md) |
| Устав проекта и риски | [docs/day1/04_ustav_proekta.md](docs/day1/04_ustav_proekta.md) |
| Репозиторий и Git | [docs/day2/01_repozitoriy_i_git.md](docs/day2/01_repozitoriy_i_git.md) |
| Роли и матрица RACI | [docs/day2/02_roli_i_matrica_otvetstvennosti.md](docs/day2/02_roli_i_matrica_otvetstvennosti.md) |
| Архитектура | [docs/day3/01_arhitektura.md](docs/day3/01_arhitektura.md) |
| Системная интеграция | [docs/day4/01_sistemnaya_integraciya.md](docs/day4/01_sistemnaya_integraciya.md) |
| Безопасность и оптимизация | [docs/day5/01_optimizaciya_i_bezopasnost.md](docs/day5/01_optimizaciya_i_bezopasnost.md) |
| Журнал замеров | [docs/day5/02_zhurnal_zamerov.md](docs/day5/02_zhurnal_zamerov.md) |
| Мобильный прототип | [docs/day6/01_mobilnyy_prototip.md](docs/day6/01_mobilnyy_prototip.md) |
| Тест-план | [docs/day7/01_test_plan.md](docs/day7/01_test_plan.md) |
| Тест-кейсы | [docs/day7/02_test_keysy.md](docs/day7/02_test_keysy.md) |
| Отчёт о модульных тестах | [docs/day7/03_unit_testy.md](docs/day7/03_unit_testy.md) |
| Баг-репорты | [docs/day7/04_bug_reporty.md](docs/day7/04_bug_reporty.md) |
| Результаты тестирования | [docs/day7/05_rezultaty_testirovaniya.md](docs/day7/05_rezultaty_testirovaniya.md) |
| Руководство пользователя | [docs/day8/01_rukovodstvo_polzovatelya.md](docs/day8/01_rukovodstvo_polzovatelya.md) |
| Руководство программиста | [docs/day8/02_rukovodstvo_programmista.md](docs/day8/02_rukovodstvo_programmista.md) |
| Отчёт по практике | [docs/day8/03_otchet_po_praktike.md](docs/day8/03_otchet_po_praktike.md) |
| Доклад к защите | [docs/day8/04_doklad_k_zashchite.md](docs/day8/04_doklad_k_zashchite.md) |
| Презентация | [docs/presentation/prezentaciya.pptx](docs/presentation/prezentaciya.pptx) |
| Дневник практики | [docs/dnevnik_praktiki.md](docs/dnevnik_praktiki.md) |

## Ограничения

1. Мастер-пароль не восстанавливается: утрата означает потерю данных.
2. Название, логин, адрес и категория хранятся в базе открыто, чтобы работал поиск.
3. Мобильный прототип не проверялся на устройстве Android.
4. Импорт поддерживает только собственный формат CSV.
5. Графический интерфейс покрыт дымовым тестом и ручной проверкой.

## Лицензия

MIT, см. [LICENSE](LICENSE).
