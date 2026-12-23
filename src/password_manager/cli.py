"""Интерфейс командной строки менеджера паролей."""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from pathlib import Path

from . import __version__
from .errors import PasswordManagerError, ValidationError
from .generator import (
    DEFAULT_LENGTH,
    MAX_LENGTH,
    MIN_LENGTH,
    GeneratorOptions,
)
from .paths import default_vault_path
from .service import PasswordManager

ENV_MASTER = "PM_MASTER_PASSWORD"
PROGRAM = "pm"


# ----------------------------------------------------------------------
# вспомогательные функции
# ----------------------------------------------------------------------
def _interactive() -> bool:
    """Есть ли интерактивный ввод (терминал), а не конвейер или тест."""
    try:
        return sys.stdin is not None and sys.stdin.isatty()
    except (ValueError, OSError):
        return False


def _prompt(text: str, default: str = "") -> str:
    """Запросить строку у пользователя, если сеанс интерактивный."""
    if not _interactive():
        return default
    value = input(text).strip()
    return value or default


def _read_master(prompt: str = "Мастер-пароль: ", confirm: bool = False) -> str:
    """Прочитать мастер-пароль из окружения или консоли.

    Переменная окружения PM_MASTER_PASSWORD используется в автоматических
    тестах и сценариях, где интерактивный ввод недоступен.
    """
    env_value = os.environ.get(ENV_MASTER)
    if env_value:
        return env_value
    first = getpass.getpass(prompt)
    if confirm:
        second = getpass.getpass("Повторите мастер-пароль: ")
        if first != second:
            raise ValidationError("Введённые пароли не совпадают")
    return first


def _read_secret(prompt: str, confirm: bool = False) -> str:
    """Прочитать значение, которое не должно попадать в историю команд."""
    first = getpass.getpass(prompt)
    if confirm:
        second = getpass.getpass("Повторите ввод: ")
        if first != second:
            raise ValidationError("Введённые значения не совпадают")
    return first


def _truncate(text: str, width: int = 32) -> str:
    text = str(text)
    return text if len(text) <= width else text[: width - 1] + "…"


def _table(headers: list[str], rows: list[list[str]]) -> str:
    """Простая текстовая таблица без внешних библиотек."""
    cells = [[_truncate(cell) for cell in row] for row in rows]
    widths = [len(header) for header in headers]
    for row in cells:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))
    line = "  ".join(header.ljust(widths[i]) for i, header in enumerate(headers))
    separator = "  ".join("-" * widths[i] for i in range(len(headers)))
    body = [
        "  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row))
        for row in cells
    ]
    return "\n".join([line, separator, *body])


def _open_vault(args: argparse.Namespace) -> PasswordManager:
    """Открыть существующее хранилище, запросив мастер-пароль."""
    manager = PasswordManager(args.vault)
    if not manager.is_initialized():
        raise ValidationError(
            f"Хранилище не найдено: {manager.vault_path}\n"
            f"Создайте его командой: {PROGRAM} init"
        )
    manager.unlock(_read_master())
    return manager


def _mask(text: str) -> str:
    return "•" * min(len(text), 24)


# ----------------------------------------------------------------------
# обработчики команд
# ----------------------------------------------------------------------
def cmd_init(args: argparse.Namespace) -> int:
    manager = PasswordManager(args.vault)
    if manager.is_initialized():
        raise ValidationError(f"Хранилище уже существует: {manager.vault_path}")
    master = _read_master("Придумайте мастер-пароль: ", confirm=True)
    manager.create_vault(master)
    print(f"Хранилище создано: {manager.vault_path}")
    print("Мастер-пароль не восстанавливается. Сохраните его в надёжном месте.")
    manager.close()
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    manager = _open_vault(args)
    try:
        title = args.title or _prompt("Название: ")
        username = args.username
        if username is None:
            username = _prompt("Логин (можно оставить пустым): ")

        if args.generate:
            options = _options_from_args(args)
            password = manager.generate_password(options)
            print(f"Сгенерированный пароль: {password}")
        elif args.password is not None:
            password = args.password
        else:
            password = _read_secret("Пароль записи: ", confirm=True)

        entry = manager.add_entry(
            title=title,
            password=password,
            username=username,
            url=args.url or "",
            notes=args.notes or "",
            category=args.category,
            allow_duplicate=args.allow_duplicate,
        )
        print(f"Добавлена запись #{entry.id}: {entry.title}")
        strength = manager.check_strength(entry.password).label
        print(f"Стойкость пароля: {strength}")
        return 0
    finally:
        manager.close()


