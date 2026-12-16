"""Задаём пути и кодировки исходного файла и отчёта."""

from pathlib import Path

BASE_DIRECTORY = Path(__file__).resolve().parent

# Исходные данные
DATA_FILE = BASE_DIRECTORY / "dataset.csv"
DATA_ENCODING = "utf-8-sig"

# Статистический отчёт
REPORT_FILE = BASE_DIRECTORY / "report.txt"
REPORT_ENCODING = "utf-8"
