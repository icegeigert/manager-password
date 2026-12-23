"""Генерация презентации для защиты практики в формате PPTX.

Скрипт создаёт 7 слайдов: титульный, проблема и цель, планирование,
архитектура, демонстрация, тестирование и безопасность, итоги.
Запуск:
    python scripts/make_presentation.py
Результат:
    docs/presentation/prezentaciya.pptx
"""

from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Pt

OUTPUT = Path(__file__).resolve().parents[1] / "docs" / "presentation" / "prezentaciya.pptx"

DARK = RGBColor(0x1F, 0x2A, 0x44)
ACCENT = RGBColor(0x2E, 0x86, 0xDE)
LIGHT = RGBColor(0xF5, 0xF7, 0xFA)
GREY = RGBColor(0x5D, 0x6D, 0x7E)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

FONT = "Calibri"
SLIDE_WIDTH = Emu(12192000)   # 16:9, 33.87 см
SLIDE_HEIGHT = Emu(6858000)   # 19.05 см


def _rect(slide, left, top, width, height, color):
    from pptx.enum.shapes import MSO_SHAPE

    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    shape.shadow.inherit = False
    return shape


def _textbox(slide, left, top, width, height, text, size=18, color=DARK,
             bold=False, align=PP_ALIGN.LEFT):
    box = slide.shapes.add_textbox(left, top, width, height)
    frame = box.text_frame
    frame.word_wrap = True
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    run = paragraph.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = FONT
    return box


def _bullets(slide, left, top, width, height, items, size=18, color=DARK, spacing=10):
    box = slide.shapes.add_textbox(left, top, width, height)
    frame = box.text_frame
    frame.word_wrap = True
    for index, item in enumerate(items):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.space_after = Pt(spacing)
        run = paragraph.add_run()
        run.text = f"•  {item}"
        run.font.size = Pt(size)
        run.font.color.rgb = color
        run.font.name = FONT
    return box


def _slide(prs, title, number):
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # пустой макет
    _rect(slide, 0, 0, SLIDE_WIDTH, Emu(1100000), DARK)
    _rect(slide, 0, Emu(1100000), SLIDE_WIDTH, Emu(60000), ACCENT)
    _textbox(slide, Emu(600000), Emu(300000), Emu(10500000), Emu(600000),
             title, size=30, color=WHITE, bold=True)
    _textbox(slide, Emu(11200000), Emu(6300000), Emu(800000), Emu(400000),
             str(number), size=12, color=GREY, align=PP_ALIGN.RIGHT)
    _textbox(slide, Emu(600000), Emu(6300000), Emu(8000000), Emu(400000),
             "Менеджер паролей · учебная практика ПМ.01", size=10, color=GREY)
    return slide


