"""Задаём размеры и цвета шапки и кнопок управления окном."""

from dataclasses import replace

from components.button.styles import ButtonStyle
from styles import theme

HEADER_HEIGHT = 36
LOGO_WIDTH = 18
LOGO_PADDING = (9, 7)
TITLE_FONT = (theme.FONT_FAMILY, -14)
WINDOW_ICON_WIDTH = 32
DRAG_THRESHOLD = 4
CONTROL_SIZE = 10
RESTORE_OFFSET = 2
CONTROL = ButtonStyle(
    width=48,
    height=HEADER_HEIGHT,
    normal=theme.HEADER_BACKGROUND,
    hover="#39393B",
    pressed="#49494B",
    font=TITLE_FONT,
    text=theme.WHITE_TEXT,
    icon="minimize",
    radius=0,
)
MAXIMIZE = replace(CONTROL, icon="maximize")
CLOSE = replace(CONTROL, icon="close", hover="#C42B1C", pressed="#A12017")
