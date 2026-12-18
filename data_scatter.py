"""Строим точечный график по двум числовым признакам таблицы."""

import tkinter
from dataclasses import replace
from tkinter import messagebox

import config
import dataset
from charts import scatter
from components.axis_selector import AxisSelector
from components.button import ActionButton
from components.chart_canvas import ChartCanvas
from components.dataset_info import DatasetInfo
from components.header import configure_header
from components.toolbar import Toolbar
from components.toolbar.styles import SAVE_BUTTON
from components.tray import Tray
from services import image_export
from styles import layout, theme


class ScatterApp:
    """Управляем выбором осей, отображением графика и экспортом PNG."""

    selector_height = layout.BOTTOM_PANEL_HEIGHT
    expanded_axes = False
    categorical = frozenset()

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
        self.build_layout()
        self.tray = Tray(window)

    def available_columns(self):
        """Получаем числовые признаки в порядке столбцов таблицы."""
        numeric, _ = dataset.classify_columns(self.table)
        self.initial_columns = numeric[:2]
        return numeric

    @property
    def x_axis(self):
        return self.horizontal_selector.selected_column

    @property
    def y_axis(self):
        return self.vertical_selector.selected_column

    def build_layout(self):
        """Размещаем элементы управления и холст в окне приложения."""
        self.header.grid(row=0, columnspan=2, sticky="ew")
        tkinter.Frame(self.window, bg=theme.HEADER_BACKGROUND, height=layout.FOOTER_HEIGHT).grid(
            row=4, columnspan=2, sticky="ew"
        )
        self.toolbar = Toolbar(self.window, self.save_graph)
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

    def select_axis(self, axis, column_name):
        """Меняем выбранную ось и обновляем точки и подписи."""
        if axis == "X":
            self.horizontal_selector.select(column_name)
        if axis == "Y":
            self.vertical_selector.select(column_name)
        self.update_chart()

    def render_chart(self, width, height):
        """Строим точечный график по выбранным столбцам."""
        return scatter.render_chart(self.table, self.x_axis, self.y_axis, width, height)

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


def start_application(window, application):
    """Показываем график только после успешной проверки исходного файла."""
    if dataset.load_error is None:
        application(window, dataset.df)
        return

    window.configure(bg=theme.WINDOW_BACKGROUND)
    window.minsize(624, 288)
    header = configure_header(window, close_only=True)
    header.pack(fill="x")
    panel = tkinter.Frame(window, name="load_error", bg=theme.WINDOW_BACKGROUND, padx=32, pady=28)
    panel.pack(fill="both", expand=True)
    tkinter.Label(
        panel,
        text="Не удалось загрузить файл",
        bg=theme.WINDOW_BACKGROUND,
        fg=theme.PRIMARY_TEXT,
        font=(theme.FONT_FAMILY, -22, "bold"),
    ).pack(anchor="w")
    reason = tkinter.Label(
        panel,
        text=dataset.load_error,
        wraplength=560,
        justify="left",
        bg=theme.WINDOW_BACKGROUND,
        fg=theme.SECONDARY_TEXT,
        font=theme.BODY_FONT,
    )
    reason.pack(anchor="w", pady=16)
    tkinter.Label(
        panel,
        text=f"Исправьте или замените {config.DATA_FILE.name}, затем нажмите «Повторить».",
        wraplength=560,
        justify="left",
        bg=theme.WINDOW_BACKGROUND,
        fg=theme.PRIMARY_TEXT,
        font=theme.BODY_FONT,
    ).pack(anchor="w")

    def retry():
        dataset.refresh_dataset()
        if dataset.load_error is not None:
            reason.configure(text=dataset.load_error)
            return
        window.withdraw()
        window.unbind("<Escape>", cancel_binding)
        header.destroy()
        panel.destroy()
        application(window, dataset.df)
        window.deiconify()

    cancel_binding = window.bind("<Escape>", lambda event: window.destroy(), add="+")
    primary = replace(SAVE_BUTTON, width=136, icon="")
    secondary = replace(
        primary, normal=theme.PANEL_BACKGROUND, hover="#414247", pressed="#26272B", border="#606369"
    )
    actions = tkinter.Frame(panel, name="actions", bg=theme.WINDOW_BACKGROUND)
    actions.pack(side="bottom", anchor="e", pady=(20, 0))
    for caption, action, style in (
        ("Повторить", retry, primary),
        ("Отменить", window.destroy, secondary),
    ):
        button = ActionButton(actions, action, style)
        button.configure(bg=theme.WINDOW_BACKGROUND)
        button.create_text(
            style.width // 2,
            style.height // 2,
            text=caption,
            fill=style.text,
            font=style.font,
            tags="caption",
        )
        button.pack(side="left", padx=(0, 12) if style is primary else 0)


def main(application=ScatterApp):
    window = tkinter.Tk()
    window.withdraw()
    start_application(window, application)
    window.deiconify()
    window.mainloop()


if __name__ == "__main__":
    main()
