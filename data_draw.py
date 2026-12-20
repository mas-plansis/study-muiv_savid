"""Рисуем и редактируем пометки поверх графика."""

from tkinter import Event

from PIL import Image

from components.common import load_icon
from components.drawing import DrawingControls
from components.window import launch
from data_visual import SavidApp
from services.drawing import Drawing


class DrawApp(SavidApp):
    """Соединяем инструменты, историю пометок и холст графика."""

    has_tool_rail = True

    def build_layout(self) -> None:
        """Подключаем панель рисования, курсоры и сочетания клавиш."""
        super().build_layout()
        self.drawing = None
        self.background = None
        self.saved_drawings = {}
        self.tool = "pointer"
        self.controls = DrawingControls(
            self.window,
            self.toolbar,
            self.palette,
            self.toggle_tool,
            self.undo,
            self.redo,
            self.delete,
        )
        self.tooltip = self.controls.tooltip
        self.add_tool_rail(self.controls)
        self.controls.select(self.tool)

        # Курсор на холсте не входит в сохраняемое изображение.
        self.cursor_icon = load_icon(self.canvas, "cursor-pencil")
        self.cursor_item = self.canvas.create_image(
            0, 0, image=self.cursor_icon, anchor="sw", state="hidden"
        )
        # Два края сохраняют контраст на светлом графике и тёмных пометках.
        self.eraser_halo = self.canvas.create_rectangle(
            0, 0, 0, 0, outline="#FFFFFF", state="hidden", tags="eraser_cursor"
        )
        self.eraser_outline = self.canvas.create_rectangle(
            0, 0, 0, 0, outline="#161A21", state="hidden", tags="eraser_cursor"
        )
        self.handles = {}
        self.canvas.bind("<Enter>", self.move_cursor)
        self.canvas.bind("<Motion>", self.move_cursor)
        self.canvas.bind("<Leave>", self.hide_cursor)
        self.canvas.bind("<ButtonPress-1>", self.start_stroke)
        self.canvas.bind("<B1-Motion>", self.continue_stroke)
        self.canvas.bind("<ButtonRelease-1>", self.finish_stroke)
        self.window.bind("<Button-3>", self.stop_drawing, add="+")
        # На русской раскладке Tk передаёт клавишу Z как Я.
        self.window.bind("<Control-z>", self.undo)
        self.window.bind("<Control-Cyrillic_ya>", self.undo)
        platform = self.window.tk.call("tk", "windowingsystem")
        for key in ("Delete", "BackSpace"):
            self.window.bind(f"<{key}>", self.delete)
        self.window.bind("<Control-y>", self.redo)
        self.window.bind("<Control-Cyrillic_en>", self.redo)
        for modifier in ("Control", "Command") if platform == "aqua" else ("Control",):
            for key in ("Z", "z", "Cyrillic_YA", "Cyrillic_ya"):
                self.window.bind(f"<{modifier}-Shift-{key}>", self.redo)
        if platform == "win32":
            self.window.bind("<Control-KeyPress>", self.history_windows_key, add="+")
        if platform == "aqua":
            self.window.bind("<Button-2>", self.stop_drawing, add="+")
            self.window.bind("<Command-z>", self.undo)
            self.window.bind("<Command-Cyrillic_ya>", self.undo)

    def history_windows_key(self, event: Event) -> str | None:
        """Обрабатываем коды Z и Y в окнах Windows."""
        # Если Tk не распознал символ, Win32 всё равно передаёт код VK_Z.
        if event.keycode == 0x59 or (event.keycode == 0x5A and event.state & 1):
            return self.redo(event)
        if event.keycode == 0x5A:
            return self.undo(event)

    def toggle_tool(self, name: str) -> None:
        """Повторным нажатием выключаем выбранный инструмент."""
        if name == self.tool:
            name = None if name == "pointer" else "pointer"
        self.select_tool(name)

    def select_tool(self, name: str | None) -> None:
        """Завершаем жест и переключаем инструмент."""
        self.finish_stroke()
        self.palette.close(restore_focus=False)
        if self.drawing:
            self.drawing.selected = None
        self.update_actions()
        self.tool = name
        self.controls.select(name)
        self.canvas.configure(cursor="none" if name in ("pencil", "eraser") else "")
        self.hide_cursor()

    def stop_drawing(self, event: Event | None = None) -> None:
        """Возвращаем указатель при выходе из рисования."""
        self.select_tool("pointer")

    def select_axis(self, axis: str, column_name: str) -> None:
        """При возврате к паре осей восстанавливаем её пометки и историю."""
        self.stop_drawing()
        current = self.x_axis if axis == "X" else self.y_axis
        if current != column_name and self.drawing is not None:
            drawing = self.drawing
            if drawing.strokes or drawing.can_undo or drawing.can_redo:
                self.saved_drawings[self.x_axis, self.y_axis] = drawing.snapshot()
            self.drawing = None
        super().select_axis(axis, column_name)

    def render_chart(self, width: int, height: int) -> Image.Image | None:
        """Подгоняем слой пометок под построенный график."""
        self.background = super().render_chart(width, height)
        self.controls.buttons["eraser"].set_enabled(self.background is not None)
        if self.background is None:
            self.drawing = None
            self.stop_drawing()
            self.controls.buttons["pencil"].set_enabled(False)
            return None
        self.controls.buttons["pencil"].set_enabled(True)
        area = self.background.info.get("plot_box")
        if self.drawing is None:
            saved = self.saved_drawings.pop((self.x_axis, self.y_axis), None)
            self.drawing = Drawing(self.background.size, area, saved)
        else:
            self.drawing.resize(self.background.size, area)
        self.update_actions()
        return self.composite()

    def save_graph(self) -> None:
        """Скрываем подсказки на время диалога сохранения."""
        with self.controls.suspend_tooltips():
            super().save_graph()

    def composite(self) -> Image.Image:
        """Совмещаем график с пометками без курсора и рамки."""
        return Image.alpha_composite(self.background, self.drawing.marks)

    def refresh_marks(self) -> None:
        """Обновляем рисунок и сбрасываем сообщение о сохранении прошлой версии."""
        if self.toolbar.status["text"]:
            self.toolbar.show_status("")
        self.canvas.current_image = self.composite()
        self.canvas.graph_photo.paste(self.canvas.current_image)

    def move_cursor(self, event: Event) -> None:
        """Показываем карандаш или границы стирания только внутри графика."""
        point = (event.x, event.y)
        if not self.drawing or not self.drawing.contains(point):
            self.hide_cursor()
            return
        if self.tool == "eraser":
            thickness = self.drawing.thickness if self.drawing.active else self.controls.thickness
            left, top, right, bottom = self.drawing.brush_box(point, thickness)
            self.canvas.coords(self.eraser_halo, left - 2, top - 2, right + 1, bottom + 1)
            self.canvas.coords(self.eraser_outline, left - 1, top - 1, right, bottom)
            self.canvas.itemconfigure("eraser_cursor", state="normal")
            return
        if self.tool == "pencil":
            self.canvas.coords(self.cursor_item, event.x - 2, event.y + 2)
            self.canvas.itemconfigure(self.cursor_item, state="normal")

    def hide_cursor(self, event: Event | None = None) -> None:
        """Скрываем оба курсора при уходе с графика или смене инструмента."""
        self.canvas.itemconfigure("eraser_cursor", state="hidden")
        self.canvas.itemconfigure(self.cursor_item, state="hidden")

    def start_stroke(self, event: Event) -> None:
        """Начинаем рисование, стирание или изменение выбранного штриха."""
        if self.controls.size_button.popup.winfo_ismapped():
            self.controls.size_button.close()
            return
        if self.drawing is None or self.tool not in ("pencil", "eraser", "pointer"):
            return
        self.canvas.focus_set()
        point = (event.x, event.y)
        if self.tool == "pointer":
            corner = next(
                (
                    name
                    for name, (left, top) in self.handles.items()
                    if abs(event.x - left) <= 4 and abs(event.y - top) <= 4
                ),
                None,
            )
            self.drawing.select(point, corner)
        else:
            self.move_cursor(event)
            color = self.controls.color if self.tool == "pencil" else None
            if self.drawing.start(point, color, self.controls.thickness):
                self.refresh_marks()
        self.update_actions()

    def continue_stroke(self, event: Event) -> None:
        """Отображаем результат движения мыши."""
        self.move_cursor(event)
        if self.drawing and self.drawing.move((event.x, event.y)):
            self.refresh_marks()
            if self.drawing.drag:
                self.show_selection()

    def finish_stroke(self, event: Event | None = None) -> None:
        """Фиксируем завершённый жест в истории."""
        if self.drawing and self.drawing.active:
            erasing = self.tool == "eraser"
            self.drawing.finish()
            if erasing:
                self.refresh_marks()
        self.update_actions()

    def show_selection(self) -> None:
        """Обновляем рамку и угловые маркеры поверх изображения."""
        self.canvas.delete("selection")
        self.handles.clear()
        if not self.drawing or not self.drawing.selection:
            return
        left, top, right, bottom = self.drawing.selection
        width, height = self.drawing.marks.size
        left, top = max(0, left - 5), max(0, top - 5)
        right, bottom = min(width - 1, right + 5), min(height - 1, bottom + 5)
        accent = "#1764D9"
        self.canvas.create_rectangle(
            left, top, right, bottom, outline=accent, dash=(4, 2), tags="selection"
        )
        self.handles = {
            "nw": (left, top),
            "ne": (right, top),
            "sw": (left, bottom),
            "se": (right, bottom),
        }
        for column, row in self.handles.values():
            self.canvas.create_rectangle(
                column - 4,
                row - 4,
                column + 4,
                row + 4,
                fill="white",
                outline=accent,
                width=2,
                tags="selection",
            )

    def update_actions(self) -> None:
        """Сверяем доступность команд с состоянием редактора."""
        drawing = self.drawing
        self.controls.undo.set_enabled(drawing is not None and drawing.can_undo)
        self.controls.redo.set_enabled(drawing is not None and drawing.can_redo)
        self.controls.delete.set_enabled(
            drawing is not None and not drawing.active and drawing.selected is not None
        )
        self.show_selection()

    def undo(self, event: Event | None = None) -> str:
        """Отменяем последнее завершённое действие."""
        if self.drawing and self.drawing.undo():
            self.refresh_marks()
            self.update_actions()
        return "break"

    def redo(self, event: Event | None = None) -> str:
        """Возвращаем отменённое действие."""
        if self.drawing and self.drawing.redo():
            self.refresh_marks()
            self.update_actions()
        return "break"

    def delete(self, event: Event | None = None) -> str | None:
        """Удаляем пометку при наличии выделения."""
        if self.drawing and self.drawing.delete():
            self.refresh_marks()
            self.update_actions()
            return "break"
        return None


def main() -> None:
    """Запускаем окно с редактором пометок."""
    launch(DrawApp)


if __name__ == "__main__":
    main()