def cmd_list(args: argparse.Namespace) -> int:
    manager = _open_vault(args)
    try:
        entries = manager.list_entries(args.query or "", args.category)
        if not entries:
            print("Записей не найдено.")
            return 0
        rows = [
            [
                str(entry.id),
                entry.title,
                entry.username,
                entry.category,
                _mask(entry.password),
                entry.url,
            ]
            for entry in entries
        ]
        print(
            _table(
                ["ID", "Название", "Логин", "Категория", "Пароль", "Адрес"],
                rows,
            )
        )
        print(f"\nВсего записей: {len(entries)}")
        return 0
    finally:
        manager.close()


def cmd_search(args: argparse.Namespace) -> int:
    args.query = " ".join(args.query)
    args.category = None
    return cmd_list(args)


def cmd_show(args: argparse.Namespace) -> int:
    manager = _open_vault(args)
    try:
        entry = manager.get_entry(args.id)
        strength = manager.check_strength(entry.password)
        print(f"ID:          {entry.id}")
        print(f"Название:    {entry.title}")
        print(f"Логин:       {entry.username}")
        print(f"Пароль:      {entry.password if args.reveal else _mask(entry.password)}")
        print(f"Адрес:       {entry.url}")
        print(f"Категория:   {entry.category}")
        print(f"Заметки:     {entry.notes}")
        print(f"Стойкость:   {strength.label} ({strength.entropy_bits} бит)")
        print(f"Создано:     {entry.created_at}")
        print(f"Изменено:    {entry.updated_at}")
        if not args.reveal:
            print("\nПароль скрыт. Используйте флаг --reveal для показа.")
        return 0
    finally:
        manager.close()


def cmd_edit(args: argparse.Namespace) -> int:
    manager = _open_vault(args)
    try:
        changes = {}
        for field in ("title", "username", "password", "url", "notes", "category"):
            value = getattr(args, field)
            if value is not None:
                changes[field] = value
        if not changes and not _interactive():
            raise ValidationError(
                "Укажите хотя бы одно изменяемое поле: -t, -u, -p, --url, -n, -c"
            )
        if not changes:
            current = manager.get_entry(args.id)
            print("Пустое значение оставляет поле без изменений.")
            prompt_title = input(f"Название [{current.title}]: ").strip()
            prompt_username = input(f"Логин [{current.username}]: ").strip()
            prompt_url = input(f"Адрес [{current.url}]: ").strip()
            prompt_category = input(f"Категория [{current.category}]: ").strip()
            prompt_notes = input(f"Заметки [{current.notes}]: ").strip()
            prompt_password = _read_secret("Новый пароль (Enter – не менять): ")
            for field, value in (
                ("title", prompt_title),
                ("username", prompt_username),
                ("url", prompt_url),
                ("category", prompt_category),
                ("notes", prompt_notes),
                ("password", prompt_password),
            ):
                if value:
                    changes[field] = value
        if not changes:
            print("Изменений нет.")
            return 0
        entry = manager.update_entry(args.id, **changes)
        print(f"Запись #{entry.id} обновлена: {entry.title}")
        return 0
    finally:
        manager.close()


def cmd_delete(args: argparse.Namespace) -> int:
    manager = _open_vault(args)
    try:
        entry = manager.get_entry(args.id)
        if not args.yes and not _interactive():
            raise ValidationError(
                f"Для удаления записи «{entry.title}» в неинтерактивном режиме "
                "добавьте флаг --yes"
            )
        if not args.yes:
            answer = input(f"Удалить запись «{entry.title}»? [y/N]: ").strip().lower()
            if answer not in {"y", "yes", "д", "да"}:
                print("Удаление отменено.")
                return 0
        manager.delete_entry(entry.id)
        print(f"Запись #{entry.id} удалена.")
        return 0
    finally:
        manager.close()


