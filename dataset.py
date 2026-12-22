"""Загружаем таблицу заказов и формируем статистический отчёт САВИД."""

import csv
from io import StringIO
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas

import config
import schema


class DatasetError(ValueError):
    """Сообщение о структуре или содержимом таблицы для пользователя."""


def describe_load_error(error: Exception) -> str:
    """Объясняем ошибку загрузки без вывода содержимого строк."""
    match error:
        case DatasetError():
            return str(error)
        case FileNotFoundError():
            return "Файл не найден. Поместите dataset.csv в папку с программой."
        case PermissionError():
            return "Нет доступа к файлу. Проверьте права на чтение."
        case IsADirectoryError():
            return "Вместо файла указана папка. Проверьте путь к dataset.csv."
        case UnicodeError():
            return "Неверная кодировка. Сохраните файл в кодировке UTF-8."
        case OSError():
            return "Не удалось прочитать файл. Проверьте его доступность."
        case _:
            return "Неверный формат CSV. Проверьте разделители и кавычки в файле."


def _convert_column(column: pandas.Series) -> pandas.Series | None:
    """Преобразуем числа и даты, остальные поля пропускаем."""
    if column.name in schema.NUMERIC_COLUMNS:
        numeric_values = pandas.to_numeric(column, errors="coerce")
        return numeric_values.mask(numeric_values.isin([float("inf"), float("-inf")]))
    if column.name in schema.DATE_COLUMNS:
        # Парсер дат принимает и однозначные день и месяц. Сверяем запись с форматом CSV.
        dates = pandas.to_datetime(column, format=schema.DATE_FORMAT, errors="coerce")
        return dates.where(column.eq(dates.dt.strftime(schema.DATE_FORMAT)))
    return None


def _validate_header(csv_header: list[str]) -> bool:
    """Проверяем названия признаков и определяем наличие столбца индекса."""
    if not csv_header:
        raise DatasetError("Отсутствует строка заголовков")
    if len(csv_header) == 1 and any(symbol in csv_header[0] for symbol in (";", "\t")):
        raise DatasetError("Ожидается CSV с запятой между полями")

    has_index = csv_header[0] == ""
    feature_names = csv_header
    if has_index:
        feature_names = csv_header[1:]

    if not feature_names or any(not feature_name.strip() for feature_name in feature_names):
        raise DatasetError("Пустые названия признаков")
    if any(feature_name != feature_name.strip() for feature_name in feature_names):
        raise DatasetError("Пробелы по краям названия признака")
    if len(set(feature_names)) != len(feature_names):
        raise DatasetError("Повторяющиеся названия признаков")
    missing_columns = schema.REQUIRED_COLUMNS.difference(feature_names)
    if missing_columns:
        labels = [f"«{schema.COLUMN_LABELS.get(name, name)}»" for name in sorted(missing_columns)]
        raise DatasetError("Не хватает обязательных столбцов: " + ", ".join(labels) + ".")
    return has_index


def _inspect_csv(path: Path) -> tuple[bool, list[int]]:
    """Проверяем ширину записей и запоминаем начальную строку каждой записи."""
    with path.open(encoding=config.DATA_ENCODING, newline="") as csv_file:
        csv_reader = csv.reader(csv_file, strict=True)
        csv_header = next(csv_reader, [])
        if any("\x00" in name for name in csv_header):
            raise DatasetError("Недопустимый нулевой символ в заголовке CSV")
        has_index = _validate_header(csv_header)
        record_start_lines = []
        start_line = csv_reader.line_num + 1
        for csv_row in csv_reader:
            if len(csv_row) != len(csv_header):
                raise DatasetError(f"Строка {start_line}: неверное число полей")
            if any("\x00" in value for value in csv_row):
                raise DatasetError(f"Строка {start_line}: недопустимый нулевой символ")
            record_start_lines.append(start_line)
            start_line = csv_reader.line_num + 1
    return has_index, record_start_lines


