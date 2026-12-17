"""Описываем поля таблицы заказов и их роль в статистическом анализе."""

# Числовые признаки
NUMERIC_COLUMNS = {
    "order_quantity",
    "sales",
    "discount",
    "discount_value",
}

# Категориальные признаки
CATEGORICAL_COLUMNS = {
    "order_status",
    "customer",
    "order_date",
    "product_category",
    "product_sub_category",
}

# Поля дат и формат чтения
DATE_COLUMNS = {"order_date"}
DATE_FORMAT = "%Y-%m-%d"

# Подписи числовых признаков
COLUMN_LABELS = {
    "order_quantity": "Количество товара",
    "sales": "Сумма продаж",
    "discount": "Доля скидки",
    "discount_value": "Сумма скидки",
}

# Поля с большим диапазоном значений
LOGARITHMIC_COLUMNS = {"sales"}