def cmd_gen(args: argparse.Namespace) -> int:
    manager = PasswordManager(args.vault)
    if args.passphrase:
        phrase = manager.generate_passphrase(
            words=args.words,
            add_digits=not args.no_digits_phrase,
        )
        print(phrase)
        return 0
    options = _options_from_args(args)
    password = manager.generate_password(options)
    print(password)
    print(
        f"Длина: {len(password)}, энтропия: ~{options.entropy_bits()} бит, "
        f"стойкость: {manager.check_strength(password).label}",
        file=sys.stderr,
    )
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    manager = _open_vault(args)
    try:
        if args.format == "json":
            count = manager.export_json(args.path, with_passwords=args.with_passwords)
        else:
            count = manager.export_csv(args.path, with_passwords=args.with_passwords)
        print(f"Экспортировано записей: {count} → {args.path}")
        if not args.with_passwords:
            print("Пароли не выгружены. Для полной выгрузки добавьте --with-passwords.")
        else:
            print("ВНИМАНИЕ: файл содержит пароли в открытом виде. Удалите его после использования.")
        return 0
    finally:
        manager.close()


def cmd_import(args: argparse.Namespace) -> int:
    manager = _open_vault(args)
    try:
        result = manager.import_csv(args.path)
        print(
            f"Добавлено: {result.added}, пропущено дубликатов: {result.skipped}, "
            f"ошибок: {len(result.errors)}"
        )
        for error in result.errors:
            print(f"  {error}")
        return 0
    finally:
        manager.close()


def cmd_stats(args: argparse.Namespace) -> int:
    manager = _open_vault(args)
    try:
        stats = manager.stats()
        print(f"Хранилище:            {manager.vault_path}")
        print(f"Всего записей:        {stats.total}")
        print(f"Слабых паролей:       {stats.weak}")
        print(f"Повторяющихся:        {stats.reused}")
        print(f"Короче 12 символов:   {stats.short}")
        print(f"Средняя длина:        {stats.average_length}")
        if stats.categories:
            print("Категории:")
            for name, count in stats.categories.items():
                print(f"  {name}: {count}")
        return 0
    finally:
        manager.close()


def cmd_passwd(args: argparse.Namespace) -> int:
    manager = _open_vault(args)
    try:
        new_password = _read_master("Новый мастер-пароль: ", confirm=True)
        manager.change_master_password(_read_master("Текущий мастер-пароль: "), new_password)
        print("Мастер-пароль изменён, все записи перешифрованы.")
        return 0
    finally:
        manager.close()


def cmd_gui(args: argparse.Namespace) -> int:
    from .gui import run_gui

    run_gui(args.vault)
    return 0


def cmd_version(args: argparse.Namespace) -> int:
    print(f"{PROGRAM} {__version__}")
    return 0


def _options_from_args(args: argparse.Namespace) -> GeneratorOptions:
    options = GeneratorOptions(
        length=args.length,
        lower=not args.no_lower,
        upper=not args.no_upper,
        digits=not args.no_digits,
        symbols=not args.no_symbols,
        exclude_ambiguous=args.exclude_ambiguous,
    )
    options.validate()
    return options


