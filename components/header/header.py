"""Показываем название приложения и управляем окном."""

import tkinter

import config
from components.button import ActionButton
from components.common import label, svg_image
from styles import theme

from . import native, styles


class Header(tkinter.Frame):
    """Перемещаем окно за свободную область шапки и её подпись."""

    def __init__(self, window, *, close_only=False):
        super().__init__(window, bg=theme.HEADER_BACKGROUND, height=styles.HEADER_HEIGHT)
        self.window = window
        self.drag_origin = None
        self.last_pointer = None
        self.platform = window.tk.call("tk", "windowingsystem")
        self.expanded = False
        self.double_click = False
        self.pack_propagate(False)
        try:
            self.logo_source = config.LOGO_FILE.read_text(encoding="utf-8")
            self.logo = svg_image(self, self.logo_source, styles.LOGO_WIDTH)
        except (OSError, ValueError, tkinter.TclError) as error:
            raise ValueError(f"Не удалось открыть {config.LOGO_FILE.name}: {error}") from error

        self.close_button = self.add_control(styles.CLOSE, window.destroy)
        if not close_only:
            self.maximize_button = self.add_control(styles.MAXIMIZE, self.toggle_size)
            self.minimize_button = self.add_control(styles.CONTROL, window.iconify)
        self.draw_controls(close_only)

        logo = label(self, "")
        logo.configure(image=self.logo)
        logo.pack(side="left", padx=styles.LOGO_PADDING)
        self.title = label(self, window.title(), styles.TITLE_FONT, theme.WHITE_TEXT)
        self.title.pack(side="left")
        for widget in (self, logo, self.title):
            widget.bind("<ButtonPress-1>", self.start_drag)
            widget.bind("<B1-Motion>", self.drag)
            widget.bind("<ButtonRelease-1>", self.stop_drag)
            if not close_only:
                widget.bind("<Double-Button-1>", self.start_double_click)
        if not close_only:
            window.bind("<Configure>", self.sync_state, add="+")

    def add_control(self, style, action):
        button = ActionButton(self, action, style=style)
        button.configure(bg=theme.HEADER_BACKGROUND)
        button.pack(side="right")
        return button

    def draw_controls(self, close_only):
        """Рисуем значки по центру кнопок."""
        center = styles.CONTROL.width // 2
        middle = styles.HEADER_HEIGHT // 2
        radius = styles.CONTROL_SIZE // 2
        left, right = center - radius, center + radius
        top, bottom = middle - radius, middle + radius
        color = styles.CONTROL.text
        self.close_button.create_line(left, top, right, bottom, fill=color)
        self.close_button.create_line(left, bottom, right, top, fill=color)
        if close_only:
            return
        self.minimize_button.create_line(left, middle, right, middle, fill=color)
        self.maximize_bounds = (left, top, right, bottom)
        self.draw_maximize()

    def draw_maximize(self):
        button = self.maximize_button
        button.delete("symbol")
        left, top, right, bottom = self.maximize_bounds
        color = styles.MAXIMIZE.text
        if self.expanded:
            offset = styles.RESTORE_OFFSET
            button.create_line(
                left + offset,
                top + offset,
                left + offset,
                top,
                right,
                top,
                right,
                bottom - offset,
                right - offset,
                bottom - offset,
                fill=color,
                tags="symbol",
            )
            right -= offset
            top += offset
        button.create_rectangle(left, top, right, bottom, outline=color, tags="symbol")

    def sync_state(self, event):
        if event.widget is not self.window:
            return
        expanded = native.maximized(self.window)
        if self.expanded != expanded:
            self.expanded = expanded
            self.draw_maximize()

    def toggle_size(self, event=None):
        self.drag_origin = None
        native.toggle_maximize(self.window)

    def start_drag(self, event):
        self.double_click = False
        self.drag_origin = None
        if self.platform == "aqua" and native.start_mac_drag(self.window):
            return
        self.remember_position(event)

    def remember_position(self, event):
        self.last_pointer = None
        self.drag_origin = (
            event.x_root,
            event.y_root,
            self.window.winfo_x(),
            self.window.winfo_y(),
        )

    def start_double_click(self, event):
        self.remember_position(event)
        self.double_click = True

    def drag(self, event):
        self.move_to(event.x_root, event.y_root)

    def move_to(self, pointer_left, pointer_top):
        if self.drag_origin is None:
            return
        start_left, start_top, window_left, window_top = self.drag_origin
        offset_left = pointer_left - start_left
        offset_top = pointer_top - start_top
        if max(abs(offset_left), abs(offset_top)) < styles.DRAG_THRESHOLD:
            return
        if self.last_pointer == (pointer_left, pointer_top):
            return
        self.last_pointer = (pointer_left, pointer_top)
        self.double_click = False
        if self.expanded:
            fraction = (start_left - window_left) / self.window.winfo_width()
            native.toggle_maximize(self.window)
            self.window.update_idletasks()
            self.expanded = False
            window_left = start_left - round(fraction * self.window.winfo_width())
            self.drag_origin = (start_left, start_top, window_left, window_top)
        self.window.geometry(f"+{window_left + offset_left}+{window_top + offset_top}")

    def stop_drag(self, event=None):
        """Разворачиваем окно только после двойного щелчка без перетаскивания."""
        self.drag_origin = None
        self.last_pointer = None
        if self.double_click:
            self.double_click = False
            self.toggle_size()


def configure_header(window, *, close_only=False):
    """Настраиваем заголовок окна и значок приложения."""
    window.title(f"{config.APPLICATION_NAME} | {config.APPLICATION_FULL_NAME}")
    native.configure_frame(window)
    header = Header(window, close_only=close_only)
    if window.tk.call("tk", "windowingsystem") in ("win32", "x11"):
        icon = svg_image(window, header.logo_source, styles.WINDOW_ICON_WIDTH)
        window.iconphoto(True, icon)
    return header
