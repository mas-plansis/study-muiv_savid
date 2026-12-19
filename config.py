"""Задаём настройки приложения, файлов и графика."""

from pathlib import Path

# При запуске из dev используем ".", из родительской папки используем "dev".
try:
    BASE_DIRECTORY = Path(__file__).parent.relative_to(Path.cwd(), walk_up=True)
except ValueError:
    # В Windows для каталогов на разных дисках относительного пути нет.
    BASE_DIRECTORY = Path(__file__).parent

# Приложение
APPLICATION_NAME = "САВИД"
APPLICATION_FULL_NAME = "Система анализа и визуализации данных"
ASSETS_DIRECTORY = BASE_DIRECTORY / "assets"
LOGO_FILE = ASSETS_DIRECTORY / "savid.svg"
ICON_DIRECTORY = ASSETS_DIRECTORY / "icons"

# Исходные данные
DATA_FILE = BASE_DIRECTORY / "dataset.csv"
DATA_ENCODING = "utf-8-sig"

# Результаты работы
OUTPUT_DIRECTORY = BASE_DIRECTORY / "output"
REPORT_FILE = OUTPUT_DIRECTORY / "report.txt"
REPORT_ENCODING = "utf-8"

# Точечный график
SCATTER_MARKER = "*"
GRAPH_DIRECTORY = OUTPUT_DIRECTORY
GRAPH_FILENAME = "graph%H_%M_%S.png"

# Цветовые схемы задания 3. Букве М соответствует YlOrRd.
DEFAULT_PALETTE = "YlOrRd"
PALETTES = (
    "viridis",
    "plasma",
    "inferno",
    "magma",
    "cividis",
    "Greys",
    "Purples",
    "Blues",
    "Greens",
    "Oranges",
    "Reds",
    "YlOrBr",
    "YlOrRd",
    "OrRd",
    "PuRd",
    "RdPu",
    "BuPu",
    "GnBu",
    "PuBu",
    "YlGnBu",
    "PuBuGn",
    "BuGn",
    "YlGn",
    "binary",
    "gist_yarg",
    "spring",
    "summer",
    "autumn",
    "winter",
)

# Рисование. По индивидуальному заданию отменяем только последний штрих.
PENCIL_COLOR = "#17000D"
PENCIL_MIN_THICKNESS = 1
PENCIL_THICKNESS = 8
PENCIL_MAX_THICKNESS = 16
PENCIL_THICKNESS_STEP = 1
UNDO_LIMIT = 1
