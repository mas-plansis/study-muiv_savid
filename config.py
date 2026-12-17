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

# Статистический отчёт
REPORT_FILE = BASE_DIRECTORY / "report.txt"
REPORT_ENCODING = "utf-8"

# Точечный график
SCATTER_MARKER = "*"
GRAPH_DIRECTORY = BASE_DIRECTORY
GRAPH_FILENAME = "graph%H_%M_%S.png"