# ----------------------------------------------------------------------
# разбор аргументов
# ----------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROGRAM,
        description="Менеджер паролей: локальное зашифрованное хранилище учётных данных.",
    )
    parser.add_argument(
        "--vault",
        default=str(default_vault_path()),
        help="путь к файлу хранилища (по умолчанию %(default)s)",
    )
    subparsers = parser.add_subparsers(dest="command", metavar="команда")

    # init
    p_init = subparsers.add_parser("init", help="создать новое хранилище")
    p_init.set_defaults(func=cmd_init)

    # общие параметры генерации
    def add_generator_args(sub: argparse.ArgumentParser) -> None:
        sub.add_argument("-l", "--length", type=int, default=DEFAULT_LENGTH,
                         help=f"длина пароля, от {MIN_LENGTH} до {MAX_LENGTH}")
        sub.add_argument("--no-lower", action="store_true", help="без строчных букв")
        sub.add_argument("--no-upper", action="store_true", help="без прописных букв")
        sub.add_argument("--no-digits", action="store_true", help="без цифр")
        sub.add_argument("--no-symbols", action="store_true", help="без спецсимволов")
        sub.add_argument("--exclude-ambiguous", action="store_true",
                         help="исключить похожие символы il1Lo0O")

    # add
    p_add = subparsers.add_parser("add", help="добавить запись")
    p_add.add_argument("-t", "--title", help="название сервиса")
    p_add.add_argument("-u", "--username", help="логин")
    p_add.add_argument("-p", "--password", help="пароль (не рекомендуется указывать в команде)")
    p_add.add_argument("-g", "--generate", action="store_true", help="сгенерировать пароль")
    p_add.add_argument("--url", help="адрес сайта")
    p_add.add_argument("-n", "--notes", help="заметка")
    p_add.add_argument("-c", "--category", default="Прочее", help="категория")
    p_add.add_argument("--allow-duplicate", action="store_true",
                       help="разрешить дубликат название+логин")
    add_generator_args(p_add)
    p_add.set_defaults(func=cmd_add)

    # list
    p_list = subparsers.add_parser("list", help="показать записи")
    p_list.add_argument("-q", "--query", help="поисковый запрос")
    p_list.add_argument("-c", "--category", help="фильтр по категории")
    p_list.set_defaults(func=cmd_list)

    # search
    p_search = subparsers.add_parser("search", help="найти записи по запросу")
    p_search.add_argument("query", nargs="+", help="слова запроса")
    p_search.set_defaults(func=cmd_search)

    # show
    p_show = subparsers.add_parser("show", help="показать запись целиком")
    p_show.add_argument("id", type=int, help="идентификатор записи")
    p_show.add_argument("--reveal", action="store_true", help="показать пароль")
    p_show.set_defaults(func=cmd_show)

    # edit
    p_edit = subparsers.add_parser("edit", help="изменить запись")
    p_edit.add_argument("id", type=int, help="идентификатор записи")
    p_edit.add_argument("-t", "--title")
    p_edit.add_argument("-u", "--username")
    p_edit.add_argument("-p", "--password")
    p_edit.add_argument("--url")
    p_edit.add_argument("-n", "--notes")
    p_edit.add_argument("-c", "--category")
    p_edit.set_defaults(func=cmd_edit)

    # delete
    p_delete = subparsers.add_parser("delete", help="удалить запись")
    p_delete.add_argument("id", type=int, help="идентификатор записи")
    p_delete.add_argument("-y", "--yes", action="store_true", help="без подтверждения")
    p_delete.set_defaults(func=cmd_delete)

    # gen
    p_gen = subparsers.add_parser("gen", help="сгенерировать пароль")
    add_generator_args(p_gen)
    p_gen.add_argument("--passphrase", action="store_true", help="режим парольной фразы")
    p_gen.add_argument("--words", type=int, default=4, help="число слов во фразе")
    p_gen.add_argument("--no-digits-phrase", action="store_true",
                       help="не добавлять цифры в парольную фразу")
    p_gen.set_defaults(func=cmd_gen)

    # export
    p_export = subparsers.add_parser("export", help="экспорт записей")
    p_export.add_argument("path", help="файл для выгрузки")
    p_export.add_argument("--format", choices=("csv", "json"), default="csv")
    p_export.add_argument("--with-passwords", action="store_true",
                          help="включить пароли в открытом виде")
    p_export.set_defaults(func=cmd_export)

    # import
    p_import = subparsers.add_parser("import", help="импорт записей из CSV")
    p_import.add_argument("path", help="файл CSV")
    p_import.set_defaults(func=cmd_import)

    # stats
    p_stats = subparsers.add_parser("stats", help="статистика по хранилищу")
    p_stats.set_defaults(func=cmd_stats)

    # passwd
    p_passwd = subparsers.add_parser("passwd", help="сменить мастер-пароль")
    p_passwd.set_defaults(func=cmd_passwd)

    # gui
    p_gui = subparsers.add_parser("gui", help="открыть графический интерфейс")
    p_gui.set_defaults(func=cmd_gui)

    # version
    p_version = subparsers.add_parser("version", help="версия программы")
    p_version.set_defaults(func=cmd_version)

    return parser


def main(argv: list[str] | None = None) -> int:
    """Точка входа CLI. Возвращает код завершения."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 2

    try:
        return int(args.func(args))
    except PasswordManagerError as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nПрервано пользователем.", file=sys.stderr)
        return 130
    except OSError as error:
        print(f"Ошибка ввода-вывода: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
