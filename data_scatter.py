"""Строим точечный график по двум числовым признакам таблицы."""

import dataset
from charts import scatter
from components.window import ChartWindow, launch


class ScatterApp(ChartWindow):
    def available_columns(self):
        """Получаем числовые признаки в порядке столбцов таблицы."""
        numeric, _ = dataset.classify_columns(self.table)
        self.initial_columns = numeric[:2]
        return numeric

    def render_chart(self, width, height):
        """Строим точечный график по выбранным столбцам."""
        return scatter.render_chart(self.table, self.x_axis, self.y_axis, width, height)


def main():
    launch(ScatterApp)


if __name__ == "__main__":
    main()
