"""Общее окно САВИД с осями, холстом и экспортом графика."""

import tkinter
from abc import ABC, abstractmethod
from tkinter import messagebox

import config
from components.axis_selector import AxisSelector
from components.chart_canvas import ChartCanvas
from components.dataset_info import DatasetInfo
from components.header import configure_header
from components.toolbar import Toolbar
from components.tooltip import Tooltip
from components.tray import Tray
from services import image_export
from styles import layout, theme


class ChartWindow(ABC):
    """Управляем выбором осей, отображением графика и экспортом PNG."""

    selector_height = layout.BOTTOM_PANEL_HEIGHT
    expanded_axes = False
    categorical = frozenset()
    has_tool_rail = False

    def __init__(self, window, table):
        self.window = window
        self.table = table
        self.column_names = self.available_columns()
        if len(self.column_names) < 2:
            raise ValueError("Для построения графика нужны два числовых столбца.")
        self.header = configure_header(window)
        window.configure(bg=theme.WINDOW_BACKGROUND)
        window.minsize(*layout.MINIMUM_WINDOW_SIZE)
        available_width = window.winfo_screenwidth() - layout.SCREEN_MARGIN_HORIZONTAL
        width = min(layout.INITIAL_WINDOW_WIDTH, available_width)
        available_height = window.winfo_screenheight() - layout.SCREEN_MARGIN_VERTICAL
        height = min(layout.INITIAL_WINDOW_HEIGHT, available_height)
        window.geometry(f"{width}x{height}")
        window.columnconfigure(0, minsize=layout.SIDEBAR_WIDTH)
        window.columnconfigure(1, weight=1)
        window.rowconfigure(2, weight=1)
        self.tooltip = None
        self.build_layout()
        if self.tooltip is None:
            self.tooltip = Tooltip(window, lambda: False)
        self.horizontal_selector.attach_tooltips(self.tooltip)
        self.vertical_selector.attach_tooltips(self.tooltip)
        self.tray = Tray(window)

    @abstractmethod
    def available_columns(self):
        """Определяем доступные признаки и начальный выбор осей."""

    @abstractmethod
    def render_chart(self, width, height):
        """Возвращаем изображение для заданного размера холста."""

    @property
    def x_axis(self):
        return self.horizontal_selector.selected_column

    @property
    def y_axis(self):
        return self.vertical_selector.selected_column

    def build_layout(self):
        """Размещаем элементы управления и холст в окне приложения."""
        self.header.grid(row=0, columnspan=2, sticky="ew")
        self.footer = tkinter.Frame(
            self.window, bg=theme.HEADER_BACKGROUND, height=layout.FOOTER_HEIGHT
        )
        self.footer.grid(row=4, columnspan=2, sticky="ew")
        self.footer.pack_propagate(False)
        self.toolbar = Toolbar(
            self.window, self.save_graph, footer=self.footer if self.has_tool_rail else None
        )
        self.toolbar.grid(row=1, column=1, sticky="ew")
        self.window.bind("<Control-s>", lambda event: self.save_graph())
        if self.window.tk.call("tk", "windowingsystem") == "aqua":
            self.window.bind("<Command-s>", lambda event: self.save_graph())
        self.canvas = ChartCanvas(self.window, self.update_chart)
        self.canvas.grid(
            row=2, column=1, sticky="nsew", padx=layout.CANVAS_PADDING, pady=layout.CANVAS_PADDING
        )
        sidebar = tkinter.Frame(self.window, bg=theme.WINDOW_BACKGROUND, width=layout.SIDEBAR_WIDTH)
        sidebar.grid(row=1, column=0, rowspan=3, sticky="nsew", padx=(0, layout.PANEL_GAP))
        sidebar.pack_propagate(False)
        information = DatasetInfo(sidebar, config.DATA_FILE.name, self.table)
        information.pack(side="bottom", fill="x")
        self.vertical_selector = AxisSelector(
            sidebar,
            "Y",
            self.column_names,
            self.initial_columns[1],
            self.select_axis,
            expanded=self.expanded_axes,
            categorical=self.categorical,
        )
        self.vertical_selector.pack(fill="both", expand=True, pady=(0, layout.PANEL_GAP))
        self.horizontal_selector = AxisSelector(
            self.window,
            "X",
            self.column_names,
            self.initial_columns[0],
            self.select_axis,
            expanded=self.expanded_axes,
            categorical=self.categorical,
        )
        self.horizontal_selector.configure(height=self.selector_height)
        self.horizontal_selector.pack_propagate(False)
        self.horizontal_selector.grid(row=3, column=1, sticky="nsew", pady=(layout.PANEL_GAP, 0))

    def add_tool_rail(self, rail):
        """Отводим правую колонку инструментам, сохраняя общую ширину оси X."""
        self.header.grid_configure(columnspan=3)
        self.footer.grid_configure(columnspan=3)
        self.horizontal_selector.grid_configure(columnspan=2)
        rail.grid(row=1, column=2, rowspan=2, sticky="ns", padx=(layout.PANEL_GAP, 0))

    def select_axis(self, axis, column_name):
        """Меняем выбранную ось и обновляем точки и подписи."""
        if axis == "X":
            self.horizontal_selector.select(column_name)
        if axis == "Y":
            self.vertical_selector.select(column_name)
        self.update_chart()

    def update_chart(self):
        """Строим изображение для текущих размеров холста."""
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        if width < 2 or height < 2:
            return
        self.toolbar.show_status("")
        image = self.render_chart(width, height)
        self.canvas.show_image(image)
        if image is None:
            self.toolbar.set_save_enabled(False)
            return
        self.toolbar.set_save_enabled(True)

    def save_graph(self):
        """Сохраняем видимый график в PNG с местным временем в имени."""
        if self.canvas.current_image is None:
            return
        graph_path = image_export.graph_path()
        overwrite = graph_path.exists()
        if overwrite and not messagebox.askyesno(
            "Сохранение графика", f"Заменить файл {graph_path.name}?", parent=self.window
        ):
            return
        try:
            image_export.save_png(self.canvas.current_image, graph_path, overwrite=overwrite)
        except OSError:
            messagebox.showerror(
                "Ошибка записи",
                f"Не удалось сохранить {graph_path.name}. Проверьте права на запись и свободное место.",
                parent=self.window,
            )
            return
        self.toolbar.show_status(f"Сохранено: {graph_path.name}")
