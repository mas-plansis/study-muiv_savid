"""Рисуем поверх графика и отменяем последний завершённый штрих."""

from PIL import Image

from components.common import load_icon
from components.drawing import DrawingControls
from components.window import launch
from data_visual import SavidApp
from services.drawing import Drawing


class DrawApp(SavidApp):
    has_tool_rail = True

    def build_layout(self):
        super().build_layout()
        self.drawing = None
        self.background = None
        self.tool = "pointer"
        self.controls = DrawingControls(
            self.window, self.toolbar, self.palette, self.toggle_tool, self.undo
        )
        self.add_tool_rail(self.controls)
        self.controls.select(self.tool)

        # Курсор на холсте не входит в сохраняемое изображение.
        self.cursor_icon = load_icon(self.canvas, "cursor-pencil")
        self.cursor_item = self.canvas.create_image(
            0, 0, image=self.cursor_icon, anchor="sw", state="hidden"
        )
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
        if platform == "win32":
            self.window.bind("<Control-KeyPress>", self.undo_windows_key, add="+")
        if platform == "aqua":
            self.window.bind("<Button-2>", self.stop_drawing, add="+")
            self.window.bind("<Command-z>", self.undo)
            self.window.bind("<Command-Cyrillic_ya>", self.undo)

    def undo_windows_key(self, event):
        # Если Tk не распознал символ, Win32 всё равно передаёт код VK_Z.
        if event.keycode == 0x5A:
            return self.undo(event)

    def toggle_tool(self, name):
        """Повторным нажатием выключаем выбранный инструмент."""
        if name == self.tool:
            name = None if name == "pointer" else "pointer"
        self.select_tool(name)

    def select_tool(self, name):
        self.finish_stroke()
        self.palette.close(restore_focus=False)
        self.tool = name
        self.controls.select(name)
        self.canvas.configure(cursor="none" if name == "pencil" else "")
        self.hide_cursor()

    def stop_drawing(self, event=None):
        self.select_tool("pointer")

    def select_axis(self, axis, column_name):
        self.stop_drawing()
        current = self.x_axis if axis == "X" else self.y_axis
        if current != column_name:
            self.drawing = None
        super().select_axis(axis, column_name)

    def render_chart(self, width, height):
        self.background = super().render_chart(width, height)
        if self.background is None:
            self.drawing = None
            self.stop_drawing()
            self.controls.buttons["pencil"].set_enabled(False)
            return None
        self.controls.buttons["pencil"].set_enabled(True)
        if self.drawing is None:
            self.drawing = Drawing(self.background.size)
        else:
            self.drawing.resize(self.background.size)
        self.controls.undo.set_enabled(self.drawing.can_undo)
        return self.composite()

    def save_graph(self):
        with self.controls.suspend_tooltips():
            super().save_graph()

    def composite(self):
        return Image.alpha_composite(self.background, self.drawing.marks)

    def refresh_marks(self):
        self.canvas.current_image = self.composite()
        self.canvas.graph_photo.paste(self.canvas.current_image)

    def move_cursor(self, event):
        if self.tool == "pencil":
            self.canvas.coords(self.cursor_item, event.x - 2, event.y + 2)
            self.canvas.itemconfigure(self.cursor_item, state="normal")

    def hide_cursor(self, event=None):
        self.canvas.itemconfigure(self.cursor_item, state="hidden")

    def start_stroke(self, event):
        if self.controls.size_button.popup.winfo_ismapped():
            self.controls.size_button.close()
            return
        if self.tool != "pencil" or self.drawing is None:
            return
        self.move_cursor(event)
        if self.drawing.start((event.x, event.y), self.controls.color, self.controls.thickness):
            self.controls.undo.set_enabled(False)
            self.refresh_marks()

    def continue_stroke(self, event):
        self.move_cursor(event)
        if self.drawing and self.drawing.move((event.x, event.y)):
            self.refresh_marks()

    def finish_stroke(self, event=None):
        if self.drawing and self.drawing.active:
            self.drawing.finish()
        self.controls.undo.set_enabled(self.drawing is not None and self.drawing.can_undo)

    def undo(self, event=None):
        if self.drawing and self.drawing.undo():
            self.refresh_marks()
            self.controls.undo.set_enabled(self.drawing.can_undo)
        return "break"


def main():
    launch(DrawApp)


if __name__ == "__main__":
    main()