def load_dataset(path: Path = config.DATA_FILE) -> pandas.DataFrame:
    """Проверяем структуру CSV, загружаем таблицу и преобразуем числа и даты."""
    has_index, record_start_lines = _inspect_csv(path)
    index_column = False
    if has_index:
        index_column = 0

    # Сохраняем исходную запись значений до проверки чисел и дат.
    table = pandas.read_csv(
        path,
        encoding=config.DATA_ENCODING,
        index_col=index_column,
        dtype=dict.fromkeys(schema.REQUIRED_COLUMNS, str),
        keep_default_na=False,
        na_values=[""],
        skip_blank_lines=False,
    )
    if table.empty:
        raise DatasetError("В таблице нет записей")
    if has_index and (table.index.hasnans or not table.index.is_unique):
        raise DatasetError("Индекс содержит пропуски или повторяющиеся значения")
    table.attrs["has_index"] = has_index

    for column_index in range(len(table.columns)):
        column_name = table.columns[column_index]
        converted_values = _convert_column(table[column_name])
        if converted_values is None:
            continue

        invalid_value_mask = table[column_name].notna() & converted_values.isna()
        if invalid_value_mask.any():
            csv_row_number = record_start_lines[invalid_value_mask.argmax()]
            label = schema.COLUMN_LABELS.get(column_name, column_name)
            expected = (
                "дата в формате ГГГГ-ММ-ДД" if column_name in schema.DATE_COLUMNS else "число"
            )
            raise DatasetError(
                f"Строка {csv_row_number}. В столбце «{label}» ожидается {expected}."
            )
        table[column_name] = converted_values
    return table


def classify_columns(table: pandas.DataFrame) -> tuple[list[str], list[str]]:
    """Разделяем признаки на числовые и категориальные в порядке столбцов CSV."""
    numeric_columns, categorical_columns = [], []
    for column_index in range(len(table.columns)):
        column_name = table.columns[column_index]
        is_numeric = pandas.api.types.is_numeric_dtype(table[column_name])
        if column_name in schema.CATEGORICAL_COLUMNS or not is_numeric:
            categorical_columns.append(column_name)
            continue
        numeric_columns.append(column_name)
    return numeric_columns, categorical_columns


def _format_statistic(statistic: float) -> str:
    """Выводим два знака после запятой или отмечаем отсутствие данных."""
    if pandas.isna(statistic):
        return "нет данных"
    return f"{statistic:.2f}"


def build_report(table: pandas.DataFrame) -> str:
    """Формируем текст отчёта о структуре таблицы, пропусках и статистике."""
    numeric_columns, categorical_columns = classify_columns(table)
    row_count, column_count = table.shape
    has_index = table.attrs.get("has_index", False)
    report_buffer = StringIO()
    print(f"Размер CSV: {(row_count, column_count + int(has_index))}", file=report_buffer)
    print(f"Таблица признаков: {table.shape}", file=report_buffer)
    if has_index:
        missing_index_count = table.index.isna().sum()
        print(
            f"Индекс строки: {table.index.dtype}, пропусков: {missing_index_count}",
            file=report_buffer,
        )
    table.info(buf=report_buffer, verbose=True, show_counts=True)
    print("\nПропуски по полям", file=report_buffer)
    print(table.isna().sum().to_string(), file=report_buffer)

    print("\nЧисловые признаки", file=report_buffer)
    print("Поле\tСреднее\tМедиана\tСтандартное отклонение", file=report_buffer)
    for column_name in numeric_columns:
        numeric_column = table[column_name]
        statistics = (
            numeric_column.mean(),
            numeric_column.median(),
            numeric_column.std(ddof=1),
        )
        formatted_statistics = [
            _format_statistic(statistics[index]) for index in range(len(statistics))
        ]
        print(column_name, *formatted_statistics, sep="\t", file=report_buffer)

    print("\nКатегориальные признаки", file=report_buffer)
    for column_name in categorical_columns:
        category_counts = table[column_name].value_counts()
        print(f"\n{column_name}", file=report_buffer)
        if category_counts.empty:
            print("нет данных", file=report_buffer)
            continue
        print(category_counts.to_string(header=False), file=report_buffer)
    return report_buffer.getvalue()


def save_report(report: str, destination: Path) -> None:
    """Заменяем отчёт только после успешной записи и закрытия временного файла."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding=config.REPORT_ENCODING, dir=destination.parent, delete=False
        ) as output:
            temporary_path = Path(output.name)
            output.write(report)
        temporary_path.replace(destination)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def main() -> None:
    """Записываем отчёт в файл и выводим его в консоль."""
    report = build_report(df)
    save_report(report, config.REPORT_FILE)
    print(report, end="")


def refresh_dataset() -> None:
    """Обновляем таблицу и сохраняем причину ошибки для окна приложения."""
    global df, load_error
    try:
        df = load_dataset(config.DATA_FILE)
    except (OSError, ValueError, csv.Error) as error:
        df = None
        load_error = describe_load_error(error)
    else:
        load_error = None


def run() -> None:
    """Обрабатываем ошибки при запуске любого из двух файлов."""
    if load_error is not None:
        raise SystemExit(f"{config.DATA_FILE.name}: {load_error}")
    try:
        main()
    except (OSError, UnicodeError) as error:
        raise SystemExit(
            "Не удалось вывести отчёт. Проверьте права на запись и кодировку терминала."
        ) from error


refresh_dataset()

if __name__ == "__main__":
    run()
