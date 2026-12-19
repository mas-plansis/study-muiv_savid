"""Показываем команды графика и результат сохранения."""

import tkinter

from components.button import ActionButton
from components.common import label
from styles import layout, theme

from . import styles


def save_control(parent, action):
    style = styles.SAVE_BUTTON
    button = ActionButton(parent, action, style=style)
    center = style.height // 2
    button.add_icon(style.icon, styles.SAVE_ICON_LEFT, center)
    button.create_text(
        styles.SAVE_CAPTION_LEFT,
        center,
        anchor="w",
        text="Сохранить PNG",
        font=style.font,
        fill=style.text,
        disabledfill=style.disabled_text,
    )
    return button


class Toolbar(tkinter.Frame):
    def __init__(self, parent, on_save, *, footer=None):
        super().__init__(parent, bg=theme.PANEL_BACKGROUND, height=layout.PANEL_HEADING_HEIGHT)
        self.pack_propagate(False)
        self.save_button = save_control(self, on_save)
        self.save_button.pack(side="left", padx=styles.SAVE_BUTTON_PADDING)
        self.status = label(footer or self, "", color=theme.SECONDARY_TEXT)
        if footer is not None:
            self.status.configure(font=(theme.FONT_FAMILY, -12))
        self.status.pack(side="right", padx=styles.STATUS_PADDING)

    def set_save_enabled(self, enabled):
        self.save_button.set_enabled(enabled)

    def show_status(self, message):
        self.status.configure(text=message)