def build() -> Path:
    prs = Presentation()
    prs.slide_width = SLIDE_WIDTH
    prs.slide_height = SLIDE_HEIGHT

    # Слайд 1. Титульный
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _rect(slide, 0, 0, SLIDE_WIDTH, SLIDE_HEIGHT, DARK)
    _rect(slide, Emu(600000), Emu(2600000), Emu(1400000), Emu(70000), ACCENT)
    _textbox(slide, Emu(600000), Emu(1400000), Emu(11000000), Emu(1000000),
             "МЕНЕДЖЕР ПАРОЛЕЙ", size=54, color=WHITE, bold=True)
    _textbox(slide, Emu(600000), Emu(2900000), Emu(10000000), Emu(900000),
             "Локальное зашифрованное хранилище учётных данных\n"
             "с генератором паролей и поиском",
             size=22, color=RGBColor(0xC8, 0xD6, 0xE5))
    _textbox(slide, Emu(600000), Emu(4300000), Emu(10000000), Emu(1200000),
             "Учебная практика по ПМ.01 «Разработка модулей программного обеспечения\n"
             "для компьютерных систем» · тема № 9",
             size=16, color=RGBColor(0x9F, 0xB3, 0xC8))
    _textbox(slide, Emu(600000), Emu(5700000), Emu(10000000), Emu(600000),
             "Выполнили: Живонидко В. Д., Кошелев Д. П., Рассолов Д. С., Шаварин В. А.,\n"
             "группа Ф3.405с9-1     Руководитель: Кураев М. И.",
             size=14, color=WHITE)

    # Слайд 2. Проблема и цель
    slide = _slide(prs, "Проблема и цель", 2)
    _bullets(slide, Emu(600000), Emu(1500000), Emu(6200000), Emu(4300000), [
        "Повторное использование паролей: утечка на одном сервисе открывает остальные",
        "Цель: локальное приложение с шифрованием и генератором стойких паролей",
        "Границы: без сети и облака, один пользователь на файл",
        "Обязательные элементы темы: локальное хранение, генератор, шифрование и маскирование, поиск",
    ], size=19)
    _rect(slide, Emu(7200000), Emu(1500000), Emu(4300000), Emu(4100000), LIGHT)
    _textbox(slide, Emu(7500000), Emu(1650000), Emu(3800000), Emu(400000),
             "Ключевые цифры", size=18, color=ACCENT, bold=True)
    _bullets(slide, Emu(7500000), Emu(2150000), Emu(3800000), Emu(3300000), [
        "13 модулей, около 2 900 строк",
        "132 автотеста",
        "300 000 итераций PBKDF2",
        "Поиск по 1000 записей: 10 мс",
        "21 документ по практике",
    ], size=17, spacing=12)

    # Слайд 3. Планирование
    slide = _slide(prs, "Планирование и управление проектом", 3)
    _bullets(slide, Emu(600000), Emu(1500000), Emu(6200000), Emu(4300000), [
        "WBS: 6 этапов, 17 пакетов работ, 34 задачи, оценка 42 академических часа",
        "Календарный план на 8 дней, критический путь от анализа ТЗ до защиты",
        "Реестр рисков: 8 рисков, ключевые – утрата мастер-пароля и отсутствие Android SDK",
        "Git: коммиты «Day N», теги day1 … day8, релиз v1.0.0",
    ], size=19)
    _rect(slide, Emu(7200000), Emu(1500000), Emu(4300000), Emu(4100000), LIGHT)
    _textbox(slide, Emu(7500000), Emu(1650000), Emu(3800000), Emu(400000),
             "Дни практики", size=18, color=ACCENT, bold=True)
    days = [
        ("1–2", "ТЗ, WBS, план, Git"),
        ("3", "Ядро и криптография"),
        ("4–5", "SQLite, CLI, замеры"),
        ("6", "GUI и мобильный прототип"),
        ("7", "Тесты и баг-репорты"),
        ("8", "Документация и защита"),
    ]
    for index, (day, work) in enumerate(days):
        top = Emu(2150000 + index * 540000)
        _textbox(slide, Emu(7500000), top, Emu(700000), Emu(400000), day,
                 size=15, color=ACCENT, bold=True)
        _textbox(slide, Emu(8300000), top, Emu(3100000), Emu(400000), work,
                 size=14, color=DARK)

    # Слайд 4. Архитектура
    slide = _slide(prs, "Архитектура и технологии", 4)
    _bullets(slide, Emu(600000), Emu(1500000), Emu(6200000), Emu(4300000), [
        "Python 3.10+, SQLite, cryptography, tkinter, Kivy, pytest",
        "Пять слоёв: интерфейсы, сервис, домен, криптография, хранение",
        "Интерфейсы не обращаются к базе напрямую: только через PasswordManager",
        "SOLID и DRY: валидация, шифрование и исключения вынесены в отдельные модули",
    ], size=19)
    layers = [
        ("Интерфейсы", "cli.py · gui.py · mobile/main.py", ACCENT),
        ("Сервис", "service.py – сценарии, поиск, статистика, CSV", RGBColor(0x3A, 0x9B, 0xD9)),
        ("Домен", "models · validators · generator · strength", RGBColor(0x54, 0xB0, 0xE0)),
        ("Криптография", "crypto.py – PBKDF2, Fernet, верификатор", RGBColor(0x7F, 0xC8, 0xE8)),
        ("Хранение", "storage.py – SQLite и шифрование полей", RGBColor(0xA9, 0xDC, 0xF0)),
    ]
    for index, (name, detail, color) in enumerate(layers):
        top = Emu(1550000 + index * 850000)
        _rect(slide, Emu(7200000), top, Emu(4300000), Emu(760000), color)
        _textbox(slide, Emu(7350000), Emu(top + 80000), Emu(4000000), Emu(350000),
                 name, size=15, color=WHITE, bold=True)
        _textbox(slide, Emu(7350000), Emu(top + 400000), Emu(4000000), Emu(300000),
                 detail, size=11, color=WHITE)

    # Слайд 5. Демонстрация
    slide = _slide(prs, "Демонстрация работы", 5)
    _rect(slide, Emu(600000), Emu(1450000), Emu(10900000), Emu(2550000), DARK)
    code = (
        "$ python run.py init\n"
        "Хранилище создано: /home/user/.password_manager/vault.db\n\n"
        "$ python run.py add -t GitHub -u dev -g --length 18\n"
        "Сгенерированный пароль: vK7!mQ2xLp9#rT4nWz\n"
        "Добавлена запись #1: GitHub\n\n"
        "$ python run.py list\n"
        "ID  Название  Логин  Категория  Пароль            Адрес\n"
        "1   GitHub    dev    Прочее     ••••••••••••••••  https://github.com\n"
        "$ python run.py stats\n"
        "Всего записей: 1   Слабых паролей: 0   Повторяющихся: 0"
    )
    box = slide.shapes.add_textbox(Emu(700000), Emu(1550000), Emu(10700000), Emu(2200000))
    frame = box.text_frame
    frame.word_wrap = True
    for index, line in enumerate(code.split("\n")):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        run = paragraph.add_run()
        run.text = line
        run.font.size = Pt(11)
        run.font.name = "Consolas"
        run.font.color.rgb = RGBColor(0xD6, 0xE4, 0xF0)
    _bullets(slide, Emu(600000), Emu(4150000), Emu(5200000), Emu(2000000), [
        "Пароль в списке замаскирован, показ только с --reveal",
        "Генератор, поиск, категории, статистика слабых паролей",
    ], size=17)
    _bullets(slide, Emu(6300000), Emu(4150000), Emu(5300000), Emu(2000000), [
        "Графический интерфейс: поиск, запись, генератор, экспорт",
        "Копирование пароля с очисткой буфера через 30 секунд",
    ], size=17)

    # Слайд 6. Тестирование и безопасность
    slide = _slide(prs, "Тестирование и безопасность", 6)
    _bullets(slide, Emu(600000), Emu(1500000), Emu(5900000), Emu(4300000), [
        "132 автотеста: 131 пройден, 1 пропущен без дисплея",
        "50 функциональных тест-кейсов, все пройдены",
        "8 дефектов найдено и исправлено, открытых нет",
        "Замеры: вывод ключа 53,6 мс, поиск по 1000 записей 7,5–8,0 мс",
    ], size=19)
    _rect(slide, Emu(6900000), Emu(1500000), Emu(4600000), Emu(4100000), LIGHT)
    _textbox(slide, Emu(7200000), Emu(1650000), Emu(4000000), Emu(400000),
             "Защита данных", size=18, color=ACCENT, bold=True)
    _bullets(slide, Emu(7200000), Emu(2150000), Emu(4100000), Emu(3300000), [
        "PBKDF2-HMAC-SHA256, 300 000 итераций, соль 16 байт",
        "Fernet: AES-128-CBC и HMAC-SHA256",
        "Проверка пароля через зашифрованный верификатор",
        "Пароль не найден в файле базы: подтверждено тестом",
        "Права файла 0600, сетевых обращений нет",
    ], size=16, spacing=12)

    # Слайд 7. Итоги
    slide = _slide(prs, "Итоги и направления развития", 7)
    _bullets(slide, Emu(600000), Emu(1500000), Emu(5900000), Emu(4300000), [
        "Выполнены обязательные элементы темы и 15 требований из 16 полностью",
        "Работают CLI, GUI и мобильный прототип на общем ядре",
        "Подготовлены ТЗ, WBS, план, архитектура, руководства, отчёт, презентация",
        "Ограничение: запуск APK на Android не выполнялся, нужен Android SDK",
    ], size=19)
    _rect(slide, Emu(6900000), Emu(1500000), Emu(4600000), Emu(4100000), DARK)
    _textbox(slide, Emu(7200000), Emu(1650000), Emu(4000000), Emu(400000),
             "Развитие", size=18, color=RGBColor(0x7F, 0xC8, 0xE8), bold=True)
    _bullets(slide, Emu(7200000), Emu(2150000), Emu(4100000), Emu(3300000), [
        "Сборка и проверка APK на устройстве",
        "Пакетная вставка при импорте",
        "Автотесты графического интерфейса",
        "Импорт из других менеджеров паролей",
    ], size=16, color=WHITE, spacing=12)
    _textbox(slide, Emu(600000), Emu(5600000), Emu(10900000), Emu(600000),
             "Спасибо за внимание! Готов ответить на вопросы.",
             size=20, color=ACCENT, bold=True)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUTPUT)
    return OUTPUT


if __name__ == "__main__":
    path = build()
    print(f"Презентация сохранена: {path}")
    print(f"Размер: {path.stat().st_size / 1024:.1f} КБ")
