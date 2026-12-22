"""Обрабатываем состояния кнопки и действия пользователя."""

import tkinter

from PIL import Image, ImageDraw

from components.common import load_icon, needs_png, png_image, svg_image
from styles import theme

from .styles import ButtonStyle


def rounded_background(canvas, color, outline, radius):
    """Рисуем фон по полному размеру кнопки с одинаковым радиусом всех углов."""
    width = canvas.winfo_width()
    height = canvas.winfo_height()
    if width < 2 or height < 2:
        return None
    if needs_png():
        image = Image.new("RGBA", (width, height))
        ImageDraw.Draw(image).rounded_rectangle(
            (0, 0, width - 1, height - 1), radius, fill=color, outline=outline
        )
        return png_image(canvas, image)
    corner = max(0, radius - 0.5)
    drawing = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">'
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" '
        f'rx="{corner}" fill="{color}" stroke="{outline}"/></svg>'
    )
    return svg_image(canvas, drawing)


class ActionButton(tkinter.Canvas):
    """Обрабатываем наведение, нажатие и клавиатурный фокус."""

    def __init__(self, parent, action, style: ButtonStyle):
        super().__init__(
            parent,
            width=style.width,
            height=style.height,
            bg=theme.PANEL_BACKGROUND,
            cursor="arrow",
            takefocus=True,
            highlightthickness=0,
            borderwidth=0,
        )
        self.action = action
        self.style = style
        self.hovered = False
        self.focused = False
        self.mouse_focus = False
        self.pressed_by = None
        self.bind("<Configure>", self.refresh)
        self.bind("<Enter>", self.pointer_changed)
        self.bind("<Leave>", self.pointer_changed)
        self.bind("<FocusIn>", self.focus_changed)
        self.bind("<FocusOut>", self.focus_changed)
        self.bind("<ButtonPress-1>", self.press)
        self.bind("<ButtonRelease-1>", self.release)
        self.bind("<Escape>", self.cancel)
        for key in ("Return", "space"):
            self.bind(f"<KeyPress-{key}>", self.press)
            self.bind(f"<KeyRelease-{key}>", self.release)

    def add_icon(self, name, center_x, center_y):
        """Готовим обычный и серый варианты одного значка для состояний кнопки."""
        self.icon = load_icon(self, name)
        self.disabled_icon = load_icon(self, name, self.style.disabled_text)
        self.create_image(
            center_x, center_y, image=self.icon, disabledimage=self.disabled_icon, tags="icon"
        )

    def set_enabled(self, enabled):
        state = "disabled"
        if enabled:
            state = "normal"
        if str(self["state"]) == state:
            return
        self.configure(state=state, takefocus=enabled)
        self.cancel()

    def pointer_changed(self, event):
        self.hovered = event.type == tkinter.EventType.Enter
        self.refresh()

    def focus_changed(self, event):
        self.focused = event.type == tkinter.EventType.FocusIn
        if not self.focused:
            self.mouse_focus = False
            self.cancel()
            return
        self.refresh()

    def cancel(self, event=None):
        self.pressed_by = None
        self.refresh()

    def press(self, event):
        if str(self["state"]) == "disabled" or self.pressed_by is not None:
            return
        self.pressed_by = event.keysym
        if event.type == tkinter.EventType.ButtonPress:
            self.mouse_focus = True
            self.focus_set()
            self.pressed_by = "mouse"
            self.hovered = True
        if event.type == tkinter.EventType.KeyPress:
            self.mouse_focus = False
        self.refresh()

    def release(self, event):
        """Выполняем действие при отпускании той же клавиши или кнопки мыши."""
        source = event.keysym
        if event.type == tkinter.EventType.ButtonRelease:
            source = "mouse"
            self.hovered = 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height()
        if self.pressed_by != source:
            return
        self.cancel()
        if source == "mouse" and not self.hovered:
            return
        if str(self["state"]) == "normal":
            self.action()

    def refresh(self, event=None):
        pressed = self.pressed_by is not None and (self.pressed_by != "mouse" or self.hovered)
        color, outline = self.style.colors(
            enabled=str(self["state"]) == "normal",
            hovered=self.hovered,
            pressed=pressed,
            focused=self.focused and not self.mouse_focus,
        )
        self.delete("background")
        self.background_image = rounded_background(self, color, outline, self.style.radius)
        if self.background_image is None:
            return
        self.create_image(0, 0, anchor="nw", image=self.background_image, tags="background")
        self.tag_lower("background")
