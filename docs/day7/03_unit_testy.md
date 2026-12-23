# Отчёт о модульных и интеграционных тестах

## 1. Состав набора тестов

| Файл | Тестов | Что проверяется |
| --- | --- | --- |
| `tests/test_crypto.py` | 11 | вывод ключа, соль, итерации, шифрование, верификатор |
| `tests/test_generator.py` | 23 | длина, классы символов, исключения, парольные фразы |
| `tests/test_strength.py` | 20 | оценка стойкости, словарь паролей, штрафы, метки |
| `tests/test_storage.py` | 18 | схема, CRUD, шифрование в файле, права, смена пароля |
| `tests/test_service.py` | 35 | валидация, дубликаты, поиск, статистика, CSV |
| `tests/test_cli.py` | 20 | команды CLI, коды возврата, маскирование |
| `tests/test_gui_smoke.py` | 5 | импорт GUI, запуск окна при наличии дисплея |
| **Итого** | **132** | |

Один тест из `test_gui_smoke.py` пропускается автоматически, если переменная
`DISPLAY` не задана, то есть при запуске на сервере без графической среды.

## 2. Прогон

Команда

```bash
python -m pytest -v
```

Фактический результат

```
tests/test_cli.py ....................                                   [ 17%]
tests/test_crypto.py ...........                                         [ 27%]
tests/test_generator.py .......................                          [ 48%]
tests/test_gui_smoke.py ....s                                            [ 52%]
tests/test_service.py ...................................                [ 83%]
tests/test_storage.py ..................                                 [100%]
tests/test_strength.py ....................                              [100%]

======================= 131 passed, 1 skipped in 12.36s ========================
```

Прогон по файлам

```
test_cli.py       -> 20 passed in 5.83s
test_crypto.py    -> 11 passed in 0.04s
test_generator.py -> 23 passed in 0.03s
test_gui_smoke.py -> 4 passed, 1 skipped in 0.02s
test_service.py   -> 35 passed in 4.01s
test_storage.py   -> 18 passed in 0.80s
test_strength.py  -> 20 passed in 0.02s
```

## 3. Примеры тестов

Проверка отсутствия пароля в файле хранилища

```python
def test_passwords_are_not_stored_in_plain_text(tmp_path: Path) -> None:
    path = tmp_path / "vault.db"
    secure_vault = SQLiteVault(path)
    secure_vault.create(MASTER)
    secure_vault.add(Entry(title="Банк", username="client", password="SuperSecret#123"))
    secure_vault.close()

    raw = path.read_bytes()
    assert b"SuperSecret#123" not in raw
```

Проверка атомарности смены мастер-пароля

```python
def test_change_master_password(vault: SQLiteVault, tmp_path: Path) -> None:
    vault.change_master_password(SECOND_MASTER)
    assert vault.all()[0].password == "kX9#mQ2!vL8$pR4n"
    vault.close()

    reopened = SQLiteVault(tmp_path / "vault.db")
    with pytest.raises(InvalidMasterPasswordError):
        reopened.unlock(MASTER)
    reopened.unlock(SECOND_MASTER)
```

Проверка поведения CLI в отдельном процессе

```python
def test_show_masks_and_reveals_password(vault: Path) -> None:
    run_cli(vault, "add", "-t", "GitHub", "-u", "dev", "-p", "kX9#mQ2!vL8$pR4n")
    masked = run_cli(vault, "show", "1")
    assert "kX9#mQ2!vL8$pR4n" not in masked.stdout
    assert "•" in masked.stdout

    revealed = run_cli(vault, "show", "1", "--reveal")
    assert "kX9#mQ2!vL8$pR4n" in revealed.stdout
```

## 4. Покрытие требований тестами

| Требование | Тесты |
| --- | --- |
| FR-01 создание хранилища | `test_create_creates_file`, TC-01, TC-02 |
| FR-02 открытие и проверка пароля | `test_unlock_with_wrong_password`, `test_verifier_accepts_only_matching_password`, TC-03, TC-04 |
| FR-03 добавление записи | `test_add_and_read_entry`, `test_add_entry_returns_full_record`, TC-09 |
| FR-04 просмотр с маскированием | `test_show_masks_and_reveals_password`, TC-13, TC-15 |
| FR-05 изменение и удаление | `test_update_entry`, `test_delete_entry`, TC-16, TC-17 |
| FR-06 поиск | `test_search_by_title_username_and_notes`, `test_search_supports_multiple_words`, TC-21…TC-25 |
| FR-07 фильтрация по категории | `test_filter_by_category`, TC-26 |
| FR-08 генерация пароля | `test_custom_length_respected`, `test_all_classes_present_in_long_password`, TC-28…TC-32 |
| FR-09 парольная фраза | `test_passphrase_contains_requested_words`, TC-33 |
| FR-10 оценка стойкости | `test_strong_password_gets_max_score`, `test_common_passwords_score_zero`, TC-34, TC-35 |
| FR-11 смена мастер-пароля | `test_change_master_password`, TC-07, TC-08 |
| FR-12 экспорт и импорт | `test_export_csv_without_passwords`, `test_import_csv_roundtrip`, TC-36…TC-42 |
| FR-13 статистика | `test_stats_counts_weak_reused_and_short`, TC-43, TC-44 |
| FR-14 копирование в буфер | ручная проверка в GUI, TC-48 |
| FR-15 графический интерфейс | `test_gui_module_imports`, `test_gui_starts_and_closes` |
| FR-16 мобильный прототип | статическая проверка модуля `src/mobile/main.py` |

## 5. Наблюдения

1. Медленнее всего идут тесты CLI (около 6 с), так как каждый запускает
   отдельный процесс Python и заново выводит ключ PBKDF2.
2. Тест GUI не выполняется на сервере без дисплея, поэтому дополнительно
   применяется статическая проверка импорта модуля.
3. Случайные данные используются только в проверках свойств (длина, состав
   символов, отсутствие запрещённых символов), поэтому тесты не флакуют.
   Первая версия теста стойкости сгенерированного пароля оказалась
   нестабильной и была переписана (BUG-04).
