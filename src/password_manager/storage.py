"""Слой хранения данных: SQLite с шифрованием чувствительных полей.

В таблице entries открытым текстом хранятся только служебные для поиска
поля: название, логин, адрес и категория. Пароль и заметки шифруются
алгоритмом Fernet (AES-128 CBC + HMAC-SHA256) и сохраняются в виде
base64-токенов в колонках password_enc и notes_enc.
"""

from __future__ import annotations

import base64
import sqlite3
from pathlib import Path

from .crypto import (
    DEFAULT_ITERATIONS,
    VaultCipher,
    derive_key,
    generate_salt,
)
from .errors import (
    CryptoError,
    EntryNotFoundError,
    InvalidMasterPasswordError,
    InvalidVaultError,
    VaultExistsError,
    VaultNotFoundError,
)
from .models import Entry, now_iso

SCHEMA_VERSION = "1"

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS entries (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT NOT NULL,
    username     TEXT NOT NULL DEFAULT '',
    url          TEXT NOT NULL DEFAULT '',
    category     TEXT NOT NULL DEFAULT 'Прочее',
    password_enc TEXT NOT NULL,
    notes_enc    TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_entries_title ON entries(title COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_entries_category ON entries(category);
"""

REQUIRED_META = frozenset({"schema_version", "kdf", "iterations", "salt", "verifier"})


class SQLiteVault:
    """Файловое хранилище записей в базе SQLite."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).expanduser()
        self._conn: sqlite3.Connection | None = None
        self._cipher: VaultCipher | None = None

    # ------------------------------------------------------------------
    # жизненный цикл
    # ------------------------------------------------------------------
    def exists(self) -> bool:
        """True, если файл хранилища существует и не пуст."""
        return self.path.exists() and self.path.stat().st_size > 0

    @property
    def is_open(self) -> bool:
        return self._conn is not None and self._cipher is not None

    def create(
        self,
        master_password: str,
        iterations: int = DEFAULT_ITERATIONS,
    ) -> None:
        """Создать новое хранилище и защитить его мастер-паролем."""
        if self.exists():
            raise VaultExistsError(f"Хранилище уже существует: {self.path}")

        self.path.parent.mkdir(parents=True, exist_ok=True)
        salt = generate_salt()
        key = derive_key(master_password, salt, iterations)
        cipher = VaultCipher(key)

        conn = sqlite3.connect(self.path)
        try:
            conn.executescript(SCHEMA)
            conn.row_factory = sqlite3.Row
            meta = {
                "schema_version": SCHEMA_VERSION,
                "kdf": "pbkdf2-hmac-sha256",
                "iterations": str(iterations),
                "salt": base64.b64encode(salt).decode("ascii"),
                "verifier": cipher.make_verifier(),
                "created_at": now_iso(),
            }
            conn.executemany(
                "INSERT INTO meta(key, value) VALUES(?, ?)",
                list(meta.items()),
            )
            conn.commit()
        except Exception:
            conn.close()
            self.path.unlink(missing_ok=True)
            raise

        self._conn = conn
        self._cipher = cipher
        self._restrict_permissions()

    def unlock(self, master_password: str) -> None:
        """Открыть существующее хранилище, проверив мастер-пароль."""
        if not self.exists():
            raise VaultNotFoundError(f"Хранилище не найдено: {self.path}")

        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            meta = self._read_meta(conn)
            if not REQUIRED_META.issubset(meta):
                raise InvalidVaultError("Файл не содержит обязательных данных хранилища")
            if meta["schema_version"] != SCHEMA_VERSION:
                raise InvalidVaultError(
                    f"Неподдерживаемая версия схемы: {meta['schema_version']}"
                )
            try:
                salt = base64.b64decode(meta["salt"])
                iterations = int(meta["iterations"])
            except (ValueError, TypeError) as exc:
                raise InvalidVaultError("Повреждённые метаданные хранилища") from exc

            cipher = VaultCipher.from_password(master_password, salt, iterations)
            if not cipher.check_verifier(meta["verifier"]):
                raise InvalidMasterPasswordError("Неверный мастер-пароль")
        except sqlite3.DatabaseError as exc:
            conn.close()
            raise InvalidVaultError("Файл повреждён или не является базой SQLite") from exc
        except Exception:
            conn.close()
            raise

        self._conn = conn
        self._cipher = cipher

    def close(self) -> None:
        """Закрыть соединение и забыть ключ шифрования."""
        if self._conn is not None:
            try:
                self._conn.close()
            finally:
                self._conn = None
                self._cipher = None

    def __enter__(self) -> "SQLiteVault":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    # ------------------------------------------------------------------
    # операции с записями
    # ------------------------------------------------------------------
    def add(self, entry: Entry) -> Entry:
        """Добавить запись, вернуть её с заполненными id и датами."""
        conn, cipher = self._require_open()
        created = entry.created_at or now_iso()
        updated = now_iso()
        cursor = conn.execute(
            """
            INSERT INTO entries
                (title, username, url, category, password_enc, notes_enc,
                 created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                entry.title,
                entry.username,
                entry.url,
                entry.category,
                cipher.encrypt(entry.password),
                cipher.encrypt(entry.notes),
                created,
                updated,
            ),
        )
        conn.commit()
        entry.id = int(cursor.lastrowid)
        entry.created_at = created
        entry.updated_at = updated
        return entry

    def update(self, entry: Entry) -> Entry:
        """Обновить существующую запись по её id."""
        conn, cipher = self._require_open()
        if entry.id is None:
            raise EntryNotFoundError("Не передан идентификатор записи")
        updated = now_iso()
        cursor = conn.execute(
            """
            UPDATE entries
               SET title = ?, username = ?, url = ?, category = ?,
                   password_enc = ?, notes_enc = ?, updated_at = ?
             WHERE id = ?
            """,
            (
                entry.title,
                entry.username,
                entry.url,
                entry.category,
                cipher.encrypt(entry.password),
                cipher.encrypt(entry.notes),
                updated,
                entry.id,
            ),
        )
        if cursor.rowcount == 0:
            conn.rollback()
            raise EntryNotFoundError(f"Запись с id={entry.id} не найдена")
        conn.commit()
        entry.updated_at = updated
        return entry

    def delete(self, entry_id: int) -> None:
        """Удалить запись по идентификатору."""
        conn, _ = self._require_open()
        cursor = conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,))
        if cursor.rowcount == 0:
            conn.rollback()
            raise EntryNotFoundError(f"Запись с id={entry_id} не найдена")
        conn.commit()

    def get(self, entry_id: int) -> Entry:
        """Получить одну запись, расшифровав её поля."""
        conn, _ = self._require_open()
        row = conn.execute("SELECT * FROM entries WHERE id = ?", (entry_id,)).fetchone()
        if row is None:
            raise EntryNotFoundError(f"Запись с id={entry_id} не найдена")
        return self._row_to_entry(row)

    def all(self) -> list[Entry]:
        """Все записи, отсортированные по названию без учёта регистра."""
        conn, _ = self._require_open()
        rows = conn.execute(
            "SELECT * FROM entries ORDER BY title COLLATE NOCASE, id"
        ).fetchall()
        return [self._row_to_entry(row) for row in rows]

    def count(self) -> int:
        """Число записей в хранилище."""
        conn, _ = self._require_open()
        return int(conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0])

    # ------------------------------------------------------------------
    # обслуживание хранилища
    # ------------------------------------------------------------------
    def change_master_password(
        self,
        new_password: str,
        iterations: int | None = None,
    ) -> None:
        """Сменить мастер-пароль, перешифровав все записи в одной транзакции."""
        conn, old_cipher = self._require_open()
        meta = self._read_meta(conn)
        new_iterations = iterations or int(meta["iterations"])

        salt = generate_salt()
        new_key = derive_key(new_password, salt, new_iterations)
        new_cipher = VaultCipher(new_key)

        conn.execute("BEGIN IMMEDIATE")
        try:
            rows = conn.execute("SELECT * FROM entries").fetchall()
            for row in rows:
                password = old_cipher.decrypt(row["password_enc"])
                notes = old_cipher.decrypt(row["notes_enc"])
                conn.execute(
                    "UPDATE entries SET password_enc = ?, notes_enc = ? WHERE id = ?",
                    (new_cipher.encrypt(password), new_cipher.encrypt(notes), row["id"]),
                )
            conn.executemany(
                "UPDATE meta SET value = ? WHERE key = ?",
                [
                    (str(new_iterations), "iterations"),
                    (base64.b64encode(salt).decode("ascii"), "salt"),
                    (new_cipher.make_verifier(), "verifier"),
                ],
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise

        self._cipher = new_cipher

    def vacuum(self) -> None:
        """Пересобрать файл базы, чтобы освободить место удалённых записей."""
        conn, _ = self._require_open()
        conn.execute("VACUUM")

    def meta_snapshot(self) -> dict[str, str]:
        """Служебные метаданные хранилища (без расшифрования)."""
        conn, _ = self._require_open()
        snapshot = dict(self._read_meta(conn))
        snapshot["path"] = str(self.path)
        snapshot["entries"] = str(self.count())
        return snapshot

    # ------------------------------------------------------------------
    # внутренние помощники
    # ------------------------------------------------------------------
    def _require_open(self) -> tuple[sqlite3.Connection, VaultCipher]:
        if self._conn is None or self._cipher is None:
            raise CryptoError("Хранилище не открыто")
        return self._conn, self._cipher

    @staticmethod
    def _read_meta(conn: sqlite3.Connection) -> dict[str, str]:
        rows = conn.execute("SELECT key, value FROM meta").fetchall()
        return {row["key"]: row["value"] for row in rows}

    def _row_to_entry(self, row: sqlite3.Row) -> Entry:
        _, cipher = self._require_open()
        return Entry(
            id=int(row["id"]),
            title=row["title"],
            username=row["username"],
            url=row["url"],
            category=row["category"],
            password=cipher.decrypt(row["password_enc"]),
            notes=cipher.decrypt(row["notes_enc"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def _restrict_permissions(self) -> None:
        """Ограничить доступ к файлу хранилища только владельцем (Unix)."""
        try:
            self.path.chmod(0o600)
        except OSError:
            pass
