"""Поддерживаем второе имя модуля подготовки данных из задания 1."""

import dataset


def __getattr__(name: str):
    """Возвращаем актуальную таблицу даже после повторной загрузки CSV."""
    if name == "df":
        return dataset.df
    raise AttributeError(name)


if __name__ == "__main__":
    dataset.run()
