"""Размеры списка и оформление кнопки выбора палитры."""

from components.button.styles import ButtonStyle
from styles import theme

ROW = 38
WIDTH = 296
VISIBLE = 8
SELECTED = "#384F6B"
BUTTON = ButtonStyle(
    width=232,
    height=38,
    normal=theme.WINDOW_BACKGROUND,
    hover="#373E48",
    pressed=SELECTED,
    font=theme.BODY_FONT,
    text=theme.PRIMARY_TEXT,
    icon="",
    border=theme.ACCENT_COLOR,
)
