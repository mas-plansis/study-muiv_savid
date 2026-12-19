"""САВИД. Выбираем график по полям таблицы и применяем палитру Matplotlib."""

import dataset
from charts import visual
from components.palette import PaletteSelector
from components.tooltip import Tooltip
from components.window import ChartWindow, launch
from styles import layout, theme


def chart_type(x_axis, y_axis, categorical):
    """Выбираем график по именам столбцов на осях X и Y."""
    if x_axis == y_axis:
        if x_axis in categorical:
            return "pie"
        return "histogram"
    if x_axis in categorical:
        # Частоты категорий X не зависят от значений другого поля Y.
        return "bar"
    if y_axis in categorical:
        return "box"
    return "scatter"


class SavidApp(ChartWindow):
    """Расширяем первичную визуализацию категориями и выбором палитры."""

    selector_height = layout.AXIS_PANEL_HEIGHT
    expanded_axes = True

    def available_columns(self):
        numeric, categorical = dataset.classify_columns(self.table)
        self.categorical = set(categorical)
        self.initial_columns = numeric[:2] if len(numeric) >= 2 else list(self.table.columns[:2])
        return list(self.table.columns)

    def build_layout(self):
        super().build_layout()
        self.palette = PaletteSelector(self.toolbar, self.update_chart)
        if not self.has_tool_rail:
            self.tooltip = Tooltip(self.window, self.palette.popup.winfo_ismapped)
            self.palette.attach_tooltip(self.tooltip)
            self.toolbar.status.configure(wraplength=176, font=(theme.FONT_FAMILY, -15))
            self.toolbar.status.pack_configure(padx=8)
            self.palette.pack(side="right", before=self.toolbar.status, padx=22)

    def render_chart(self, width, height):
        x_axis, y_axis = self.x_axis, self.y_axis
        kind = chart_type(x_axis, y_axis, self.categorical)
        return visual.render_chart(
            self.table, x_axis, y_axis, kind, self.palette.value, width, height
        )


def main():
    launch(SavidApp)


if __name__ == "__main__":
    main()
