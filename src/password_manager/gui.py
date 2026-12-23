"""Графический интерфейс менеджера паролей на tkinter.

Окно рассчитано на компактные экраны (минимальный размер 420x560), поэтому
тот же интерфейс используется как настольное приложение и как прототип
мобильного экрана при демонстрации на защите практики.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .errors import PasswordManagerError
from .generator import DEFAULT_LENGTH, MIN_LENGTH, GeneratorOptions, generate
from .service import DEFAULT_CATEGORIES, PasswordManager
from .strength import estimate_strength

CLIPBOARD_CLEAR_MS = 30_000


class PasswordManagerApp(tk.Tk):
    """Главное окно приложения."""

    def __init__(self, vault_path: str | None = None) -> None:
        super().__init__()
        self.title("Менеджер паролей")
        self.geometry("520x720")
        self.minsize(420, 560)
        self.manager = PasswordManager(vault_path)
        self._entries = []
        self._clipboard_job: str | None = None

        self._configure_style()
        self._container = ttk.Frame(self, padding=12)
        self._container.pack(fill="both", expand=True)
        self._build_unlock()

    # ------------------------------------------------------------------
    # оформление и вспомогательные элементы
    # ------------------------------------------------------------------
    def _configure_style(self) -> None:
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Title.TLabel", font=("Segoe UI", 16, "bold"))
        style.configure("Hint.TLabel", font=("Segoe UI", 9), foreground="#7f8c8d")
        style.configure("Accent.TButton", font=("Segoe UI", 10, "bold"))
        style.configure("Treeview", rowheight=26, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))

    def _clear_container(self) -> None:
        for child in self._container.winfo_children():
            child.destroy()

    def _set_status(self, text: str) -> None:
        if hasattr(self, "_status"):
            self._status.configure(text=text)

    # ------------------------------------------------------------------
    # экран входа
    # ------------------------------------------------------------------
    def _build_unlock(self) -> None:
        self._clear_container()
        frame = self._container

        ttk.Label(frame, text="Менеджер паролей", style="Title.TLabel").pack(pady=(24, 4))
        ttk.Label(
            frame,
            text=f"Хранилище: {self.manager.vault_path}",
            style="Hint.TLabel",
            wraplength=440,
        ).pack(pady=(0, 24))

        self._unlock_mode = "unlock"
        self._master_var = tk.StringVar()
        self._confirm_var = tk.StringVar()
        self._show_master = tk.BooleanVar(value=False)

        ttk.Label(frame, text="Мастер-пароль").pack(anchor="w")
        self._master_entry = ttk.Entry(
            frame, textvariable=self._master_var, show="•", font=("Segoe UI", 11)
        )
        self._master_entry.pack(fill="x", pady=(2, 8))
        self._master_entry.bind("<Return>", lambda _event: self._submit_unlock())

        self._confirm_label = ttk.Label(frame, text="Повтор мастер-пароля")
        self._confirm_entry = ttk.Entry(
            frame, textvariable=self._confirm_var, show="•", font=("Segoe UI", 11)
        )

        ttk.Checkbutton(
            frame,
            text="Показать символы",
            variable=self._show_master,
            command=self._toggle_master_visibility,
        ).pack(anchor="w", pady=(0, 12))

        ttk.Button(
            frame,
            text="Открыть хранилище",
            style="Accent.TButton",
            command=self._submit_unlock,
        ).pack(fill="x", pady=4)
        ttk.Button(
            frame,
            text="Создать новое хранилище",
            command=self._toggle_create_mode,
        ).pack(fill="x", pady=4)

        ttk.Label(
            frame,
            text=(
                "Мастер-пароль невозможно восстановить. Он не хранится в файле, "
                "по нему только выводится ключ шифрования."
            ),
            style="Hint.TLabel",
            wraplength=440,
            justify="left",
        ).pack(side="bottom", pady=12)

        self._master_entry.focus_set()

    def _toggle_master_visibility(self) -> None:
        symbol = "" if self._show_master.get() else "•"
        self._master_entry.configure(show=symbol)
        self._confirm_entry.configure(show=symbol)

    def _toggle_create_mode(self) -> None:
        if self._unlock_mode == "create":
            self._unlock_mode = "unlock"
            self._confirm_label.pack_forget()
            self._confirm_entry.pack_forget()
            return
        self._unlock_mode = "create"
        self._confirm_label.pack(anchor="w", after=self._master_entry)
        self._confirm_entry.pack(fill="x", pady=(2, 8), after=self._confirm_label)

    def _submit_unlock(self) -> None:
        master = self._master_var.get()
        try:
            if self._unlock_mode == "create":
                if master != self._confirm_var.get():
                    messagebox.showerror("Ошибка", "Введённые пароли не совпадают")
                    return
                self.manager.create_vault(master)
                self.manager.unlock(master)
            else:
                self.manager.unlock(master)
        except PasswordManagerError as error:
            messagebox.showerror("Ошибка", str(error))
            return
        self._master_var.set("")
        self._confirm_var.set("")
        self._build_vault()

    # ------------------------------------------------------------------
    # основной экран
    # ------------------------------------------------------------------
    def _build_vault(self) -> None:
        self._clear_container()
        frame = self._container

        top = ttk.Frame(frame)
        top.pack(fill="x")
        ttk.Label(top, text="Мои пароли", style="Title.TLabel").pack(side="left")
        ttk.Button(top, text="Выход", command=self._lock).pack(side="right")
        ttk.Button(top, text="+ Запись", command=self._on_add).pack(
            side="right", padx=(0, 6)
        )

        search_bar = ttk.Frame(frame)
        search_bar.pack(fill="x", pady=(10, 6))
        self._query_var = tk.StringVar()
        self._query_var.trace_add("write", lambda *_: self._refresh())
        search_entry = ttk.Entry(
            search_bar, textvariable=self._query_var, font=("Segoe UI", 11)
        )
        search_entry.pack(side="left", fill="x", expand=True)

        self._category_var = tk.StringVar(value="Все")
        categories = ["Все", *DEFAULT_CATEGORIES]
        self._category_box = ttk.Combobox(
            search_bar,
            textvariable=self._category_var,
            values=categories,
            state="readonly",
            width=12,
        )
        self._category_box.pack(side="left", padx=(6, 0))
        self._category_box.bind("<<ComboboxSelected>>", lambda _event: self._refresh())

        table_frame = ttk.Frame(frame)
        table_frame.pack(fill="both", expand=True)
        columns = ("title", "username", "category", "updated")
        self._tree = ttk.Treeview(
            table_frame, columns=columns, show="headings", selectmode="browse"
        )
        headings = {
            "title": "Название",
            "username": "Логин",
            "category": "Категория",
            "updated": "Изменено",
        }
        widths = {"title": 180, "username": 130, "category": 90, "updated": 120}
        for name in columns:
            self._tree.heading(name, text=headings[name])
            self._tree.column(name, width=widths[name], anchor="w")
        scrollbar = ttk.Scrollbar(
            table_frame, orient="vertical", command=self._tree.yview
        )
        self._tree.configure(yscrollcommand=scrollbar.set)
        self._tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self._tree.bind("<Double-1>", lambda _event: self._on_show_password())
        self._tree.bind("<<TreeviewSelect>>", lambda _event: self._update_buttons())

        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=(10, 0))
        self._action_buttons = []
        for text, command in (
            ("Показать", self._on_show_password),
            ("Копировать", self._on_copy_password),
            ("Изменить", self._on_edit),
            ("Удалить", self._on_delete),
        ):
            button = ttk.Button(actions, text=text, command=command)
            button.pack(side="left", expand=True, fill="x", padx=2)
            self._action_buttons.append(button)

        tools = ttk.Frame(frame)
        tools.pack(fill="x", pady=(6, 0))
        for text, command in (
            ("Генератор", self._on_generator),
            ("Статистика", self._on_stats),
            ("Экспорт", self._on_export),
            ("Мастер-пароль", self._on_change_master),
        ):
            ttk.Button(tools, text=text, command=command).pack(
                side="left", expand=True, fill="x", padx=2
            )

        self._status = ttk.Label(frame, text="", style="Hint.TLabel")
        self._status.pack(fill="x", pady=(8, 0))

        self._refresh()

    def _lock(self) -> None:
        self.manager.close()
        self._build_unlock()

    def _refresh(self) -> None:
        try:
            category = None if self._category_var.get() == "Все" else self._category_var.get()
            self._entries = self.manager.list_entries(self._query_var.get(), category)
        except PasswordManagerError as error:
            self._set_status(str(error))
            return

        self._tree.delete(*self._tree.get_children())
        for entry in self._entries:
            self._tree.insert(
                "",
                "end",
                iid=str(entry.id),
                values=(
                    entry.title,
                    entry.username,
                    entry.category,
                    entry.updated_at[:16],
                ),
            )
        self._set_status(f"Записей: {len(self._entries)}")
        self._update_buttons()

    def _update_buttons(self) -> None:
        state = "normal" if self._selected_id() else "disabled"
        for button in getattr(self, "_action_buttons", []):
            button.configure(state=state)

    def _selected_id(self) -> int | None:
        selection = self._tree.selection() if hasattr(self, "_tree") else ()
        return int(selection[0]) if selection else None

    # ------------------------------------------------------------------
    # действия с записями
    # ------------------------------------------------------------------
    def _on_add(self) -> None:
        dialog = EntryDialog(self, title="Новая запись")
        self.wait_window(dialog)
        if dialog.result:
            try:
                self.manager.add_entry(**dialog.result)
            except PasswordManagerError as error:
                messagebox.showerror("Ошибка", str(error))
                return
            self._refresh()
            self._set_status("Запись добавлена")

    def _on_edit(self) -> None:
        entry_id = self._selected_id()
        if entry_id is None:
            return
        try:
            entry = self.manager.get_entry(entry_id)
        except PasswordManagerError as error:
            messagebox.showerror("Ошибка", str(error))
            return
        dialog = EntryDialog(self, title="Изменить запись", entry=entry)
        self.wait_window(dialog)
        if dialog.result:
            try:
                self.manager.update_entry(entry_id, **dialog.result)
            except PasswordManagerError as error:
                messagebox.showerror("Ошибка", str(error))
                return
            self._refresh()
            self._set_status("Запись изменена")

    def _on_delete(self) -> None:
        entry_id = self._selected_id()
        if entry_id is None:
            return
        try:
            entry = self.manager.get_entry(entry_id)
        except PasswordManagerError as error:
            messagebox.showerror("Ошибка", str(error))
            return
        if not messagebox.askyesno("Удаление", f"Удалить запись «{entry.title}»?"):
            return
        self.manager.delete_entry(entry_id)
        self._refresh()
        self._set_status("Запись удалена")

    def _on_show_password(self) -> None:
        entry_id = self._selected_id()
        if entry_id is None:
            return
        entry = self.manager.get_entry(entry_id)
        strength = self.manager.check_strength(entry.password)
        details = [
            f"Название: {entry.title}",
            f"Логин: {entry.username}",
            f"Адрес: {entry.url}",
            f"Категория: {entry.category}",
            "",
            f"Пароль: {entry.password}",
            f"Стойкость: {strength.label} ({strength.entropy_bits} бит)",
        ]
        if strength.warnings:
            details.append("")
            details.extend(f"! {warning}" for warning in strength.warnings)
        messagebox.showinfo("Запись", "\n".join(details))

    def _on_copy_password(self) -> None:
        entry_id = self._selected_id()
        if entry_id is None:
            return
        entry = self.manager.get_entry(entry_id)
        self._copy_to_clipboard(entry.password)

    def _copy_to_clipboard(self, value: str) -> None:
        self.clipboard_clear()
        self.clipboard_append(value)
        self.update()
        if self._clipboard_job:
            self.after_cancel(self._clipboard_job)
        self._clipboard_job = self.after(CLIPBOARD_CLEAR_MS, self._clear_clipboard)
        self._set_status("Пароль скопирован. Буфер обмена очистится через 30 секунд.")

    def _clear_clipboard(self) -> None:
        self.clipboard_clear()
        self._clipboard_job = None
        self._set_status("Буфер обмена очищен")

    def _on_generator(self) -> None:
        dialog = GeneratorDialog(self)
        self.wait_window(dialog)

    def _on_stats(self) -> None:
        stats = self.manager.stats()
        lines = [
            f"Всего записей: {stats.total}",
            f"Слабых паролей: {stats.weak}",
            f"Повторяющихся: {stats.reused}",
            f"Короче 12 символов: {stats.short}",
            f"Средняя длина: {stats.average_length}",
        ]
        if stats.categories:
            lines.append("")
            lines.append("Категории:")
            lines.extend(f"  {name}: {count}" for name, count in stats.categories.items())
        messagebox.showinfo("Статистика хранилища", "\n".join(lines))

    def _on_export(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Экспорт записей",
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv"), ("JSON", "*.json")],
        )
        if not path:
            return
        with_passwords = messagebox.askyesno(
            "Экспорт",
            "Включить пароли в файл в открытом виде?\n"
            "Файл без паролей безопаснее: его можно использовать как отчёт.",
        )
        try:
            if path.lower().endswith(".json"):
                count = self.manager.export_json(path, with_passwords=with_passwords)
            else:
                count = self.manager.export_csv(path, with_passwords=with_passwords)
        except (PasswordManagerError, OSError) as error:
            messagebox.showerror("Ошибка экспорта", str(error))
            return
        self._set_status(f"Экспортировано записей: {count}")

    def _on_change_master(self) -> None:
        dialog = ChangeMasterDialog(self, self.manager)
        self.wait_window(dialog)


class EntryDialog(tk.Toplevel):
    """Диалог создания и редактирования записи."""

    def __init__(self, master: PasswordManagerApp, title: str, entry=None) -> None:
        super().__init__(master)
        self.title(title)
        self.resizable(False, False)
        self.result: dict | None = None
        self._master = master

        self._title_var = tk.StringVar(value=entry.title if entry else "")
        self._username_var = tk.StringVar(value=entry.username if entry else "")
        self._password_var = tk.StringVar(value=entry.password if entry else "")
        self._url_var = tk.StringVar(value=entry.url if entry else "")
        self._category_var = tk.StringVar(value=entry.category if entry else "Прочее")
        self._show_password = tk.BooleanVar(value=True)

        body = ttk.Frame(self, padding=14)
        body.pack(fill="both", expand=True)

        self._field(body, "Название", self._title_var)
        self._field(body, "Логин", self._username_var)

        ttk.Label(body, text="Пароль").pack(anchor="w")
        password_row = ttk.Frame(body)
        password_row.pack(fill="x", pady=(2, 6))
        password_entry = ttk.Entry(
            password_row, textvariable=self._password_var, font=("Consolas", 11)
        )
        password_entry.pack(side="left", fill="x", expand=True)
        password_entry.bind("<KeyRelease>", lambda _event: self._update_strength())
        ttk.Button(
            password_row, text="Сгенерировать", command=self._open_generator
        ).pack(side="left", padx=(6, 0))
        ttk.Checkbutton(
            body,
            text="Показать пароль",
            variable=self._show_password,
            command=lambda: password_entry.configure(
                show="" if self._show_password.get() else "•"
            ),
        ).pack(anchor="w")

        self._strength_label = ttk.Label(body, text="", style="Hint.TLabel")
        self._strength_label.pack(anchor="w", pady=(0, 6))

        self._field(body, "Адрес", self._url_var)

        ttk.Label(body, text="Категория").pack(anchor="w")
        ttk.Combobox(
            body,
            textvariable=self._category_var,
            values=list(DEFAULT_CATEGORIES),
            state="normal",
        ).pack(fill="x", pady=(2, 6))

        ttk.Label(body, text="Заметки").pack(anchor="w")
        self._notes = tk.Text(body, height=4, width=42, font=("Segoe UI", 10))
        self._notes.pack(fill="x", pady=(2, 10))
        if entry and entry.notes:
            self._notes.insert("1.0", entry.notes)

        buttons = ttk.Frame(body)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Сохранить", style="Accent.TButton",
                   command=self._save).pack(side="right")
        ttk.Button(buttons, text="Отмена", command=self.destroy).pack(
            side="right", padx=(0, 6)
        )

        self._update_strength()
        self.transient(master)
        self.grab_set()

    def _field(self, parent: ttk.Frame, label: str, variable: tk.StringVar) -> None:
        ttk.Label(parent, text=label).pack(anchor="w")
        ttk.Entry(parent, textvariable=variable, font=("Segoe UI", 11)).pack(
            fill="x", pady=(2, 6)
        )

    def _update_strength(self) -> None:
        password = self._password_var.get()
        if not password:
            self._strength_label.configure(text="Пароль не задан")
            return
        result = self._master.manager.check_strength(password)
        self._strength_label.configure(
            text=f"Стойкость: {result.label} ({result.entropy_bits} бит)"
        )

    def _open_generator(self) -> None:
        dialog = GeneratorDialog(self._master)
        self._master.wait_window(dialog)
        if dialog.result:
            self._password_var.set(dialog.result)
            self._update_strength()

    def _save(self) -> None:
        self.result = {
            "title": self._title_var.get(),
            "username": self._username_var.get(),
            "password": self._password_var.get(),
            "url": self._url_var.get(),
            "category": self._category_var.get(),
            "notes": self._notes.get("1.0", "end").strip(),
        }
        self.destroy()


class GeneratorDialog(tk.Toplevel):
    """Диалог генератора паролей."""

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master)
        self.title("Генератор паролей")
        self.resizable(False, False)
        self.result: str | None = None

        self._length = tk.IntVar(value=DEFAULT_LENGTH)
        self._lower = tk.BooleanVar(value=True)
        self._upper = tk.BooleanVar(value=True)
        self._digits = tk.BooleanVar(value=True)
        self._symbols = tk.BooleanVar(value=True)
        self._ambiguous = tk.BooleanVar(value=False)
        self._password = tk.StringVar()

        body = ttk.Frame(self, padding=14)
        body.pack(fill="both", expand=True)

        ttk.Label(body, text="Длина пароля").pack(anchor="w")
        ttk.Scale(
            body,
            from_=MIN_LENGTH,
            to=64,
            variable=self._length,
            command=lambda _value: self._generate(),
        ).pack(fill="x")
        self._length_label = ttk.Label(body, text="16", style="Hint.TLabel")
        self._length_label.pack(anchor="w")

        options = ttk.Frame(body)
        options.pack(fill="x", pady=8)
        for text, variable in (
            ("строчные", self._lower),
            ("прописные", self._upper),
            ("цифры", self._digits),
            ("символы", self._symbols),
        ):
            ttk.Checkbutton(
                options, text=text, variable=variable, command=self._generate
            ).pack(side="left", padx=2)
        ttk.Checkbutton(
            body,
            text="Исключить похожие символы (l, 1, O, 0)",
            variable=self._ambiguous,
            command=self._generate,
        ).pack(anchor="w")

        result_row = ttk.Frame(body)
        result_row.pack(fill="x", pady=10)
        ttk.Entry(
            result_row,
            textvariable=self._password,
            font=("Consolas", 12),
            state="readonly",
        ).pack(side="left", fill="x", expand=True)
        ttk.Button(result_row, text="Ещё", command=self._generate).pack(
            side="left", padx=(6, 0)
        )

        self._hint = ttk.Label(body, text="", style="Hint.TLabel")
        self._hint.pack(anchor="w")

        buttons = ttk.Frame(body)
        buttons.pack(fill="x", pady=(10, 0))
        ttk.Button(buttons, text="Вставить в запись", style="Accent.TButton",
                   command=self._accept).pack(side="right")
        ttk.Button(buttons, text="Копировать", command=self._copy).pack(
            side="right", padx=(0, 6)
        )

        self._generate()
        self.transient(master)
        self.grab_set()

    def _options(self) -> GeneratorOptions:
        return GeneratorOptions(
            length=int(round(self._length.get())),
            lower=self._lower.get(),
            upper=self._upper.get(),
            digits=self._digits.get(),
            symbols=self._symbols.get(),
            exclude_ambiguous=self._ambiguous.get(),
        )

    def _generate(self) -> None:
        options = self._options()
        self._length_label.configure(text=str(options.length))
        try:
            password = generate(options)
        except PasswordManagerError as error:
            self._password.set("")
            self._hint.configure(text=str(error))
            return
        self._password.set(password)
        strength = estimate_strength(password)
        self._hint.configure(
            text=f"Энтропия: ~{options.entropy_bits()} бит. Стойкость: {strength.label}"
        )

    def _copy(self) -> None:
        value = self._password.get()
        if not value:
            return
        self.clipboard_clear()
        self.clipboard_append(value)

    def _accept(self) -> None:
        self.result = self._password.get()
        self.destroy()


class ChangeMasterDialog(tk.Toplevel):
    """Диалог смены мастер-пароля."""

    def __init__(self, master: tk.Misc, manager: PasswordManager) -> None:
        super().__init__(master)
        self.title("Смена мастер-пароля")
        self.resizable(False, False)
        self._manager = manager
        self._current = tk.StringVar()
        self._new = tk.StringVar()
        self._repeat = tk.StringVar()

        body = ttk.Frame(self, padding=14)
        body.pack(fill="both", expand=True)
        for label, variable in (
            ("Текущий мастер-пароль", self._current),
            ("Новый мастер-пароль", self._new),
            ("Повтор нового пароля", self._repeat),
        ):
            ttk.Label(body, text=label).pack(anchor="w")
            ttk.Entry(body, textvariable=variable, show="•", width=36).pack(
                fill="x", pady=(2, 8)
            )
        ttk.Button(body, text="Сменить", style="Accent.TButton",
                   command=self._apply).pack(fill="x")
        self.transient(master)
        self.grab_set()

    def _apply(self) -> None:
        if self._new.get() != self._repeat.get():
            messagebox.showerror("Ошибка", "Новые пароли не совпадают", parent=self)
            return
        try:
            self._manager.change_master_password(self._current.get(), self._new.get())
        except PasswordManagerError as error:
            messagebox.showerror("Ошибка", str(error), parent=self)
            return
        messagebox.showinfo("Готово", "Мастер-пароль изменён", parent=self)
        self.destroy()


def run_gui(vault_path: str | None = None) -> None:
    """Запустить графический интерфейс."""
    app = PasswordManagerApp(vault_path)
    app.mainloop()


if __name__ == "__main__":
    run_gui()
