"""Мобильный прототип менеджера паролей на Kivy.

Экраны повторяют сценарии настольной версии и используют то же ядро
(password_manager.service), поэтому бизнес-логика и шифрование не
дублируются. Запуск на компьютере:

    pip install -r requirements-mobile.txt
    python src/mobile/main.py

Сборка APK для Android выполняется через buildozer, см. docs/day6.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kivy.app import App  # noqa: E402
from kivy.clock import Clock  # noqa: E402
from kivy.core.clipboard import Clipboard  # noqa: E402
from kivy.metrics import dp, sp  # noqa: E402
from kivy.uix.boxlayout import BoxLayout  # noqa: E402
from kivy.uix.button import Button  # noqa: E402
from kivy.uix.checkbox import CheckBox  # noqa: E402
from kivy.uix.gridlayout import GridLayout  # noqa: E402
from kivy.uix.label import Label  # noqa: E402
from kivy.uix.popup import Popup  # noqa: E402
from kivy.uix.scrollview import ScrollView  # noqa: E402
from kivy.uix.screenmanager import Screen, ScreenManager, SlideTransition  # noqa: E402
from kivy.uix.slider import Slider  # noqa: E402
from kivy.uix.textinput import TextInput  # noqa: E402

from password_manager.errors import PasswordManagerError  # noqa: E402
from password_manager.generator import (  # noqa: E402
    DEFAULT_LENGTH,
    MIN_LENGTH,
    GeneratorOptions,
    generate,
)
from password_manager.service import PasswordManager  # noqa: E402
from password_manager.strength import estimate_strength  # noqa: E402


def _button(text: str, height: int = 48) -> Button:
    return Button(text=text, size_hint_y=None, height=dp(height), font_size=sp(15))


def _input(hint: str, password: bool = False) -> TextInput:
    return TextInput(
        hint_text=hint,
        text="",
        password=password,
        multiline=False,
        size_hint_y=None,
        height=dp(46),
        font_size=sp(16),
    )


class UnlockScreen(Screen):
    """Экран входа: открытие или создание хранилища."""

    def __init__(self, app: "PasswordManagerMobileApp", **kwargs: object) -> None:
        super().__init__(name="unlock", **kwargs)
        self.app = app
        layout = BoxLayout(orientation="vertical", padding=dp(18), spacing=dp(10))
        layout.add_widget(
            Label(
                text="Менеджер паролей",
                font_size=sp(24),
                bold=True,
                size_hint_y=None,
                height=dp(56),
            )
        )
        self.hint = Label(
            text="",
            font_size=sp(11),
            color=(0.5, 0.5, 0.5, 1),
            size_hint_y=None,
            height=dp(40),
            text_size=(dp(320), None),
            halign="center",
        )
        layout.add_widget(self.hint)
        self.master = _input("Мастер-пароль", password=True)
        layout.add_widget(self.master)
        self.repeat = _input("Повтор пароля (новое хранилище)", password=True)
        layout.add_widget(self.repeat)
        enter = _button("Войти", 52)
        enter.bind(on_release=lambda *_: self.submit())
        layout.add_widget(enter)
        self.reset_button = _button("Создать новое хранилище", 44)
        layout.add_widget(self.reset_button)
        self.reset_button.bind(on_release=lambda *_: self.create())
        layout.add_widget(Label(text="", size_hint_y=1))
        self.add_widget(layout)

    def on_pre_enter(self, *args: object) -> None:
        exists = self.app.service.is_initialized()
        self.hint.text = (
            f"Хранилище: {self.app.service.vault_path}"
            if exists
            else "Хранилище ещё не создано: задайте мастер-пароль и нажмите «Создать»"
        )

    def submit(self) -> None:
        password = self.master.text.strip()
        if not password:
            self.app.toast("Введите мастер-пароль")
            return
        try:
            self.app.service.unlock(password)
        except PasswordManagerError as error:
            self.app.toast(str(error))
            return
        self.master.text = ""
        self.repeat.text = ""
        self.app.show_vault()

    def create(self) -> None:
        password = self.master.text.strip()
        if password != self.repeat.text.strip():
            self.app.toast("Введённые пароли не совпадают")
            return
        try:
            if self.app.service.is_initialized():
                raise PasswordManagerError("Хранилище уже создано, введите пароль для входа")
            self.app.service.create_vault(password)
            self.app.service.unlock(password)
        except PasswordManagerError as error:
            self.app.toast(str(error))
            return
        self.master.text = ""
        self.repeat.text = ""
        self.app.show_vault()


class VaultScreen(Screen):
    """Список записей с поиском."""

    def __init__(self, app: "PasswordManagerMobileApp", **kwargs: object) -> None:
        super().__init__(name="vault", **kwargs)
        self.app = app
        layout = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))

        self.search = _input("Поиск")
        self.search.bind(text=lambda *_: self.refresh())
        layout.add_widget(self.search)

        self.scroll = ScrollView()
        self.list_layout = GridLayout(cols=1, spacing=dp(6), size_hint_y=None)
        self.list_layout.bind(minimum_height=self.list_layout.setter("height"))
        self.scroll.add_widget(self.list_layout)
        layout.add_widget(self.scroll)

        actions = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(6))
        add = _button("+ Запись")
        add.bind(on_release=lambda *_: self.app.open_entry(None))
        actions.add_widget(add)
        gen = _button("Генератор")
        gen.bind(on_release=lambda *_: self.app.open_generator())
        actions.add_widget(gen)
        lock = _button("Выход")
        lock.bind(on_release=lambda *_: self.app.lock())
        actions.add_widget(lock)
        layout.add_widget(actions)

        self.stats_label = Label(
            text="", size_hint_y=None, height=dp(24), font_size=sp(11)
        )
        layout.add_widget(self.stats_label)
        self.add_widget(layout)

    def refresh(self) -> None:
        self.list_layout.clear_widgets()
        try:
            entries = self.app.service.list_entries(self.search.text)
        except PasswordManagerError as error:
            self.stats_label.text = str(error)
            return
        for entry in entries:
            button = Button(
                text=f"{entry.title}\n[color=808080]{entry.username} · {entry.category}[/color]",
                markup=True,
                size_hint_y=None,
                height=dp(58),
                halign="left",
                font_size=sp(14),
            )
            button.bind(on_release=lambda _btn, item=entry: self.app.open_entry(item.id))
            self.list_layout.add_widget(button)
        self.stats_label.text = f"Записей: {len(entries)}"
        if not entries:
            self.list_layout.add_widget(
                Label(
                    text="Записей нет. Добавьте первую.",
                    size_hint_y=None,
                    height=dp(40),
                    color=(0.5, 0.5, 0.5, 1),
                )
            )


class EntryScreen(Screen):
    """Карточка записи: создание, правка, копирование пароля."""

    def __init__(self, app: "PasswordManagerMobileApp", **kwargs: object) -> None:
        super().__init__(name="entry", **kwargs)
        self.app = app
        self.entry_id: int | None = None

        layout = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(6))
        layout.add_widget(
            Label(text="Запись", font_size=sp(20), bold=True, size_hint_y=None, height=dp(40))
        )
        self.title_input = _input("Название")
        self.username_input = _input("Логин")
        self.password_input = _input("Пароль", password=False)
        self.url_input = _input("Адрес")
        self.category_input = _input("Категория")
        for widget in (
            self.title_input,
            self.username_input,
            self.password_input,
            self.url_input,
            self.category_input,
        ):
            layout.add_widget(widget)

        self.strength_label = Label(
            text="", size_hint_y=None, height=dp(22), font_size=sp(11)
        )
        layout.add_widget(self.strength_label)
        self.password_input.bind(text=lambda *_: self.update_strength())

        row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
        gen = _button("Генератор")
        gen.bind(on_release=lambda *_: self.fill_generated())
        row.add_widget(gen)
        copy = _button("Копировать")
        copy.bind(on_release=lambda *_: self.copy_password())
        row.add_widget(copy)
        layout.add_widget(row)

        row2 = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(6))
        save = _button("Сохранить", 50)
        save.bind(on_release=lambda *_: self.save())
        row2.add_widget(save)
        delete = _button("Удалить", 50)
        delete.bind(on_release=lambda *_: self.delete())
        row2.add_widget(delete)
        layout.add_widget(row2)

        back = _button("Назад", 40)
        back.bind(on_release=lambda *_: self.app.show_vault())
        layout.add_widget(back)
        self.add_widget(layout)

    def load(self, entry_id: int | None) -> None:
        self.entry_id = entry_id
        self.strength_label.text = ""
        if entry_id is None:
            self.title_input.text = ""
            self.username_input.text = ""
            self.password_input.text = ""
            self.url_input.text = ""
            self.category_input.text = "Прочее"
            return
        entry = self.app.service.get_entry(entry_id)
        self.title_input.text = entry.title
        self.username_input.text = entry.username
        self.password_input.text = entry.password
        self.url_input.text = entry.url
        self.category_input.text = entry.category
        self.update_strength()

    def update_strength(self) -> None:
        password = self.password_input.text
        if not password:
            self.strength_label.text = ""
            return
        result = estimate_strength(password)
        self.strength_label.text = f"Стойкость: {result.label} ({result.entropy_bits} бит)"

    def fill_generated(self) -> None:
        self.password_input.text = generate(GeneratorOptions(length=16))
        self.update_strength()

    def copy_password(self) -> None:
        Clipboard.copy(self.password_input.text)
        self.app.toast("Пароль скопирован")

    def save(self) -> None:
        payload = {
            "title": self.title_input.text,
            "username": self.username_input.text,
            "password": self.password_input.text,
            "url": self.url_input.text,
            "category": self.category_input.text or "Прочее",
            "notes": "",
        }
        try:
            if self.entry_id is None:
                self.app.service.add_entry(**payload)
            else:
                self.app.service.update_entry(self.entry_id, **payload)
        except PasswordManagerError as error:
            self.app.toast(str(error))
            return
        self.app.toast("Сохранено")
        self.app.show_vault()

    def delete(self) -> None:
        if self.entry_id is None:
            self.app.show_vault()
            return
        try:
            self.app.service.delete_entry(self.entry_id)
        except PasswordManagerError as error:
            self.app.toast(str(error))
            return
        self.app.toast("Запись удалена")
        self.app.show_vault()


class GeneratorScreen(Screen):
    """Экран генератора паролей."""

    def __init__(self, app: "PasswordManagerMobileApp", **kwargs: object) -> None:
        super().__init__(name="generator", **kwargs)
        self.app = app
        layout = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(8))
        layout.add_widget(
            Label(
                text="Генератор паролей",
                font_size=sp(20),
                bold=True,
                size_hint_y=None,
                height=dp(44),
            )
        )
        self.length_label = Label(
            text=f"Длина: {DEFAULT_LENGTH}",
            size_hint_y=None,
            height=dp(24),
        )
        layout.add_widget(self.length_label)
        self.slider = Slider(
            min=MIN_LENGTH, max=64, value=DEFAULT_LENGTH, size_hint_y=None, height=dp(40)
        )
        self.slider.bind(value=self.update_length)
        layout.add_widget(self.slider)

        self.flags = {}
        for name, label in (
            ("lower", "строчные"),
            ("upper", "прописные"),
            ("digits", "цифры"),
            ("symbols", "символы"),
        ):
            row = BoxLayout(size_hint_y=None, height=dp(34))
            row.add_widget(Label(text=label, halign="left"))
            checkbox = CheckBox(active=True, size_hint_x=None, width=dp(44))
            checkbox.bind(active=self.regenerate)
            row.add_widget(checkbox)
            self.flags[name] = checkbox
            layout.add_widget(row)

        self.output = TextInput(
            text="", readonly=True, size_hint_y=None, height=dp(46), font_size=sp(17)
        )
        layout.add_widget(self.output)
        self.hint = Label(text="", size_hint_y=None, height=dp(22), font_size=sp(11))
        layout.add_widget(self.hint)

        regenerate = _button("Ещё вариант", 46)
        regenerate.bind(on_release=self.regenerate)
        layout.add_widget(regenerate)
        copy = _button("Копировать", 46)
        copy.bind(on_release=lambda *_: Clipboard.copy(self.output.text))
        layout.add_widget(copy)
        back = _button("Назад", 40)
        back.bind(on_release=lambda *_: self.app.show_vault())
        layout.add_widget(back)
        self.add_widget(layout)

    def update_length(self, _slider: Slider, value: float) -> None:
        self.length_label.text = f"Длина: {int(value)}"

    def regenerate(self, *args: object) -> None:
        options = GeneratorOptions(
            length=int(self.slider.value),
            lower=self.flags["lower"].active,
            upper=self.flags["upper"].active,
            digits=self.flags["digits"].active,
            symbols=self.flags["symbols"].active,
        )
        try:
            password = generate(options)
        except PasswordManagerError as error:
            self.output.text = ""
            self.hint.text = str(error)
            return
        self.output.text = password
        self.hint.text = f"Энтропия: ~{options.entropy_bits()} бит"


class PasswordManagerMobileApp(App):
    """Мобильное приложение."""

    title = "Менеджер паролей"

    def build(self) -> ScreenManager:
        self.service = PasswordManager()
        self.screens = ScreenManager(transition=SlideTransition())
        self.unlock_screen = UnlockScreen(self)
        self.vault_screen = VaultScreen(self)
        self.entry_screen = EntryScreen(self)
        self.generator_screen = GeneratorScreen(self)
        for screen in (
            self.unlock_screen,
            self.vault_screen,
            self.entry_screen,
            self.generator_screen,
        ):
            self.screens.add_widget(screen)
        return self.screens

    # ------------------------------------------------------------------
    # навигация
    # ------------------------------------------------------------------
    def show_vault(self) -> None:
        self.vault_screen.refresh()
        self.screens.current = "vault"

    def open_entry(self, entry_id: int | None) -> None:
        try:
            self.entry_screen.load(entry_id)
        except PasswordManagerError as error:
            self.toast(str(error))
            return
        self.screens.current = "entry"

    def open_generator(self) -> None:
        self.generator_screen.regenerate()
        self.screens.current = "generator"

    def lock(self) -> None:
        self.service.close()
        self.screens.current = "unlock"

    def toast(self, message: str) -> None:
        """Короткое сообщение поверх экрана вместо сообщений об ошибках."""
        popup = Popup(
            title="Сообщение",
            content=Label(text=str(message), text_size=(dp(260), None), halign="center"),
            size_hint=(0.8, 0.35),
        )
        popup.open()
        Clock.schedule_once(lambda _dt: popup.dismiss(), 1.8)


if __name__ == "__main__":
    PasswordManagerMobileApp().run()
